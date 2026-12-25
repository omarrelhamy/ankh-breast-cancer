"""Small supervised lesion segmenter. Genuine paired ROI masks are mandatory.

This component is untrained until a mask-verified training run is completed.
Bounding boxes and image thresholding are never substituted for supervision.
"""

import hashlib
import json
from pathlib import Path
import numpy as np
from PIL import Image
import torch
from torch import nn
from torch.utils.data import Dataset, DataLoader


class SmallSegmenter(nn.Module):
    def __init__(self):
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Conv2d(1, 16, 3, padding=1), nn.ReLU(), nn.Conv2d(16, 16, 3, padding=1), nn.ReLU()
        )
        self.context = nn.Sequential(
            nn.MaxPool2d(2), nn.Conv2d(16, 32, 3, padding=1), nn.ReLU(), nn.Conv2d(32, 32, 3, padding=1), nn.ReLU()
        )
        self.head = nn.Sequential(nn.Conv2d(48, 16, 3, padding=1), nn.ReLU(), nn.Conv2d(16, 1, 1))

    def forward(self, x):
        shallow = self.encoder(x)
        deep = torch.nn.functional.interpolate(
            self.context(shallow), size=x.shape[-2:], mode='bilinear', align_corners=False
        )
        return self.head(torch.cat([shallow, deep], dim=1))


def verify_records(records):
    owners = {}
    for row in records:
        if row['split'] not in {'train', 'val'} or row.get('mask_source') != 'expert_roi':
            raise ValueError('Only development images and genuine expert ROI masks allowed')
        if not row.get('patient_id'):
            raise ValueError('Patient ID required')
        if row['patient_id'] in owners and owners[row['patient_id']] != row['split']:
            raise ValueError('Segmentation patient leakage')
        owners[row['patient_id']] = row['split']
        for key in ['image', 'mask']:
            p = Path(row[key])
            if hashlib.sha256(p.read_bytes()).hexdigest() != row[key + '_sha256']:
                raise ValueError('Segmentation input hash mismatch')
        with Image.open(row['image']) as image, Image.open(row['mask']) as mask:
            if image.size != mask.size:
                raise ValueError('Image and genuine mask coordinates do not align')
            values = np.unique(np.asarray(mask.convert('L')))
            if not set(values).issubset({0, 255}) or 255 not in values:
                raise ValueError('Expected nonempty binary source ROI mask')
    if set(owners.values()) != {'train', 'val'}:
        raise ValueError('Both supervised development splits required')


class PairedMasks(Dataset):
    def __init__(self, rows, size=256):
        self.rows, self.size = rows, size

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, index):
        row = self.rows[index]
        with Image.open(row['image']) as image, Image.open(row['mask']) as mask:
            x = (
                np.array(image.convert('L').resize((self.size, self.size), Image.Resampling.BILINEAR), dtype=np.float32)
                / 255
            )
            y = (
                np.array(mask.convert('L').resize((self.size, self.size), Image.Resampling.NEAREST), dtype=np.float32)
                / 255
            )
        return torch.from_numpy(x[None]), torch.from_numpy(y[None])


def overlap_metrics(pred, truth):
    pred, truth = pred.bool(), truth.bool()
    intersection = (pred & truth).sum().item()
    union = (pred | truth).sum().item()
    return dict(
        dice=2 * intersection / max(pred.sum().item() + truth.sum().item(), 1), iou=intersection / max(union, 1)
    )


def train(records, out, epochs=15, device='cpu'):
    verify_records(records)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    torch.manual_seed(42)
    model = SmallSegmenter().to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=0.001)
    loaders = {
        split: DataLoader(
            PairedMasks([r for r in records if r['split'] == split]), batch_size=8, shuffle=split == 'train'
        )
        for split in ['train', 'val']
    }
    history = []
    best = -1
    for epoch in range(epochs):
        model.train()
        for x, y in loaders['train']:
            x, y = x.to(device), y.to(device)
            optimizer.zero_grad()
            logits = model(x)
            p = logits.sigmoid()
            loss = (
                nn.functional.binary_cross_entropy_with_logits(logits, y)
                + 1
                - (2 * (p * y).sum() + 1) / (p.sum() + y.sum() + 1)
            )
            loss.backward()
            optimizer.step()
        model.eval()
        scores = []
        with torch.inference_mode():
            for x, y in loaders['val']:
                p = model(x.to(device)).sigmoid().cpu() >= 0.5
                scores.extend(overlap_metrics(a, b) for a, b in zip(p, y))
        measured = {key: float(np.mean([s[key] for s in scores])) for key in ['dice', 'iou']}
        history.append(dict(epoch=epoch + 1, **measured))
        if measured['dice'] > best:
            best = measured['dice']
            torch.save(dict(model=model.state_dict(), threshold=0.5, trained=True, input_size=256), out / 'best.pt')
        (out / 'metrics.json').write_text(json.dumps(dict(history=history, holdout_access=False), indent=2))
    return model


@torch.inference_mode()
def segment_crop(checkpoint, image, device='cpu'):
    ckpt = torch.load(checkpoint, map_location='cpu', weights_only=True)
    if ckpt.get('trained') is not True:
        raise ValueError('Untrained segmentation checkpoint')
    model = SmallSegmenter().to(device).eval()
    model.load_state_dict(ckpt['model'])
    image = image.convert('L')
    size = image.size
    x = np.array(image.resize((256, 256), Image.Resampling.BILINEAR), dtype=np.float32) / 255
    p = model(torch.from_numpy(x[None, None]).to(device)).sigmoid()[0, 0].cpu().numpy()
    # Resize probabilities, then threshold in the input crop coordinate system.
    p = np.asarray(Image.fromarray(p).resize(size, Image.Resampling.BILINEAR))
    return (p >= ckpt['threshold']).astype(np.uint8) * 255
