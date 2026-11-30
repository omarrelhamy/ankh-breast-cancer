"""One GPU-only B4 adaptation using all verified training crops."""
import argparse
import hashlib
import json
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import cv2
import numpy as np
import torch
from torch.utils.data import DataLoader
from torchvision.datasets import ImageFolder

from .architecture_data import load_cohorts, local_cache
from .baseline import CHECKPOINTS, sha256
from .cls_utils import CLASS_NAMES, IMG_SIZE, eval_transform, train_transform
from .common import apply_clahe
from .global_local import NATIVE_DEV_SHA
from .localized_b4 import crop_tensor, load_b4
from .losses import BinaryFocalLoss
from .meeting_replay import metrics
from .train_classifier import save_atomic, seed_all

CROP_ARCHIVE_SHA = '08b0cd0a53352b7117e3b695d4373248cc3d734c7e9bd1492333af5c1041a519'
BASELINE_F1 = .726790450928382
THRESHOLD = .44


def stage_crops(archive_path, directory):
    if sha256(archive_path) != CROP_ARCHIVE_SHA:
        raise ValueError('Training and validation crop archive changed')
    with ZipFile(archive_path) as archive:
        lineage = json.loads(archive.read('identity.json'))['data']['crops']
        if {split: len(rows) for split, rows in lineage.items()} != {'train': 2375, 'val': 405}:
            raise ValueError('Crop counts changed')
        if {row['patient_id'] for row in lineage['train']} & {row['patient_id'] for row in lineage['val']}:
            raise ValueError('Training and development crops share patients')
        lookup = {}
        for split, rows in lineage.items():
            for row in rows:
                path = Path(row['path'])
                if (len(path.parts) != 3 or path.parts[:2] != (split, row['label'])
                        or row['label'] not in CLASS_NAMES or path.suffix != '.jpg'):
                    raise ValueError('Unexpected crop lineage path')
                content = archive.read('prepared/classifier/' + path.as_posix())
                if hashlib.sha256(content).hexdigest() != row['sha256']:
                    raise ValueError('Crop content changed from verified lineage')
                target = directory / path
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open('xb') as destination:
                    destination.write(content)
                lookup[target] = row
    return lookup


def set_stage(model, first_trainable):
    model.train()
    for i, layer in enumerate(model.features):
        layer.requires_grad_(i >= first_trainable)
        layer.train(i >= first_trainable)


@torch.inference_mode()
def evaluate_crops(model, loader, kinds, objective, device):
    model.eval()
    labels, predictions, total_loss = [], [], 0.
    for x, y in loader:
        logits = model(x.to(device)).flatten()
        total_loss += objective(logits, y.to(device)).item() * len(y)
        predictions.extend(logits.sigmoid().cpu().numpy())
        labels.extend(y.numpy())
    labels, predictions = np.asarray(labels), np.asarray(predictions)
    return {'loss': total_loss / len(labels),
            'overall': metrics(labels, predictions, THRESHOLD),
            **{kind: metrics(labels[kinds == kind], predictions[kinds == kind], THRESHOLD)
               for kind in ('calc', 'mass')}}


@torch.inference_mode()
def score_pipeline(model, args, device):
    _, original_dev, dev = load_cohorts(args.manifest, args.corrected)
    cache = local_cache(args.cache, original_dev, dev)
    if sha256(args.native_dev_archive) != NATIVE_DEV_SHA:
        raise ValueError('Development full-image archive changed')
    y, reference, candidate = [], [], []
    transform = eval_transform()
    model.eval()
    with ZipFile(args.native_dev_archive) as archive:
        index = {r['uid']: r for r in json.loads(archive.read('fingerprints.json'))['images']}
        for uid, rows in dev.groupby('image_uid', sort=True):
            y.append(int(rows.label.eq('malignant').any()))
            proposals = cache[uid]
            reference.append(max((p['malignancy_probability'] for p in proposals), default=0.))
            if not proposals:
                candidate.append(0.)
                continue
            fp = index[uid]
            payload = archive.read(f"raw/jpeg/{uid}/{fp['filename']}")
            if hashlib.sha256(payload).hexdigest() != fp['sha256']:
                raise ValueError('Development mammogram fingerprint changed')
            image = cv2.imdecode(np.frombuffer(payload, np.uint8), cv2.IMREAD_GRAYSCALE)
            if image is None or image.shape != (rows.H.iloc[0], rows.W.iloc[0]):
                raise ValueError('Development mammogram geometry changed')
            enhanced = apply_clahe(image)
            crops = [crop_tensor(enhanced, p['bbox_xyxy'], transform) for p in proposals]
            candidate.append(round(float(model(torch.stack(crops).to(device)).sigmoid().max().cpu()), 4))
    baseline = metrics(y, reference, .36)
    if abs(baseline['f1'] - .645933014354067) > 1e-12:
        raise ValueError('Frozen local pipeline did not reproduce')
    return {'baseline': baseline, 'candidate': metrics(y, candidate, .36)}


