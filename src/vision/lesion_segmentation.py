"""Lesion outlines: a small U-Net that segments the lesion inside a detector box crop.

Optional add-on to the frozen imaging system (vision.system). It never changes a box,
a malignancy probability or the decision; it only draws an outline inside each box.

Training data are the CBIS-DDSM ROI masks (drawn by radiologists), cropped around each
lesion's box exactly like the classifier crops (10% padding). The patient split is the
project split manifest, so train/val/test patients never mix.

Steps (each writes into --out):

  build    one PNG pair (context crop + mask) per lesion and crops.csv
             python -m vision.lesion_segmentation build --raw CBIS --manifest manifest.csv --out seg
  train    U-Net on train crops; the epoch with the best validation Dice is kept
             python -m vision.lesion_segmentation train --out seg
  evaluate Dice / IoU on val, and on test only with --split test (run once, never tune on it)
             python -m vision.lesion_segmentation evaluate --out seg --split val

Every crop is scored two ways: on the ground-truth box (best case) and on a randomly
shifted / resized box (seeded), which imitates the error of a detector box. A trivial
baseline (an ellipse filling the box) is reported beside the U-Net so the gain is visible.
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path
from typing import TYPE_CHECKING

import cv2
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

if TYPE_CHECKING:
    import pandas as pd  # imported inside the functions that need it: the hosted dashboard has no pandas

SIZE = 256          # network input (square; crops are resized, aspect not kept)
CROP_PAD = 0.10     # same padding as the classifier crops and vision.system
CONTEXT_PAD = 0.40  # stored crops keep extra context so boxes can be jittered in training
STORE_SIDE = 512    # longest side of a stored context crop
JITTER = 0.15       # box shift / scale range for the "detector-like" boxes


# ---------------------------------------------------------------- model
def _block(cin, cout):
    return nn.Sequential(nn.Conv2d(cin, cout, 3, padding=1, bias=False), nn.BatchNorm2d(cout), nn.ReLU(inplace=True),
                         nn.Conv2d(cout, cout, 3, padding=1, bias=False), nn.BatchNorm2d(cout), nn.ReLU(inplace=True))


class UNet(nn.Module):
    """Plain 4-level U-Net, one grey input channel, one logit output channel."""

    def __init__(self, width=32):
        super().__init__()
        w = [width, width * 2, width * 4, width * 8, width * 16]
        self.down = nn.ModuleList([_block(1, w[0])] + [_block(w[i], w[i + 1]) for i in range(4)])
        self.up = nn.ModuleList([nn.ConvTranspose2d(w[i + 1], w[i], 2, stride=2) for i in reversed(range(4))])
        self.dec = nn.ModuleList([_block(w[i] * 2, w[i]) for i in reversed(range(4))])
        self.head = nn.Conv2d(w[0], 1, 1)

    def forward(self, x):
        h, w = x.shape[-2:]
        ph, pw = (-h) % 16, (-w) % 16
        x = F.pad(x, (0, pw, 0, ph))
        skips = []
        for i, block in enumerate(self.down):
            x = block(x if i == 0 else F.max_pool2d(x, 2))
            skips.append(x)
        x = skips.pop()
        for up, dec in zip(self.up, self.dec):
            x = dec(torch.cat([up(x), skips.pop()], dim=1))
        return self.head(x)[..., :h, :w]


def dice_iou(pred: np.ndarray, truth: np.ndarray):
    pred, truth = pred.astype(bool), truth.astype(bool)
    inter, union = (pred & truth).sum(), (pred | truth).sum()
    total = pred.sum() + truth.sum()
    return (2 * inter / total if total else 1.0), (inter / union if union else 1.0)


# ---------------------------------------------------------------- crops
def crop_box(box, context_box, store_hw):
    """Box (image coords) -> the same box in the stored context crop's pixel coords."""
    cx1, cy1, cx2, cy2 = context_box
    sy, sx = store_hw[0] / (cy2 - cy1), store_hw[1] / (cx2 - cx1)
    x1, y1, x2, y2 = box
    return (x1 - cx1) * sx, (y1 - cy1) * sy, (x2 - cx1) * sx, (y2 - cy1) * sy


