"""Experimental B4 malignancy training on complete mammograms without YOLO."""
import argparse
import json
from pathlib import Path
import random
from zipfile import ZipFile

import cv2
import numpy as np
from PIL import Image
import torch
from torch.utils.data import DataLoader, Dataset

from scripts.proposal_correction.aggregate_cached import metrics
from .architecture_data import incomplete_training_images, load_cohorts
from .baseline import CHECKPOINTS, sha256
from .cls_utils import IMG_SIZE, eval_transform, train_transform
from .global_local import NATIVE_DEV_SHA
from .localized_b4 import load_b4
from .native_p2 import decode, read_dev
from .staged_b4 import set_stage
from .sustained_detector import coverage, save_json
from .train_classifier import save_atomic, seed_all


class Mammograms(Dataset):
    def __init__(self, root, cohort, transform):
        self.items = [(root / f"{i:05}.png", float(rows.label.eq("malignant").any()))
                      for i, (_, rows) in enumerate(cohort.groupby("image_uid", sort=True))]
        self.transform = transform

    def __len__(self):
        return len(self.items)

    def __getitem__(self, index):
        path, target = self.items[index]
        with Image.open(path) as image:
            return self.transform(image.convert("RGB")), torch.tensor(target, dtype=torch.float32)


def stage(args, train, dev, native):
    root = args.out / "full_image_inputs"
    root.mkdir(exist_ok=True)
    with ZipFile(args.native_dev_archive) as archive:
        dev_index = {item["uid"]: item for item in json.loads(archive.read("fingerprints.json"))["images"]}
        for split, cohort in (("train", train), ("val", dev)):
            directory = root / split
            directory.mkdir(exist_ok=True)
            for i, (uid, rows) in enumerate(cohort.groupby("image_uid", sort=True)):
                path = directory / f"{i:05}.png"
                if path.exists():
                    continue
                if split == "train":
                    fingerprint = native[uid]
                    source = args.raw_train / uid / Path(fingerprint["filename"]).name
                    if sha256(source) != fingerprint["sha256"]:
                        raise ValueError("Native training JPEG changed")
                    image = decode(cv2.imread(str(source), cv2.IMREAD_GRAYSCALE), rows)
                else:
                    image = read_dev(archive, dev_index, uid, rows)
                # Keep the whole field of view and its aspect ratio before the B4 transform.
                h, w = image.shape
                scale = IMG_SIZE / max(h, w)
                reduced = cv2.resize(image, (round(w * scale), round(h * scale)),
                                     interpolation=cv2.INTER_AREA)
                temporary = path.with_suffix(".tmp")
                Image.fromarray(reduced).save(temporary, format="PNG")
                temporary.replace(path)
    return root


@torch.inference_mode()
def evaluate(model, loader):
    model.eval()
    y, scores = [], []
    for x, target in loader:
        y.extend(target.numpy().astype(bool))
        scores.extend(model(x.cuda()).flatten().sigmoid().cpu().numpy())
    scores = np.asarray(scores)
    return metrics(np.asarray(y), scores >= .5, scores)


def run(args):
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is required; use the authorized Colab runtime")
    seed_all(42)
    if sha256(args.b4) != CHECKPOINTS["classifier"][1] or sha256(args.native_dev_archive) != NATIVE_DEV_SHA:
        raise ValueError("Frozen B4 or native development archive changed")
    train, _, dev = load_cohorts(args.manifest, args.corrected)
    excluded = incomplete_training_images(args.excluded_source_rows)
    native = json.loads(args.native_train_fingerprints.read_text())
    coverage(args.manifest, args.corrected, native, excluded)
    train = train.loc[~train.image_uid.isin(excluded)]
    args.out.mkdir(parents=True, exist_ok=True)
    identity_path = args.out / "run_identity.json"
    identity = {k: sha256(v) for k, v in vars(args).items() if isinstance(v, Path) and v.is_file()}
    identity.update(source=sha256(Path(__file__)), epochs=args.epochs, torch=str(torch.__version__))
    if identity_path.exists() and json.loads(identity_path.read_text()) != identity:
        raise ValueError("Resume requires the exact original artifacts and code")
    save_json(identity_path, identity)
    root = stage(args, train, dev, {item["uid"]: item for item in native})

    generator = torch.Generator().manual_seed(42)
    loader = DataLoader(Mammograms(root / "train", train, train_transform()),
                        batch_size=8, shuffle=True, generator=generator)
    val_loader = DataLoader(Mammograms(root / "val", dev, eval_transform()), batch_size=16)
    model = load_b4(args.b4, "cuda")
    model.classifier[-1].reset_parameters()
    optimizer = torch.optim.AdamW([{"params": model.features.parameters(), "lr": 2e-5},
                                   {"params": model.classifier.parameters(), "lr": 1e-4}])
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs)
    last = args.out / "last.pt"
    history, start, best_epoch, best_auc = [], 0, 0, -1.
    if last.exists():
        state = torch.load(last, map_location="cpu", weights_only=False)
        model.load_state_dict(state["model"])
        optimizer.load_state_dict(state["optimizer"])
        scheduler.load_state_dict(state["scheduler"])
        history, start, best_epoch, best_auc = state["history"], state["epoch"], state["best_epoch"], state["best_auc"]
        generator.set_state(state["loader"])
        random.setstate(state["random"])
        np.random.set_state(state["numpy"])
        torch.set_rng_state(state["torch"])
        torch.cuda.set_rng_state_all(state["cuda"])
    for epoch in range(start + 1, args.epochs + 1):
        if epoch - 1 - best_epoch >= 8:
            break
        set_stage(model, 7 if epoch <= 2 else 6)
        for images, labels in loader:
            optimizer.zero_grad(set_to_none=True)
            loss = torch.nn.functional.binary_cross_entropy_with_logits(
                model(images.cuda()).flatten(), labels.cuda())
            loss.backward()
            optimizer.step()
        scheduler.step()
        result = evaluate(model, val_loader)
        history.append({"epoch": epoch, **result})
        if result["auc"] > best_auc:
            best_epoch, best_auc = epoch, result["auc"]
            save_atomic({"model": model.state_dict(), "img_size": IMG_SIZE, "epoch": epoch,
                         "threshold": .5}, args.out / f"best-epoch-{epoch:03}.pt")
        save_atomic({"model": model.state_dict(), "optimizer": optimizer.state_dict(),
                     "scheduler": scheduler.state_dict(), "epoch": epoch,
                     "history": history, "best_epoch": best_epoch, "best_auc": best_auc,
                     "loader": generator.get_state(), "random": random.getstate(),
                     "numpy": np.random.get_state(), "torch": torch.get_rng_state(),
                     "cuda": torch.cuda.get_rng_state_all()}, last)
        save_json(args.out / "metrics.json", {"selected_epoch": best_epoch, "history": history})
        print(json.dumps(history[-1]), flush=True)
    save_json(args.out / "metrics.json", {"selected_epoch": best_epoch, "history": history})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "corrected", "native-train-fingerprints", "excluded-source-rows",
                 "raw-train", "native-dev-archive", "b4", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--epochs", type=int, choices=range(10, 51), default=30, metavar="10–50")
    run(parser.parse_args())


if __name__ == "__main__":
    main()
