"""Paired imaging ablations on the 348 corrected development mammograms."""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile

import cv2
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np
import torch
from ultralytics import YOLO

from .architecture_data import BOX_COLUMNS, load_cohorts, local_cache
from .baseline import CHECKPOINTS, sha256
from .cls_utils import build_model, eval_transform
from .common import apply_clahe, load_gray
from .global_local import NATIVE_DEV_SHA, compare, feature_vectors, native_dev_images
from .localized_b4 import assign, crop_tensor, load_b4
from .meeting_replay import metrics
from .native_p2 import predict_native, predict_patches, read_dev, SIZE, SIZE_BANDS
from .score_continuation import average_precision


@torch.inference_mode()
def scores(model, image, proposals, transform):
    if not proposals:
        return 0.
    crops = torch.stack([crop_tensor(image, box, transform) for box, _ in proposals]).cuda()
    return round(float(model(crops).sigmoid().max()), 4)


def global_train_image(path):
    enhanced = apply_clahe(load_gray(path))
    h, w = enhanced.shape
    scale = min(1., 1536 / max(h, w))
    if scale < 1.:
        enhanced = cv2.resize(enhanced, (round(w * scale), round(h * scale)), interpolation=cv2.INTER_AREA)
    ok, encoded = cv2.imencode('.jpg', enhanced, [cv2.IMWRITE_JPEG_QUALITY, 95])
    if not ok:
        raise RuntimeError('Training image re-encoding failed')
    return cv2.imdecode(encoded, cv2.IMREAD_GRAYSCALE)


def detection_summary(records):
    count = 0
    subtypes = {label: [[0, 0] for _ in SIZE_BANDS] for label in ('mass', 'calc')}
    ap_records = [[] for _ in range(10)]
    tp = fp = 0
    for annotations, ranked, chosen in records:
        ground = annotations[BOX_COLUMNS].to_numpy()
        count += len(ground)
        for step in range(10):
            matching = assign(ranked, ground, .50 + step * .05)
            ap_records[step].extend((score, i in matching) for i, (_, score) in enumerate(ranked))
        matches = set(assign(chosen, ground, .50).values())
        tp += len(matches)
        fp += len(chosen) - len(matches)
        longest_side = max(annotations.W.iloc[0], annotations.H.iloc[0])
        short = np.min(ground[:, 2:] - ground[:, :2], axis=1) * SIZE / longest_side
        for i, (kind, band) in enumerate(zip(annotations.abnormality_type, np.digitize(short, [16, 32, 64]))):
            row = subtypes[kind][band]
            row[0] += int(i in matches)
            row[1] += 1
    aps = [average_precision(rows, count) for rows in ap_records]
    return {'tp': tp, 'fp': fp, 'fn': count - tp, 'f1': 2*tp/(count + tp + fp),
            'precision': tp/max(1, tp + fp), 'recall': tp/count, 'fp_per_image': fp/len(records),
            'map50': aps[0], 'map50_95': float(np.mean(aps)),
            'subtypes': {kind: {'tp': sum(r[0] for r in rows), 'total': sum(r[1] for r in rows),
                                'size_bands': dict(zip(SIZE_BANDS, rows))}
                         for kind, rows in subtypes.items()}}