def jitter_box(box, rng, amount=JITTER):
    """Shift each side's centre and size by up to +-amount of the box size (a detector-like box)."""
    x1, y1, x2, y2 = box
    w, h = x2 - x1, y2 - y1
    cx = (x1 + x2) / 2 + rng.uniform(-amount, amount) * w
    cy = (y1 + y2) / 2 + rng.uniform(-amount, amount) * h
    w *= 1 + rng.uniform(-amount, amount)
    h *= 1 + rng.uniform(-amount, amount)
    return cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2


def padded(box, pad=CROP_PAD, min_size=8):
    x1, y1, x2, y2 = box
    px, py = max((x2 - x1) * pad, min_size / 2), max((y2 - y1) * pad, min_size / 2)
    return x1 - px, y1 - py, x2 + px, y2 + py


def sample(image, mask, box, size=SIZE):
    """Cut the padded box out of a stored crop (zero outside) and resize to size x size."""
    x1, y1, x2, y2 = padded(box)
    w, h = max(x2 - x1, 1.0), max(y2 - y1, 1.0)
    # Affine map from the padded box to the network square, so boxes may leave the crop.
    m = np.array([[size / w, 0, -x1 * size / w], [0, size / h, -y1 * size / h]], dtype=np.float32)
    x = cv2.warpAffine(image, m, (size, size), flags=cv2.INTER_LINEAR, borderValue=0)
    y = None if mask is None else cv2.warpAffine(mask, m, (size, size), flags=cv2.INTER_NEAREST, borderValue=0)
    return x, y, (x1, y1, w, h)


def build(raw: Path, manifest: Path, out: Path, limit: int = 0):
    """Write a context crop and its ROI mask for every lesion in the manifest split."""
    import pandas as pd  # training/eval only; the hosted dashboard has no pandas
    from .common import apply_clahe, load_gray, mask_to_bbox, pad_box
    from .prepare_data import find_mask, list_images, load_cases, series_uid, splits_from_manifest

    cases = load_cases(raw / "csv")
    cases["full_uid"] = cases["image_file_path"].map(series_uid)
    cases, audit = splits_from_manifest(cases, manifest)
    jpeg = raw / "jpeg"
    (out / "crops").mkdir(parents=True, exist_ok=False)
    rows, stats = [], {"images": 0, "lesions": 0, "skipped_no_full": 0, "skipped_no_mask": 0, "mask_resized": 0}
    groups = [g for g in cases.groupby("full_uid") if g[1]["split"].iloc[0] != "excluded"]
    if limit:
        groups = groups[:limit]
    for n, (uid, g) in enumerate(groups):
        files = list_images(jpeg / uid)
        if not files:
            stats["skipped_no_full"] += 1
            continue
        gray = load_gray(files[0])
        H, W = gray.shape
        enh = apply_clahe(gray)
        stats["images"] += 1
        for i, (_, r) in enumerate(g.iterrows()):
            mask = find_mask(r, jpeg, (H, W), stats)
            box = mask_to_bbox(mask) if mask is not None else None
            if box is None:
                stats["skipped_no_mask"] += 1
                continue
            ctx = pad_box(box, W, H, pad=CONTEXT_PAD, min_size=64)
            cx1, cy1, cx2, cy2 = ctx
            scale = min(1.0, STORE_SIDE / max(cx2 - cx1, cy2 - cy1))
            dsize = (max(1, round((cx2 - cx1) * scale)), max(1, round((cy2 - cy1) * scale)))
            img_c = cv2.resize(enh[cy1:cy2, cx1:cx2], dsize, interpolation=cv2.INTER_AREA)
            msk_c = cv2.resize(np.where(mask[cy1:cy2, cx1:cx2] > 127, 255, 0).astype(np.uint8), dsize,
                               interpolation=cv2.INTER_NEAREST)
            name = f"{uid}_{i}"
            cv2.imwrite(str(out / "crops" / f"{name}.png"), img_c)
            cv2.imwrite(str(out / "crops" / f"{name}_mask.png"), msk_c)
            bx1, by1, bx2, by2 = crop_box(box, ctx, msk_c.shape)
            rows.append(dict(name=name, split=r["split"], patient_id=r["patient_id"], image_uid=uid,
                             abnormality_type=r["abnormality_type"], label=int(r["label"]),
                             bx1=bx1, by1=by1, bx2=bx2, by2=by2, box_w=box[2] - box[0], box_h=box[3] - box[1]))
            stats["lesions"] += 1
        if n % 200 == 0:
            print(f"build {n}/{len(groups)} images, {stats['lesions']} lesions", flush=True)
    df = pd.DataFrame(rows)
    if df.groupby("patient_id").split.nunique().gt(1).any():
        raise ValueError("Segmentation patient leakage across splits")
    df.to_csv(out / "crops.csv", index=False)
    audit.pop("excluded_patients", None)
    audit.update(stats=stats, counts=df.groupby(["split", "abnormality_type"]).size().unstack().to_dict())
    (out / "build_audit.json").write_text(json.dumps(audit, indent=2, default=str))
    print(json.dumps(audit["counts"]), json.dumps(stats))
    return df


