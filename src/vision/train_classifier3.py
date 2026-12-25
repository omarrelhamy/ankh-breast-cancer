"""Phase 3: EfficientNet-B4 with three classes (benign, malignant, normal).

Same recipe as the baseline classifier (ImageNet weights, 380 px crops, focal loss,
AdamW 1e-4, cosine schedule, frozen backbone for the first epochs), with a softmax
head over three classes. Data comes from vision.mine_normal.

Model selection and the crop threshold use only the ground-truth lesion crops of the
validation split (files not starting with "det_"): malignant probability =
softmax[malignant], scored as benign vs malignant F1. last.pt is written every epoch;
resume with --resume OUT/last.pt.
"""

import argparse
import json
import random
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader, Subset
from torchvision import datasets

from .cls_utils import CLASS_NAMES_3, IMG_SIZE, build_model, eval_transform, train_transform
from .losses import FocalLoss
from .train_classifier import best_threshold, metrics_at, save_atomic


def seed_all(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


def gt_lesion_indices(dataset):
    """Indices of ground-truth benign/malignant crops (excludes detector crops and normals)."""
    normal = dataset.class_to_idx["normal"]
    return [i for i, (path, y) in enumerate(dataset.samples) if y != normal and not Path(path).name.startswith("det_")]


@torch.no_grad()
def predict3(model, loader, device):
    model.eval()
    probs, ys = [], []
    for x, y in loader:
        probs.append(torch.softmax(model(x.to(device)), dim=1).cpu().numpy())
        ys.append(y.numpy())
    return np.concatenate(probs), np.concatenate(ys)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, required=True, help="mine_normal output with train/ and val/")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--weight-decay", type=float, default=1e-4)
    ap.add_argument("--gamma", type=float, default=2.0)
    ap.add_argument("--freeze-epochs", type=int, default=2)
    ap.add_argument("--patience", type=int, default=8)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--resume", type=Path)
    a = ap.parse_args(argv)

    seed_all(a.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    train_ds = datasets.ImageFolder(a.data / "train", transform=train_transform())
    val_ds = datasets.ImageFolder(a.data / "val", transform=eval_transform())
    if train_ds.classes != CLASS_NAMES_3 or val_ds.classes != CLASS_NAMES_3:
        raise ValueError(f"Expected classes {CLASS_NAMES_3}")
    val_gt = Subset(val_ds, gt_lesion_indices(val_ds))
    mk = lambda ds, shuffle: DataLoader(
        ds, batch_size=a.batch, shuffle=shuffle, num_workers=a.workers, pin_memory=device.type == "cuda"
    )
    train_dl, val_dl, val_gt_dl = mk(train_ds, True), mk(val_ds, False), mk(val_gt, False)
    counts = np.bincount(train_ds.targets, minlength=3)
    print(
        "train crops:",
        dict(zip(CLASS_NAMES_3, counts.tolist())),
        "| val GT lesion crops:",
        len(val_gt),
        "| device",
        device,
    )

    model = build_model(pretrained=not a.resume, outputs=3).to(device)
    loss_fn = FocalLoss(gamma=a.gamma).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=a.weight_decay)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=a.epochs)
    use_amp = device.type == "cuda"
    scaler = torch.amp.GradScaler(enabled=use_amp)
    settings = {k: str(v) if isinstance(v, Path) else v for k, v in vars(a).items() if k != "resume"}
    best_f1, bad, history, start = -1.0, 0, [], 1
    a.out.mkdir(parents=True, exist_ok=True)
    if a.resume:
        state = torch.load(a.resume, map_location=device, weights_only=False)
        if state["settings"] != settings:
            raise ValueError("Settings changed; start a new run instead of resuming")
        model.load_state_dict(state["model"])
        opt.load_state_dict(state["optimizer"])
        sched.load_state_dict(state["scheduler"])
        scaler.load_state_dict(state["scaler"])
        best_f1, bad, history, start = state["best_f1"], state["bad"], state["history"], state["epoch"] + 1
        print(f"resuming at epoch {start}, best GT crop F1 {best_f1:.3f}")
    elif (a.out / "last.pt").exists():
        raise ValueError("Output has checkpoints; use --resume or a fresh folder")

    for epoch in range(start, a.epochs + 1):
        for p in model.features.parameters():
            p.requires_grad = epoch > a.freeze_epochs
        model.train()
        if epoch <= a.freeze_epochs:
            model.features.eval()
        running = 0.0
        for x, y in train_dl:
            x, y = x.to(device), y.to(device)
            opt.zero_grad(set_to_none=True)
            with torch.amp.autocast(device_type=device.type, enabled=use_amp):
                loss = loss_fn(model(x).float(), y)
            scaler.scale(loss).backward()
            scaler.step(opt)
            scaler.update()
            running += loss.item() * len(y)
        sched.step()

        p_all, y_all = predict3(model, val_dl, device)
        p_gt, y_gt = predict3(model, val_gt_dl, device)
        malignant = p_gt[:, 1]
        thr = best_threshold(malignant, y_gt)
        crop = metrics_at(malignant, y_gt, thr)
        record = dict(
            epoch=epoch,
            train_loss=running / len(train_ds),
            val_accuracy_3class=float((p_all.argmax(1) == y_all).mean()),
            val_normal_recall=float((p_all.argmax(1)[y_all == 2] == 2).mean()) if (y_all == 2).any() else None,
            gt_crop=crop,
        )
        history.append(record)
        print(
            f"epoch {epoch:02d} loss {record['train_loss']:.4f} | GT crop F1 {crop['f1']:.3f} AUC {crop['auc']:.3f} "
            f"@{thr:.2f} | 3-class acc {record['val_accuracy_3class']:.3f}",
            flush=True,
        )
        if crop["f1"] > best_f1:
            best_f1, bad = crop["f1"], 0
            save_atomic(
                {
                    "model": model.state_dict(),
                    "threshold": thr,
                    "img_size": IMG_SIZE,
                    "class_names": CLASS_NAMES_3,
                    "outputs": 3,
                    "val_metrics": crop,
                },
                a.out / "best.pt",
            )
        else:
            bad += 1
        save_atomic(
            {
                "model": model.state_dict(),
                "optimizer": opt.state_dict(),
                "scheduler": sched.state_dict(),
                "scaler": scaler.state_dict(),
                "epoch": epoch,
                "best_f1": best_f1,
                "bad": bad,
                "history": history,
                "settings": settings,
            },
            a.out / "last.pt",
        )
        (a.out / "metrics.json").write_text(json.dumps({"history": history}, indent=2))
        if bad >= a.patience:
            print("early stopping")
            break
    print(f"best GT crop F1 {best_f1:.4f}")


if __name__ == "__main__":
    main()
