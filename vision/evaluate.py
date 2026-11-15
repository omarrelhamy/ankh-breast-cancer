"""Recompute detector and annotated-crop metrics on validation only.

Extracted from workflow cell 19. This is not the frozen M3 full-pipeline evaluator.
No threshold search, training, download, or holdout execution.
"""
import argparse
import json
from pathlib import Path

from .config import parse_args


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, required=True, help='Prepared dataset root; reads val images only')
    parser.add_argument('--detector', type=Path, required=True)
    parser.add_argument('--classifier', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True, help='New output directory')
    parser.add_argument('--device', default=None, help='cpu or cuda:0; defaults to available device')
    args = parse_args(parser)

    import torch
    from torch.utils.data import DataLoader
    from torchvision.datasets import ImageFolder
    from .baseline import sha256
    from .cls_utils import CLASS_NAMES
    from .pipeline import MammogramPipeline
    from .train_classifier import predict, metrics_at

    if args.out.exists():
        parser.error('Output exists; choose a fresh directory')
    # No user-selectable split: only validation is exposed to either model.
    crops = ImageFolder(args.data / 'classifier/val')
    if crops.classes != CLASS_NAMES:
        raise ValueError('Validation class order must be benign, malignant')
    for path in (args.data / 'detector/images/val', args.data / 'detector/labels/val'):
        if not path.is_dir():
            raise FileNotFoundError(path)
    hashes = {'detector': sha256(args.detector), 'classifier': sha256(args.classifier)}
    pipe = MammogramPipeline(args.detector, args.classifier, device=args.device)
    crops.transform = pipe.tf
    args.out.mkdir(parents=True, exist_ok=False)
    # Dedicated YAML avoids the archived Colab absolute path and exposes no test path.
    config = args.out / 'validation.yaml'
    config.write_text('path: ' + json.dumps(str((args.data / 'detector').resolve())) +
                      '\ntrain: images/val\nval: images/val\nnames:\n  0: lesion\n', encoding='utf-8')
    detector = pipe.detector.val(data=str(config.resolve()), split='val', imgsz=1024,
                                device=pipe.det_device, conf=0.001,
                                project=str(args.out.resolve()), name='detector',
                                plots=False, workers=0)
    probability, truth = predict(pipe.classifier, DataLoader(crops, batch_size=16, num_workers=0), pipe.device)
    result = {'split': 'val', 'training': False, 'final_test_access': False,
              'checkpoint_sha256': hashes,
              'detector': {'map50': float(detector.box.map50), 'recall': float(detector.box.mr)},
              'classifier': metrics_at(probability, truth, pipe.threshold),
              'torch_version': torch.__version__}
    (args.out / 'metrics.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
