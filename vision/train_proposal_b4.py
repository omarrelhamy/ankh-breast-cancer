"""Train B4 with the frozen annotated crops and cached detector-generated proposals."""
import argparse
import hashlib
import json
from pathlib import Path
import random
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
import pandas as pd
from PIL import Image
import torch
from torch import nn
from torch.utils.data import DataLoader, Dataset
from torchvision.datasets import ImageFolder

from scripts.proposal_correction.aggregate_cached import aggregate, load_shards, metrics
from .architecture_data import load_cohorts
from .baseline import CHECKPOINTS, sha256
from .cls_utils import IMG_SIZE, eval_transform, train_transform
from .common import pad_box
from .global_local import NATIVE_DEV_SHA
from .localized_b4 import load_b4
from .native_p2 import decode, read_dev
from .staged_b4 import stage_crops, set_stage
from .sustained_detector import save_json
from .train_classifier import save_atomic, seed_all


PROPOSAL_CLASSES = {"benign": 0, "malignant": 1, "background": 2}
TRAIN_ARCHIVE_SHA = "ca8c4cec6d9ac02f5693eba6a711bb32ee8b2dcc8eefdced1d88ca8434595232"


class MixedCrops(Dataset):
    def __init__(self, annotations, proposals, transform):
        self.items = [*annotations, *proposals]
        self.transform = transform

    def __len__(self):
        return len(self.items)

    def __getitem__(self, item):
        path, label = self.items[item]
        with Image.open(path) as image:
            return self.transform(image.convert("RGB")), label


def stage_proposals(root, rows, cohort, archive_path, is_train):
    import cv2

    groups = cohort.groupby("image_uid")
    root.mkdir()
    paths = []
    with ZipFile(archive_path) as archive:
        manifest = (json.loads(archive.read("native-training-fingerprints.json")) if is_train
                    else json.loads(archive.read("fingerprints.json"))["images"])
        index = {r["uid"]: r for r in manifest}
        for uid, proposals in rows.groupby("uid", sort=True):
            truth = groups.get_group(uid)
            if not proposals.patient.eq(truth.patient_id.iloc[0]).all():
                raise ValueError("Cached detector crop crosses patient identity")
            if is_train:
                item = index[uid]
                data = archive.read(f"native-train/{uid}/{item['filename']}")
                if hashlib.sha256(data).hexdigest() != item["sha256"]:
                    raise ValueError("Native training image changed")
                image = decode(cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_GRAYSCALE), truth)
            else:
                image = read_dev(archive, index, uid, truth)
            h, w = image.shape
            for i, proposal in proposals.iterrows():
                x, y, r, b = pad_box(proposal.bbox_xyxy, w, h, pad=.1)
                path = root / f"{i:05}.png"
                Image.fromarray(image[y:b, x:r]).save(path)
                paths.append((i, path, PROPOSAL_CLASSES.get(proposal.label, -1)))
    return [(path, label) for _, path, label in sorted(paths)]


@torch.inference_mode()
def score(model, loader, device):
    model.eval()
    targets, predictions = [], []
    for images, labels in loader:
        targets.extend(labels.numpy())
        predictions.append(model(images.to(device)).softmax(1).cpu().numpy())
    return np.asarray(targets), np.concatenate(predictions)


def evaluate(model, annotated, proposals, rows, dev, device):
    targets, output = score(model, annotated, device)
    crop = metrics(targets == 1, output[:, 1] >= .44, output[:, 1])
    labels, output = score(model, proposals, device)
    matched = (labels == 0) | (labels == 1)
    proposal = metrics(labels[matched] == 1, output[matched, 1] >= .44, output[matched, 1])
    background = labels == 2
    case_scores = {}
    for uid, candidates in rows.groupby("uid"):
        indices = candidates.index.to_numpy()
        case_scores[uid] = aggregate(np.array(candidates.bbox_xyxy.tolist()),
                                     candidates.detection_confidence.to_numpy(),
                                     1 - output[indices, 2], output[indices, 1])
    cases = dev.assign(truth=dev.label.eq("malignant")).groupby("image_uid").truth.max()
    scores = pd.Series(case_scores).reindex(cases.index, fill_value=0)
    baseline = (rows.groupby("uid").malignancy_probability.max()
                .reindex(cases.index, fill_value=0))
    reference = metrics(cases, baseline >= .36, baseline)
    candidate = metrics(cases, scores >= .36, scores)
    if (reference["tp"], reference["fp"]) != (135, 123):
        raise ValueError("Frozen mammogram baseline changed")
    candidate["delta_f1"] = candidate["f1"] - reference["f1"]
    return {"annotated_crops": crop, "matched_proposals": proposal,
            "background_count": int(background.sum()),
            "background_rejection_at_0_5": float((output[background, 2] >= .5).mean()),
            "mammograms": candidate, "baseline_mammograms": reference}


