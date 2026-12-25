"""Reusable frozen B4/KNN inference with the existing schema_version 1.0 JSON."""

import joblib
import torch
from torch import nn
from .cls_utils import build_model
from .feature_knn import B4_SHA, digest, predict_embeddings


class B4KNN(nn.Module):
    def __init__(self, b4_checkpoint, knn_artifact):
        super().__init__()
        if digest(b4_checkpoint) != B4_SHA:
            raise ValueError('Frozen B4 hash mismatch')
        self.encoder = build_model(pretrained=False)
        checkpoint = torch.load(b4_checkpoint, map_location='cpu', weights_only=True)
        self.encoder.load_state_dict(checkpoint['model'])
        self.encoder.requires_grad_(False).eval()
        # Load only the locally produced, trusted artifact; pickle is executable.
        self.estimator = joblib.load(knn_artifact)

    def train(self, mode=True):
        super().train(False)
        return self

    def forward(self, x):
        with torch.inference_mode():
            z = self.encoder.avgpool(self.encoder.features(x)).flatten(1).cpu().numpy()
            p = predict_embeddings(self.estimator, z)
            p = torch.as_tensor(p, device=x.device, dtype=x.dtype).clamp(1e-7, 1 - 1e-7)
            return torch.logit(p).reshape(-1, 1)


def build_knn_pipeline(detector_weights, b4_checkpoint, knn_artifact, device=None, **kwargs):
    from .pipeline import MammogramPipeline

    pipeline = MammogramPipeline(detector_weights, b4_checkpoint, device=device, **kwargs)
    pipeline.classifier = B4KNN(b4_checkpoint, knn_artifact).to(pipeline.device).eval()
    pipeline.threshold = 0.5
    return pipeline