# ---------------------------------------------------------------- data
def load_crop(out: Path, name: str):
    img = cv2.imread(str(out / "crops" / f"{name}.png"), cv2.IMREAD_GRAYSCALE)
    msk = cv2.imread(str(out / "crops" / f"{name}_mask.png"), cv2.IMREAD_GRAYSCALE)
    if img is None or msk is None:
        raise FileNotFoundError(name)
    return img, msk


class Crops(torch.utils.data.Dataset):
    def __init__(self, out: Path, rows: pd.DataFrame, train: bool, seed: int = 0):
        self.out, self.rows, self.train, self.seed = out, rows.reset_index(drop=True), train, seed

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        r = self.rows.iloc[i]
        img, msk = load_crop(self.out, r["name"])
        box = (r.bx1, r.by1, r.bx2, r.by2)
        rng = random.Random() if self.train else random.Random(self.seed * 100003 + i)
        if self.train and rng.random() < 0.8:
            box = jitter_box(box, rng)
        x, y, _ = sample(img, msk, box)
        if self.train:
            if rng.random() < 0.5:
                x, y = x[:, ::-1], y[:, ::-1]
            if rng.random() < 0.5:
                x, y = x[::-1], y[::-1]
            k = rng.randrange(4)
            x, y = np.rot90(x, k), np.rot90(y, k)
            x = np.clip(x.astype(np.float32) * rng.uniform(0.85, 1.15) + rng.uniform(-20, 20), 0, 255)
        x = torch.from_numpy(np.ascontiguousarray(x, dtype=np.float32)[None] / 255.0)
        y = torch.from_numpy((np.ascontiguousarray(y) > 127).astype(np.float32)[None])
        return x, y


def loss_fn(logits, y):
    p = torch.sigmoid(logits)
    inter = (p * y).sum((1, 2, 3))
    soft_dice = 1 - (2 * inter + 1) / (p.sum((1, 2, 3)) + y.sum((1, 2, 3)) + 1)
    return F.binary_cross_entropy_with_logits(logits, y) + soft_dice.mean()


def to_mask(prob: np.ndarray, threshold: float = 0.5):
    """Threshold and keep the largest connected component (one lesion per box)."""
    m = (prob >= threshold).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    if n <= 1:
        return m
    return (lab == 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))).astype(np.uint8)


# ---------------------------------------------------------------- train / evaluate
def _device(name=None):
    return torch.device(name or ("cuda" if torch.cuda.is_available() else "cpu"))