def run(args, root):
    device = torch.device("cuda")
    seed_all(42)
    train, _, dev = load_cohorts(args.manifest, args.corrected)
    train_rows, _ = load_shards(args.cache, "train", 192)
    dev_rows, _ = load_shards(args.cache, "dev", 348)
    if train_rows.label.value_counts().to_dict() != {"background": 287, "benign": 100, "malignant": 96}:
        raise ValueError("Proposal fit cohort changed")
    # Ambiguous development proposals are scored for mammogram inference.
    # They have no proposal-level supervision or assigned pathology.
    annotated = root / "annotated"
    stage_crops(args.archive, annotated)
    extra = stage_proposals(root / "proposal_train", train_rows, train, args.native_train_archive, True)
    dev_proposals = stage_proposals(root / "proposal_dev", dev_rows, dev, args.native_dev_archive, False)
    train_data = MixedCrops(ImageFolder(annotated / "train").samples, extra, train_transform())
    dev_crops = ImageFolder(annotated / "val", transform=eval_transform())
    proposal_data = MixedCrops([], dev_proposals, eval_transform())
    generator = torch.Generator().manual_seed(42)
    loader = DataLoader(train_data, batch_size=8, shuffle=True, generator=generator)
    dev_loader = DataLoader(dev_crops, batch_size=16)
    proposal_loader = DataLoader(proposal_data, batch_size=16)
    model = load_b4(args.b4, device)
    old_head = model.classifier[-1]
    head = nn.Linear(old_head.in_features, 3, device=device)
    with torch.no_grad():
        head.weight.zero_()
        head.bias.zero_()
        head.weight[1].copy_(old_head.weight[0])
        head.bias[1].copy_(old_head.bias[0])
    model.classifier[-1] = head
    optimizer = torch.optim.AdamW([{"params": model.features.parameters(), "lr": 2e-5},
                                   {"params": model.classifier.parameters(), "lr": 1e-4}],
                                  weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs)
    identity = {name: sha256(path) for name, path in vars(args).items()
                if isinstance(path, Path) and path.is_file()}
    identity["source"] = sha256(Path(__file__))
    identity["shards"] = {path.name: sha256(path) for path in sorted(args.cache.glob("*.npz"))
                          if path.name.startswith(("train_", "dev_"))}
    identity.update(epochs=args.epochs, torch=str(torch.__version__))
    weights = args.out / "last.pt"
    history, start, best_epoch, best = [], 0, 0, -1.
    if weights.exists():
        state = torch.load(weights, map_location="cpu", weights_only=False)
        if state["identity"] != identity:
            raise ValueError("Resume requires the original code and artifacts")
        model.load_state_dict(state["model"])
        optimizer.load_state_dict(state["optimizer"])
        scheduler.load_state_dict(state["scheduler"])
        history, start, best_epoch, best = state["history"], state["epoch"], state["best_epoch"], state["best"]
        generator.set_state(state["loader"])
        random.setstate(state["random"])
        np.random.set_state(state["numpy"])
        torch.set_rng_state(state["torch"])
        torch.cuda.set_rng_state_all(state["cuda"])
    for epoch in range(start + 1, args.epochs + 1):
        if epoch - 1 - best_epoch >= 8:
            break
        set_stage(model, 7 if epoch <= 2 else 6)
        loss_sum = 0.
        for images, labels in loader:
            optimizer.zero_grad(set_to_none=True)
            loss = nn.functional.cross_entropy(model(images.to(device)), labels.to(device))
            loss.backward()
            optimizer.step()
            loss_sum += loss.item() * len(labels)
        scheduler.step()
        report = evaluate(model, dev_loader, proposal_loader, dev_rows, dev, device)
        report.update(epoch=epoch, loss=loss_sum / len(train_data))
        history.append(report)
        f1 = report["annotated_crops"]["f1"]
        if f1 > best:
            best, best_epoch = f1, epoch
            save_atomic({"model": model.state_dict(), "img_size": IMG_SIZE, "epoch": epoch,
                         "classes": PROPOSAL_CLASSES}, args.out / f"best-epoch-{epoch:03}.pt")
        save_atomic({"model": model.state_dict(), "optimizer": optimizer.state_dict(),
                     "scheduler": scheduler.state_dict(), "epoch": epoch, "identity": identity,
                     "history": history, "best": best, "best_epoch": best_epoch,
                     "loader": generator.get_state(), "random": random.getstate(),
                     "numpy": np.random.get_state(), "torch": torch.get_rng_state(),
                     "cuda": torch.cuda.get_rng_state_all()}, weights)
        save_json(args.out / "metrics.json", {"selected_epoch": best_epoch, "history": history})
        print(json.dumps(report), flush=True)
    save_json(args.out / "metrics.json", {"selected_epoch": best_epoch, "history": history})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "native-train-archive", "native-dev-archive", "manifest",
                 "corrected", "cache", "b4", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--epochs", type=int, choices=range(10, 51), default=30, metavar="10–50")
    args = parser.parse_args()
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is required; use the authorized Colab runtime")
    if (sha256(args.b4) != CHECKPOINTS["classifier"][1] or
            sha256(args.native_train_archive) != TRAIN_ARCHIVE_SHA or
            sha256(args.native_dev_archive) != NATIVE_DEV_SHA):
        raise ValueError("Frozen checkpoint or native archive changed")
    args.out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="ankh-proposal-crops-") as directory:
        run(args, Path(directory))


if __name__ == "__main__":
    main()