def draw_example(path, image, ground, before, after, labels):
    fig, axes = plt.subplots(1, 2, figsize=(8, 5), layout='constrained')
    for ax, proposals, name in zip(axes, (before, after), labels):
        ax.imshow(image, cmap='gray', vmin=0, vmax=255)
        for boxes, color, width in ((ground, '#ffd259', 1.25), ([p[0] for p in proposals], '#4fc8e8', .8)):
            for x1, y1, x2, y2 in boxes:
                ax.add_patch(Rectangle((x1, y1), x2-x1, y2-y1, fill=False, edgecolor=color, linewidth=width))
        ax.set_title(name)
        ax.axis('off')
    fig.suptitle('CBIS-DDSM development mammogram • yellow annotation • blue model prediction')
    fig.savefig(path, dpi=160)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True, help='Colab ANKH run directory')
    parser.add_argument('--detector-checkpoint', type=Path)
    args = parser.parse_args()
    data, runs = args.root/'inputs', args.root/'runs'
    out = runs/'paired'
    out.mkdir(exist_ok=True)
    train, original_dev, dev = load_cohorts(data/'manifest.csv', data/'validation_manifest_v2.csv')
    cache = local_cache(data/'pipeline_predictions.json', original_dev, dev)
    cv2.setNumThreads(1)
    torch.set_num_threads(3)
    archive_path = data/'detector-transfer.zip'
    if sha256(archive_path) != NATIVE_DEV_SHA or sha256(data/'detector_best.pt') != CHECKPOINTS['detector'][1]:
        raise ValueError('Verified development archive or frozen YOLO changed')
    old_classifier = load_b4(data/'classifier_best.pt', 'cuda')
    new_classifier = build_model(pretrained=False).eval().cuda()
    b4_path = runs/'b4'/'best.pt'
    new_classifier.load_state_dict(torch.load(b4_path, map_location='cpu', weights_only=True)['model'])
    p2_path = args.detector_checkpoint or runs/'p2'/'p2'/'weights'/'best.pt'
    fresh_detect = p2_path.exists()
    if fresh_detect:
        native, p2 = YOLO(str(data/'detector_best.pt')), YOLO(str(p2_path))
    transform = eval_transform()
    joined = []
    detector_records = {'frozen': [], 'p2': []}
    shown = set()
    groups = list(dev.groupby('image_uid', sort=True))
    with ZipFile(archive_path) as archive:
        fingerprints = {row['uid']: row for row in json.loads(archive.read('fingerprints.json'))['images']}
        for index, (uid, annotations) in enumerate(groups):
            image = read_dev(archive, fingerprints, uid, annotations)
            frozen = [(np.asarray(b['bbox_xyxy']), b['detection_confidence']) for b in cache[uid]]
            gold = annotations[BOX_COLUMNS].to_numpy()
            malignant = annotations.label.eq('malignant').to_numpy()
            baseline = max((p['malignancy_probability'] for p in cache[uid]), default=0.)
            row = dict(truth=int(malignant.any()), patient=annotations.patient_id.iloc[0],
                       frozen=baseline, b4_only=scores(new_classifier, image, frozen, transform),
                       frozen_count=len(frozen),
                       frozen_missing=not any(malignant[i] for i in assign(frozen, gold, .50).values()))
            if fresh_detect:
                for name, prediction in [('frozen', predict_native(native, image)), ('p2', predict_patches(p2, image))]:
                    proposals = [p for p in prediction[:10] if round(p[1], 4) >= .05]
                    detector_records[name].append((annotations, prediction, proposals))
                row.update(p2_only=scores(old_classifier, image, proposals, transform),
                           combined=scores(new_classifier, image, proposals, transform),
                           p2_count=len(proposals),
                           p2_missing=not any(malignant[i] for i in assign(proposals, gold, .50).values()))
            else:
                proposals = frozen
            after = row.get('combined', row['b4_only'])
            evidence = ((baseline < .36 <= after) and row['truth'], (after < .36 <= baseline) and row['truth'])
            selected = next((k for k, valid in zip(('malignant_recovered','malignant_lost'), evidence) if valid and k not in shown), None)
            if not shown and index == 347 and selected is None:
                selected = 'paired_development_example'
            if selected:
                draw_example(out/f'{selected}.png', image, gold, frozen, proposals,
                             ('Frozen pipeline', 'P2 + staged B4' if fresh_detect else 'Frozen YOLO + staged B4'))
                shown.add(selected)
            joined.append(row)
            if (index+1) % 25 == 0 or index+1 == len(groups):
                print('Paired development mammograms:', index+1, '/', len(groups), flush=True)
        y = np.asarray([r['truth'] for r in joined])
        patients = np.asarray([r['patient'] for r in joined])
        arrays = {key: np.asarray([r[key] for r in joined]) for key in
                  (('frozen', 'b4_only', 'p2_only', 'combined') if fresh_detect else ('frozen', 'b4_only'))}
        local = {key: metrics(y, s, .36) for key, s in arrays.items()}
        if abs(local['frozen']['f1'] - .645933014354067) > 1e-12:
            raise ValueError('Frozen pipeline F1 did not reproduce')
        detector = {key: detection_summary(rows) for key, rows in detector_records.items()} if fresh_detect else {}
        p2_improves = bool(detector and detector['p2']['f1'] > detector['frozen']['f1']
                           and all(detector['p2']['subtypes'][kind]['tp'] >= detector['frozen']['subtypes'][kind]['tp']
                                   for kind in ('calc', 'mass')))
        chosen_name = max((key for key, m in local.items() if m['tp'] >= local['frozen']['tp']
                           and (p2_improves or key in {'frozen', 'b4_only'})),
                          key=lambda key: (local[key]['f1'], local[key]['tp'], -local[key]['fp']))
        selected_prefix = 'p2' if chosen_name in {'p2_only', 'combined'} else 'frozen'
        report = {'development_mammograms': len(groups), 'pipeline_by_component': local,
                  'selection': chosen_name, 'b4_checkpoint_sha256': sha256(b4_path)}
        if fresh_detect:
            report['detector'] = detector
            report['p2_checkpoint_sha256'] = sha256(p2_path)
        result = out/'metrics.json'
        result.write_text(json.dumps(report, indent=2)+'\n')
        print('PAIRED METRICS', json.dumps(report), flush=True)
        selected = new_classifier if chosen_name in {'combined', 'b4_only'} else old_classifier
        verified = json.loads((data/'native-training-fingerprints.json').read_text())
        owners = train.groupby('image_uid')
        labels = np.asarray([int(owners.get_group(r['uid']).label.eq('malignant').any()) for r in verified])
        train_images = (global_train_image(data/'native-train'/r['uid']/r['filename']) for r in verified)
        train_features = feature_vectors(selected, train_images, 'cuda')
        dev_features = feature_vectors(selected, native_dev_images(archive, groups), 'cuda')
        report['patient_grouped_fusion'] = compare(train_features, labels, dev_features, y, patients,
                arrays[chosen_name], np.asarray([r[selected_prefix+'_count'] for r in joined]),
                np.asarray([r[selected_prefix+'_missing'] for r in joined]))
        print('FUSION METRICS', json.dumps(report['patient_grouped_fusion']), flush=True)
        result.write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    main()
