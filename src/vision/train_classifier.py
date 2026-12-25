"""Stage 2: fine-tune EfficientNet-B4 (ImageNet weights) with Focal Loss on cropped lesions."""

import argparse
import json
import random
import os
import hashlib
import tempfile
from pathlib import Path

import numpy as np
import torch
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score, roc_auc_score
from torch.utils.data import DataLoader
from torchvision import datasets

if __package__:
    from .cls_utils import CLASS_NAMES, IMG_SIZE, build_model, eval_transform, train_transform
else:
    from cls_utils import CLASS_NAMES, IMG_SIZE, build_model, eval_transform, train_transform
if __package__:
    from .losses import BinaryFocalLoss
else:
    from losses import BinaryFocalLoss


def seed_all(s):
    random.seed(s)
    np.random.seed(s)
    torch.manual_seed(s)
    torch.cuda.manual_seed_all(s)


@torch.no_grad()
def predict(model, loader, device, loss_fn=None):
    model.eval()
    probs, ys, validation_loss = [], [], 0.0
    for x, y in loader:
        logits = model(x.to(device)).view(-1)
        p = torch.sigmoid(logits).cpu().numpy()
        if loss_fn is not None:
            validation_loss += loss_fn(logits, y.to(device)).item() * len(y)
        probs.append(p)
        ys.append(y.numpy())
    result = (np.concatenate(probs), np.concatenate(ys))
    return (*result, validation_loss / len(loader.dataset)) if loss_fn is not None else result


def metrics_at(probs, ys, thr):
    pred = (probs >= thr).astype(int)
    tn, fp, fn, tp = confusion_matrix(ys, pred, labels=[0, 1]).ravel()
    return dict(
        threshold=float(thr),
        f1=float(f1_score(ys, pred, zero_division=0)),
        precision=float(precision_score(ys, pred, zero_division=0)),
        recall=float(recall_score(ys, pred, zero_division=0)),
        auc=float(roc_auc_score(ys, probs)) if len(set(ys)) > 1 else float("nan"),
        tn=int(tn),
        fp=int(fp),
        fn=int(fn),
        tp=int(tp),
    )


def best_threshold(probs, ys):
    grid = np.linspace(0.05, 0.95, 91)
    scores = [f1_score(ys, (probs >= t).astype(int), zero_division=0) for t in grid]
    return float(grid[int(np.argmax(scores))])