@torch.no_grad()
def score(model, out: Path, rows: pd.DataFrame, device, jitter: bool, seed: int = 7):
    """Per-lesion Dice / IoU in the 256 px network frame of the padded (maybe jittered) box.

    The ground-truth mask is cut with the same box, so a jittered box that misses part of
    the lesion is scored only on what it contains (the detector's miss is not counted twice)."""
    import pandas as pd  # training/eval only; the hosted dashboard has no pandas
    model.eval()
    res = []
    for i, r in enumerate(rows.itertuples()):
        img, msk = load_crop(out, r.name)
        box = (r.bx1, r.by1, r.bx2, r.by2)
        if jitter:
            box = jitter_box(box, random.Random(seed * 100003 + i))
        x, y, _ = sample(img, msk, box)
        prob = torch.sigmoid(model(torch.from_numpy(x[None, None].astype(np.float32) / 255).to(device)))[0, 0].cpu().numpy()
        pred = to_mask(prob)
        truth = y > 127
        ell = np.zeros_like(pred)  # baseline: ellipse inscribed in the unpadded box
        cv2.ellipse(ell, (SIZE // 2, SIZE // 2), (round(SIZE / (2 * (1 + 2 * CROP_PAD))),) * 2, 0, 0, 360, 1, -1)
        d, j = dice_iou(pred, truth)
        bd, bj = dice_iou(ell, truth)
        res.append(dict(name=r.name, abnormality_type=r.abnormality_type, label=r.label, dice=d, iou=j,
                        ellipse_dice=bd, ellipse_iou=bj, truth_px=int(truth.sum()), pred_px=int(pred.sum())))
    return pd.DataFrame(res)


def summarize(df: pd.DataFrame):
    def part(d):
        return {"n": int(len(d)), "dice": round(float(d.dice.mean()), 4), "iou": round(float(d.iou.mean()), 4),
                "dice_median": round(float(d.dice.median()), 4),
                "ellipse_dice": round(float(d.ellipse_dice.mean()), 4), "ellipse_iou": round(float(d.ellipse_iou.mean()), 4)}
    s = {"all": part(df)}
    for t, d in df.groupby("abnormality_type"):
        s[t] = part(d)
    return s


def train(out: Path, epochs=40, batch=32, lr=1e-3, width=32, workers=2, device=None, seed=42):
    import pandas as pd  # training/eval only; the hosted dashboard has no pandas
    torch.manual_seed(seed)
    random.seed(seed)
    np.random.seed(seed)
    dev = _device(device)
    rows = pd.read_csv(out / "crops.csv")
    tr, va = rows[rows.split.eq("train")], rows[rows.split.eq("val")]
    loader = torch.utils.data.DataLoader(Crops(out, tr, train=True), batch_size=batch, shuffle=True,
                                         num_workers=workers, drop_last=True, persistent_workers=workers > 0)
    model = UNet(width).to(dev)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=lr, total_steps=epochs * len(loader))
    scaler = torch.amp.GradScaler(enabled=dev.type == "cuda")
    best, log = -1.0, []
    for ep in range(1, epochs + 1):
        model.train()
        total = 0.0
        for x, y in loader:
            x, y = x.to(dev), y.to(dev)
            with torch.autocast(dev.type, enabled=dev.type == "cuda"):
                loss = loss_fn(model(x).float(), y)
            opt.zero_grad(set_to_none=True)
            scaler.scale(loss).backward()
            scaler.step(opt)
            scaler.update()
            sched.step()
            total += loss.item()
        val = score(model, out, va, dev, jitter=False)["dice"].mean()
        log.append({"epoch": ep, "loss": total / max(len(loader), 1), "val_dice": float(val)})
        print(f"epoch {ep}/{epochs} loss {log[-1]['loss']:.4f} val dice {val:.4f}", flush=True)
        if val > best:
            best = val
            torch.save({"model": model.state_dict(), "width": width, "size": SIZE, "crop_pad": CROP_PAD,
                        "epoch": ep, "val_dice": float(val)}, out / "unet_best.pt")
    pd.DataFrame(log).to_csv(out / "train_log.csv", index=False)
    print(f"best val dice {best:.4f}")


def load_model(path, device=None):
    ckpt = torch.load(path, map_location="cpu", weights_only=True)
    model = UNet(ckpt.get("width", 32))
    model.load_state_dict(ckpt["model"])
    return model.to(_device(device)).eval(), ckpt


def evaluate(out: Path, split: str, device=None):
    import pandas as pd  # training/eval only; the hosted dashboard has no pandas
    dev = _device(device)
    model, ckpt = load_model(out / "unet_best.pt", dev)
    rows = pd.read_csv(out / "crops.csv")
    rows = rows[rows.split.eq(split)]
    result = {"split": split, "checkpoint_epoch": ckpt.get("epoch"), "lesions": int(len(rows))}
    for mode, jit in (("gt_box", False), ("jittered_box", True)):
        df = score(model, out, rows, dev, jitter=jit)
        df.to_csv(out / f"scores_{split}_{mode}.csv", index=False)
        result[mode] = summarize(df)
    (out / f"metrics_{split}.json").write_text(json.dumps(result, indent=2))
    print(f"SEGMENTATION {split.upper()}:", json.dumps(result))
    return result


# ---------------------------------------------------------------- inference
class LesionSegmenter:
    """Outline for one box of a full mammogram (CLAHE-enhanced grey array, as in vision.system)."""

    def __init__(self, checkpoint, device=None, threshold=0.5, max_points=200):
        self.device = _device(device)
        self.model, ckpt = load_model(checkpoint, self.device)
        self.threshold, self.max_points = threshold, max_points

    @torch.no_grad()
    def outline(self, enh: np.ndarray, box_xyxy):
        """Polygon [[x, y], ...] in image pixels, or None when nothing is segmented."""
        x, _, (ox, oy, w, h) = sample(enh, None, tuple(float(v) for v in box_xyxy))
        t = torch.from_numpy(x[None, None].astype(np.float32) / 255).to(self.device)
        prob = torch.sigmoid(self.model(t))[0, 0].cpu().numpy()
        return mask_polygon(to_mask(prob, self.threshold), ox, oy, w / SIZE, h / SIZE, enh.shape, self.max_points)


def mask_polygon(mask, ox, oy, sx, sy, image_hw, max_points=200):
    contours, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    c = max(contours, key=cv2.contourArea)
    if cv2.contourArea(c) < 4:
        return None
    eps = 0.5
    while len(c) > max_points:
        c = cv2.approxPolyDP(c, eps, True)
        eps *= 1.5
    H, W = image_hw
    # Plain Python floats: the dashboard's polygon check rejects numpy number types.
    pts = [[round(float(min(max(ox + (px + 0.5) * sx, 0), W)), 1), round(float(min(max(oy + (py + 0.5) * sy, 0), H)), 1)]
           for px, py in c[:, 0, :]]
    return pts if len(pts) >= 3 else None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--raw", type=Path, required=True, help="CBIS-DDSM folder with csv/ and jpeg/")
    b.add_argument("--manifest", type=Path, required=True, help="project split manifest")
    b.add_argument("--out", type=Path, required=True)
    b.add_argument("--limit", type=int, default=0)
    t = sub.add_parser("train")
    t.add_argument("--out", type=Path, required=True)
    t.add_argument("--epochs", type=int, default=40)
    t.add_argument("--batch", type=int, default=32)
    t.add_argument("--lr", type=float, default=1e-3)
    t.add_argument("--workers", type=int, default=2)
    t.add_argument("--device")
    e = sub.add_parser("evaluate")
    e.add_argument("--out", type=Path, required=True)
    e.add_argument("--split", choices=["val", "test"], default="val")
    e.add_argument("--device")
    a = ap.parse_args()
    if a.cmd == "build":
        build(a.raw, a.manifest, a.out, a.limit)
    elif a.cmd == "train":
        train(a.out, a.epochs, a.batch, a.lr, workers=a.workers, device=a.device)
    else:
        evaluate(a.out, a.split, a.device)


if __name__ == "__main__":
    main()
