"""One P2 continuation with false-positive patches mined from verified training images."""
import argparse
import json
from pathlib import Path
import shutil
from zipfile import ZipFile

import cv2
import numpy as np
from ultralytics import YOLO
from ultralytics.utils import YAML

from .architecture_data import BOX_COLUMNS, load_cohorts
from .baseline import sha256
from .global_local import NATIVE_DEV_SHA
from .localized_b4 import load_b4
from .native_p2 import (NativeP2Trainer, SIZE, decode, evaluate, patch_digest, patch_labels,
                        predict_patches, qualifies, save_patch, window_at)
from .resume_detector import pilot_ids
from .tiling import iou


def mine(detector, verified, train, data, patches):
    sampled = {kind: 0 for kind in ('mass', 'calc')}
    groups = train.groupby('image_uid', sort=False)
    accepted = 0
    for index, record in enumerate(verified):
        kind = record['target_subtype']
        if sampled[kind] >= 32:
            continue
        sampled[kind] += 1
        rows = groups.get_group(record['uid'])
        source = data/'native-train'/record['uid']/record['filename']
        if sha256(source) != record['sha256']:
            raise ValueError('A verified training image changed')
        image = decode(cv2.imread(str(source), cv2.IMREAD_GRAYSCALE), rows)
        gt = rows[BOX_COLUMNS].to_numpy()
        margin = gt + [-64, -64, 64, 64]
        existing = patches/'images'/'train'/f'background_{index:03d}.png'
        background = cv2.imread(str(existing), cv2.IMREAD_GRAYSCALE) if existing.exists() else None
        for box, probability in predict_patches(detector, image):
            if probability < .05 or np.max(iou(box, gt)) >= .10:
                continue
            window = window_at(box, image.shape)
            labels = patch_labels(window, margin)
            x1, y1, x2, y2 = window
            if labels is None or len(labels) or np.array_equal(background, image[y1:y2, x1:x2]):
                continue
            save_patch(patches, 'train', f'p2_false_positive_{index:03d}', image, window, labels)
            accepted += 1
            break
    return sampled, accepted


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    args = parser.parse_args()
    data, runs = args.root/'inputs', args.root/'runs'
    first, out = runs/'p2', runs/'p2_corrective'
    checkpoint = first/'p2'/'weights'/'best.pt'
    previous = json.loads((first/'metrics.json').read_text())
    if sha256(checkpoint) != previous['candidate_sha256']:
        raise ValueError('The first P2 checkpoint changed')
    train, _, dev = load_cohorts(data/'manifest.csv', data/'validation_manifest_v2.csv')
    groups = dev.groupby('image_uid', sort=True)
    ids = pilot_ids(dev)
    archive_name = data/'detector-transfer.zip'
    if sha256(archive_name) != NATIVE_DEV_SHA:
        raise ValueError('The development archive changed')
    out.mkdir()
    patches = out/'native_patches'
    shutil.copytree(first/'native_patches', patches, ignore=shutil.ignore_patterns('*.cache'))
    layout = YAML.load(str(patches/'dataset.yaml'))
    layout['path'] = str(patches)
    YAML.save(patches/'dataset.yaml', layout)
    cv2.setNumThreads(1)
    verified = json.loads((data/'native-training-fingerprints.json').read_text())
    detector = YOLO(str(checkpoint))
    sample, negatives = mine(detector, verified, train, data, patches)
    del detector
    (out/'training_inputs.json').write_text(json.dumps({'training_patches': {
        'original': previous['training_patches'], 'extra_hard_negatives': negatives,
        'mining_source_images': sample}, 'patch_sha256': patch_digest(patches)})+'\n')
    if negatives < 20:
        raise RuntimeError(f'Only {negatives} verified hard negatives found, below minimum 20')
    overrides = dict(model=str(checkpoint), data=str(patches/'dataset.yaml'), device=0, imgsz=SIZE,
                     epochs=3, patience=2, batch=2, workers=2, seed=42, amp=True, optimizer='AdamW',
                     lr0=.0003, nbs=8, mosaic=0., fliplr=.5, scale=0., translate=0., hsv_h=0.,
                     hsv_s=0., hsv_v=0., val=True, plots=False, warmup_epochs=1.,
                     project=str(out), name='p2', exist_ok=True)
    trainer = NativeP2Trainer(overrides=overrides)
    trainer.train()
    weights = out/'p2'/'weights'/'best.pt'
    candidate = YOLO(str(weights))
    classifier = load_b4(data/'classifier_best.pt', 'cuda')
    with ZipFile(archive_name) as archive:
        fingerprints = {r['uid']: r for r in json.loads(archive.read('fingerprints.json'))['images']}
        result = evaluate(archive, fingerprints, groups, ids, lambda image: predict_patches(candidate, image),
                          classifier)
    baseline = previous['pilot']['baseline']
    report = {'candidate_sha256': sha256(weights), 'starting_p2_sha256': sha256(checkpoint),
              'new_hard_negative_patches': negatives, 'mining_source_images': sample,
              'pilot_images': len(ids), 'pilot': {'baseline': baseline, 'first_p2': previous['pilot']['p2'],
                                                'corrective': result},
              'passes_pilot_gate': qualifies(baseline, result)}
    (out/'metrics.json').write_text(json.dumps(report, indent=2)+'\n')
    print('CORRECTIVE METRICS',json.dumps(report),flush=True)


if __name__ == '__main__':
    main()