def save_atomic(payload, path):
    """Replace checkpoint only after a complete write (use on trusted local/Drive paths)."""
    path = Path(path)
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".pt", delete=False) as file:
        temporary = Path(file.name)
    try:
        torch.save(payload, temporary)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=Path("data/classifier"))
    ap.add_argument("--out", type=Path, default=Path("runs/classifier"))
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--weight-decay", type=float, default=1e-4)
    ap.add_argument("--data-identity", default="", help="Experiment input/code identity for safe resume")
    ap.add_argument("--gamma", type=float, default=2.0, help="Focal Loss gamma")
    ap.add_argument(
        "--alpha", default="auto", help="weight of the malignant class, or 'auto' (= benign share of train set)"
    )
    ap.add_argument("--freeze-epochs", type=int, default=2, help="epochs with the backbone frozen (head only)")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--patience", type=int, default=8)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--resume", type=Path, help="trusted last.pt from an interrupted run")
    if __package__:
        from .config import parse_args
    else:
        from config import parse_args
    a = parse_args(ap, argv)

    if a.weight_decay < 0:
        ap.error("weight-decay must be nonnegative")
    seed_all(a.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if a.resume and (a.resume.resolve() != (a.out / "last.pt").resolve() or not (a.out / "best.pt").is_file()):
        ap.error("Resume from last.pt in the same run directory, with best.pt present.")
    a.out.mkdir(parents=True, exist_ok=True)

    train_ds = datasets.ImageFolder(a.data / "train", transform=train_transform())
    val_ds = datasets.ImageFolder(a.data / "val", transform=eval_transform())
    if train_ds.classes != CLASS_NAMES or val_ds.classes != CLASS_NAMES:
        raise ValueError("Train and validation must contain benign and malignant classes.")
    mk = lambda ds, sh: DataLoader(
        ds, batch_size=a.batch, shuffle=sh, num_workers=a.workers, pin_memory=device.type == "cuda", drop_last=False
    )
    train_dl, val_dl = mk(train_ds, True), mk(val_ds, False)

    n_mal = sum(train_ds.targets)
    n_ben = len(train_ds.targets) - n_mal
    alpha = n_ben / (n_ben + n_mal) if a.alpha == "auto" else float(a.alpha)
    print(f"train: {n_ben} benign / {n_mal} malignant  | focal gamma={a.gamma} alpha={alpha:.3f}  | device={device}")

    model = build_model(pretrained=not bool(a.resume)).to(device)
    if a.data_identity and not a.resume:
        from torchvision.models import EfficientNet_B4_Weights

        source = Path(torch.hub.get_dir()) / "checkpoints" / Path(EfficientNet_B4_Weights.IMAGENET1K_V1.url).name
        pretrained_hash = hashlib.sha256(source.read_bytes()).hexdigest()
        if not pretrained_hash.startswith("23ab8bcd"):
            raise ValueError("ImageNet V1 source hash prefix mismatch")
        (a.out / "pretrained_source.json").write_text(
            json.dumps({"weights": "IMAGENET1K_V1", "sha256": pretrained_hash}, indent=2)
        )
    loss_fn = BinaryFocalLoss(gamma=a.gamma, alpha=alpha)
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=a.weight_decay)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=a.epochs)
    use_amp = device.type == "cuda"
    scaler = torch.amp.GradScaler(enabled=use_amp)

    best_f1, bad, history, start_epoch = -1.0, 0, [], 1
    settings = {key: str(value) if isinstance(value, Path) else value for key, value in vars(a).items()}
    manifest_path = a.data.parent / "manifest.csv"
    settings["manifest_sha256"] = (
        hashlib.sha256(manifest_path.read_bytes()).hexdigest() if manifest_path.exists() else None
    )
    if a.resume:
        state = torch.load(a.resume, map_location=device, weights_only=False)
        for key in (
            "epochs",
            "batch",
            "lr",
            "gamma",
            "alpha",
            "freeze_epochs",
            "seed",
            "workers",
            "patience",
            "manifest_sha256",
            "weight_decay",
            "data_identity",
        ):
            previous = state["settings"].get(
                key, 1e-4 if key == "weight_decay" else "" if key == "data_identity" else None
            )
            if previous != settings[key]:
                raise ValueError(f"Resume setting changed: {key}; start a new experiment instead")
        model.load_state_dict(state["model"])
        opt.load_state_dict(state["optimizer"])
        sched.load_state_dict(state["scheduler"])
        scaler.load_state_dict(state["scaler"])
        best_f1, bad, history = state["best_f1"], state["bad"], state["history"]
        start_epoch = state["epoch"] + 1
        torch.set_rng_state(state["torch_rng"].cpu())
        random.setstate(state["python_rng"])
        np.random.set_state(state["numpy_rng"])
        if device.type == "cuda" and state.get("cuda_rng") is not None:
            torch.cuda.set_rng_state_all([s.cpu() for s in state["cuda_rng"]])
        if bad >= a.patience or start_epoch > a.epochs:
            raise ValueError("Run already reached early stopping or the configured epoch limit.")
        print(f"Resuming at epoch {start_epoch}; best validation F1 {best_f1:.3f}")
    elif (a.out / "last.pt").exists() or (a.out / "best.pt").exists():
        raise ValueError("Output has checkpoints; use --resume or a fresh run folder")
    (a.out / "settings.json").write_text(json.dumps(settings, indent=2))
    for epoch in range(start_epoch, a.epochs + 1):
        for p in model.features.parameters():
            p.requires_grad = epoch > a.freeze_epochs
        model.train()
        if epoch <= a.freeze_epochs:
            model.features.eval()  # frozen backbone also keeps batch-normalization statistics fixed
        run = 0.0
        for x, y in train_dl:
            x, y = x.to(device), y.to(device)
            opt.zero_grad(set_to_none=True)
            with torch.amp.autocast(device_type=device.type, enabled=use_amp):
                loss = loss_fn(model(x), y)
            scaler.scale(loss).backward()
            scaler.step(opt)
            scaler.update()
            run += loss.item() * len(y)
        sched.step()

        vp, vy, validation_loss = predict(model, val_dl, device, loss_fn)
        thr = best_threshold(vp, vy)
        vm = metrics_at(vp, vy, thr)
        history.append(dict(epoch=epoch, train_loss=run / len(train_dl.dataset), validation_loss=validation_loss, **vm))
        print(
            f"epoch {epoch:02d} loss {history[-1]['train_loss']:.4f} | val F1 {vm['f1']:.3f} "
            f"AUC {vm['auc']:.3f} recall {vm['recall']:.3f} @thr {thr:.2f}"
        )
        if vm["f1"] > best_f1:
            best_f1, bad = vm["f1"], 0
            save_atomic(
                {
                    "model": model.state_dict(),
                    "threshold": thr,
                    "img_size": IMG_SIZE,
                    "class_names": CLASS_NAMES,
                    "val_metrics": vm,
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
                "torch_rng": torch.get_rng_state(),
                "python_rng": random.getstate(),
                "numpy_rng": np.random.get_state(),
                "cuda_rng": torch.cuda.get_rng_state_all() if device.type == "cuda" else None,
            },
            a.out / "last.pt",
        )
        (a.out / "metrics.json").write_text(json.dumps({"history": history}, indent=2))
        if bad >= a.patience:
            print("early stopping")
            break

    ckpt = torch.load(a.out / "best.pt", map_location=device, weights_only=True)
    model.load_state_dict(ckpt["model"])
    result = {"validation": ckpt["val_metrics"], "history": history}
    print("Validation complete.")
    (a.out / "metrics.json").write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