def run(args, root):
    seed_all(42)
    cv2.setNumThreads(1)
    device = torch.device('cuda:0')
    lineage = stage_crops(args.archive, root)
    train = ImageFolder(root / 'train', transform=train_transform())
    val = ImageFolder(root / 'val', transform=eval_transform())
    if train.classes != CLASS_NAMES or val.classes != CLASS_NAMES:
        raise ValueError('Crop class mapping changed')
    kinds = np.array([lineage[Path(path)]['abnormality_type'] for path, _ in val.samples])
    train_loader = DataLoader(train, batch_size=16, shuffle=True, num_workers=2, pin_memory=True)
    val_loader = DataLoader(val, batch_size=16, num_workers=2, pin_memory=True)
    model = load_b4(args.b4, device)
    objective = BinaryFocalLoss(alpha=train.targets.count(0) / len(train))
    baseline = evaluate_crops(model, val_loader, kinds, objective, device)
    if abs(baseline['overall']['f1'] - BASELINE_F1) > 1e-8:
        raise ValueError('Frozen B4 drift on the fixed 405-crop cohort')
    optimizer = torch.optim.AdamW([{'params': model.features.parameters(), 'lr': 2e-5},
                                  {'params': model.classifier.parameters(), 'lr': 1e-4}],
                                 weight_decay=1e-4)
    scaler = torch.amp.GradScaler('cuda')
    identity = {'code': sha256(Path(__file__)), 'archive': CROP_ARCHIVE_SHA,
                'b4': sha256(args.b4), 'torch': str(torch.__version__),
                'device': torch.cuda.get_device_name(device)}
    report = {'baseline': baseline, 'history': [], 'training_crops': len(train),
              'validation_crops': len(val), 'frozen_b4_sha256': identity['b4']}
    last_path = args.out / 'last.pt'
    if args.resume:
        state = torch.load(last_path, map_location='cpu', weights_only=True)
        if state['identity'] != identity or state['epoch'] != len(state['history']):
            raise ValueError('Staged B4 checkpoint identity or epoch history changed')
        model.load_state_dict(state['model'])
        optimizer.load_state_dict(state['optimizer'])
        scaler.load_state_dict(state['scaler'])
        report['history'] = state['history']
        best_epoch = state['best_epoch']
        completed = state['completed']
        if sha256(args.out / f'best-epoch-{best_epoch}.pt') != state['best_sha256']:
            raise ValueError('Staged B4 best checkpoint changed')
    else:
        best_epoch, completed = 0, False
    start = len(report['history']) + 1
    final_epoch = start - 1 if completed else 4
    for epoch in range(start, final_epoch + 1):
        # DataLoader workers and stochastic depth start from a reproducible epoch seed.
        seed_all(42 + epoch)
        first_trainable = 7 if epoch == 1 else 5
        set_stage(model, first_trainable)
        total = 0.
        for x, y in train_loader:
            optimizer.zero_grad(set_to_none=True)
            with torch.amp.autocast('cuda'):
                loss = objective(model(x.to(device, non_blocking=True)), y.to(device, non_blocking=True))
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
            total += loss.item() * len(y)
        validation = evaluate_crops(model, val_loader, kinds, objective, device)
        row = {'epoch': epoch, 'first_unfrozen_feature_block': first_trainable,
               'training_loss': total / len(train), 'validation': validation}
        report['history'].append(row)
        checkpoint = {'model': model.state_dict(), 'img_size': IMG_SIZE, 'threshold': THRESHOLD,
                      'class_names': CLASS_NAMES, 'epoch': epoch}
        if (not best_epoch or
                validation['overall']['f1'] > report['history'][best_epoch - 1]['validation']['overall']['f1']):
            best_epoch = epoch
            save_atomic(checkpoint, args.out / f'best-epoch-{best_epoch}.pt')
        best = report['history'][best_epoch - 1]['validation']
        completed = epoch == 4 or (epoch >= 3 and best['overall']['f1'] < BASELINE_F1 + .01)
        save_atomic({**checkpoint, 'optimizer': optimizer.state_dict(), 'scaler': scaler.state_dict(),
                     'identity': identity, 'history': report['history'], 'best_epoch': best_epoch,
                     'best_sha256': sha256(args.out / f'best-epoch-{best_epoch}.pt'),
                     'completed': completed},
                    last_path)
        (args.out / 'metrics.json').write_text(json.dumps(report, indent=2) + '\n')
        print('B4 stage', epoch, 'validation F1', validation['overall']['f1'], flush=True)
        if completed:
            break
    best = report['history'][best_epoch - 1]['validation']
    best_path = args.out / 'best.pt'
    temporary = args.out / 'best.partial'
    copyfile(args.out / f'best-epoch-{best_epoch}.pt', temporary)
    temporary.replace(best_path)
    report['best_epoch'] = best_epoch
    report['best_unfrozen'] = best
    report['passes_crop_gate'] = (best['overall']['f1'] > baseline['overall']['f1']
                                  and best['overall']['recall'] >= baseline['overall']['recall']
                                  and best['calc']['f1'] >= baseline['calc']['f1'])
    report['candidate_sha256'] = sha256(best_path)
    if report['passes_crop_gate']:
        model.load_state_dict(torch.load(best_path, map_location='cpu', weights_only=True)['model'])
        report['full_development_pipeline'] = score_pipeline(model, args, device)
    (args.out / 'metrics.json').write_text(json.dumps(report, indent=2) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('archive', 'b4', 'manifest', 'corrected', 'cache', 'native-dev-archive', 'out'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--resume', action='store_true', help='Resume from last.pt in the existing output directory')
    args = parser.parse_args()
    if not torch.cuda.is_available():
        raise RuntimeError('GPU required for backbone training')
    if sha256(args.b4) != CHECKPOINTS['classifier'][1]:
        raise ValueError('Frozen B4 checkpoint changed')
    if args.resume and not (args.out / 'last.pt').is_file():
        raise ValueError('Staged B4 resume requires an existing last.pt')
    args.out.mkdir(parents=True, exist_ok=args.resume)
    with TemporaryDirectory(prefix='ankh-b4-crops-') as root:
        run(args, Path(root))


if __name__ == '__main__':
    main()
