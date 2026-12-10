"""Model and transform definitions shared by training and inference."""
from __future__ import annotations

import torch.nn as nn
from PIL import Image
from torchvision import models, transforms

IMG_SIZE = 380  # native resolution of EfficientNet-B4
MEAN, STD = [0.485, 0.456, 0.406], [0.229, 0.224, 0.225]
CLASS_NAMES = ["benign", "malignant"]  # index 0 / 1 (alphabetical, matches ImageFolder)
CLASS_NAMES_3 = ["benign", "malignant", "normal"]  # Phase 3: detector boxes on normal tissue


class PadToSquare:
    """Pad to a square with black so resizing does not distort the lesion shape."""

    def __call__(self, img: Image.Image) -> Image.Image:
        w, h = img.size
        s = max(w, h)
        canvas = Image.new("RGB", (s, s), (0, 0, 0))
        canvas.paste(img, ((s - w) // 2, (s - h) // 2))
        return canvas


def build_model(pretrained: bool = True, outputs: int = 1) -> nn.Module:
    """EfficientNet-B4 with one logit (benign/malignant) or one per class (three-class)."""
    weights = models.EfficientNet_B4_Weights.IMAGENET1K_V1 if pretrained else None
    model = models.efficientnet_b4(weights=weights)
    in_features = model.classifier[1].in_features
    model.classifier = nn.Sequential(nn.Dropout(p=0.4, inplace=True), nn.Linear(in_features, outputs))
    return model


def malignant_probability(model, batch, outputs: int = 1):
    """Malignant probability for a batch from either a binary or a three-class model."""
    import torch
    logits = model(batch)
    if outputs == 1:
        return torch.sigmoid(logits.view(-1))
    return torch.softmax(logits, dim=1)[:, 1]


def eval_transform(size: int = IMG_SIZE):
    return transforms.Compose([
        PadToSquare(), transforms.Resize((size, size)),
        transforms.ToTensor(), transforms.Normalize(MEAN, STD),
    ])


def train_transform(size: int = IMG_SIZE):
    return transforms.Compose([
        PadToSquare(), transforms.Resize((size, size)),
        transforms.RandomHorizontalFlip(), transforms.RandomVerticalFlip(),
        transforms.RandomRotation(15),
        transforms.ColorJitter(brightness=0.2, contrast=0.2),
        transforms.ToTensor(), transforms.Normalize(MEAN, STD),
    ])
