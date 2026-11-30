"""Train and evaluate one native-patch P2 detector experiment on a Colab GPU."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import cv2
import numpy as np
import torch
from torchvision.ops import nms
import ultralytics
from ultralytics import YOLO
from ultralytics.models.yolo.detect import DetectionTrainer
from ultralytics.nn.tasks import DetectionModel
from ultralytics.utils import YAML

from .architecture_data import BOX_COLUMNS, incomplete_training_images, load_cohorts
from .baseline import CHECKPOINTS, sha256
from .cls_utils import eval_transform
from .common import apply_clahe, load_gray, to_3ch
from .global_local import NATIVE_DEV_SHA
from .localized_b4 import assign, crop_tensor, load_b4
from .meeting_replay import metrics
from .prepare_data import list_images
from .resume_detector import pilot_ids
from .score_continuation import average_precision
from .tiling import iou

SIZE = 1024
STEP = 768
STRIDES = (4, 8, 16, 32)
PATCH_COUNT_PER_KIND = 96
SIZE_BANDS = ('under_16', '16_to_31', '32_to_63', 'at_least_64')


class NativeP2Trainer(DetectionTrainer):
    def final_eval(self):
        # The paired native-image evaluator runs separately and needs resumable weights.
        return None


def seed_p2(original):
    """Keep the complete original P3–P5 network and append one stride-4 branch."""
    cfg = deepcopy(original.yaml)
    previous = cfg['head'][-1]
    if original.model[-1].nc != 1 or tuple(original.stride.tolist()) != STRIDES[1:] or previous[0] != [15, 18, 21]:
        raise ValueError('Unexpected YOLOv8s source architecture')
    cfg['head'][-1:] = [
        [15, 1, 'nn.Upsample', [None, 2, 'nearest']],
        [[-1, 2], 1, 'Concat', [1]],
        [-1, 3, 'C2f', [256]],
        [[24, *previous[0]], *previous[1:]],
    ]
    candidate = DetectionModel(cfg, nc=1, verbose=False)
    if tuple(candidate.stride.tolist()) != STRIDES:
        raise ValueError('P2 architecture has unexpected output strides')
    for source, target in zip(original.model[:-1], candidate.model[:22], strict=True):
        target.load_state_dict(source.state_dict(), strict=True)
    source_head, target_head = original.model[-1], candidate.model[-1]
    for branch_name in ('cv2', 'cv3'):
        source_branches = getattr(source_head, branch_name)
        target_branches = getattr(target_head, branch_name)
        for source, target in zip(source_branches, target_branches[1:], strict=True):
            target.load_state_dict(source.state_dict(), strict=True)
    target_head.dfl.load_state_dict(source_head.dfl.state_dict(), strict=True)
    candidate.names = {0: 'lesion'}
    return candidate


def window_at(box, shape, jitter=(0, 0)):
    h, w = shape
    if min(h, w) < SIZE:
        raise ValueError('Source image smaller than the native patch window')
    x, y = np.rint((box[:2] + box[2:])/2 + jitter - SIZE/2).astype(int)
    x, y = int(np.clip(x, 0, w-SIZE)), int(np.clip(y, 0, h-SIZE))
    return np.array([x, y, x + SIZE, y + SIZE])


def patch_labels(window, boxes):
    intersects = np.all(np.minimum(window[2:], boxes[:, 2:]) > np.maximum(window[:2], boxes[:, :2]), axis=1)
    complete = np.all(boxes[:, :2] >= window[:2], axis=1) & np.all(boxes[:, 2:] <= window[2:], axis=1)
    if np.any(intersects & ~complete):
        return None
    inside = boxes[complete] - np.tile(window[:2], 2)
    centers = (inside[:, :2] + inside[:, 2:]) / (2 * SIZE)
    dimensions = (inside[:, 2:] - inside[:, :2]) / SIZE
    return np.column_stack([centers, dimensions])


def save_patch(root, split, name, image, window, labels):
    x1, y1, x2, y2 = window
    if not cv2.imwrite(str(root / 'images' / split / f'{name}.png'), image[y1:y2, x1:x2]):
        raise RuntimeError('Could not save native-resolution patch')
    with (root / 'labels' / split / f'{name}.txt').open('x') as stream:
        for row in labels:
            stream.write('0 ' + ' '.join(f'{x:.8f}' for x in row) + '\n')


def predict_native(detector, image):
    boxes = detector.predict(to_3ch(image), imgsz=SIZE, conf=.001, max_det=100,
                             device=0, verbose=False)[0].boxes
    return [(np.asarray(box), float(score)) for box, score in
            zip(boxes.xyxy.cpu().numpy(), boxes.conf.cpu().numpy())]


def windows(shape):
    h, w = shape
    xs = list(range(0, w-SIZE, STEP)) + [w-SIZE]
    ys = list(range(0, h-SIZE, STEP)) + [h-SIZE]
    return [(x, y) for y in ys for x in xs]


def predict_patches(detector, image):
    candidates = []
    locations = windows(image.shape)
    for offset in range(0, len(locations), 4):
        batch = locations[offset:offset+4]
        patches = [to_3ch(image[y:y+SIZE, x:x+SIZE]) for x, y in batch]
        predictions = detector.predict(patches, imgsz=SIZE, device=0, conf=.001, max_det=100, verbose=False)
        for (x, y), result in zip(batch, predictions, strict=True):
            candidates.extend((box + [x, y, x, y], float(score)) for box, score in
                              zip(result.boxes.xyxy.cpu().numpy(), result.boxes.conf.cpu().numpy()))
    if not candidates:
        return []
    coordinates = torch.tensor(np.stack([box for box, _ in candidates]), dtype=torch.float32)
    scores = torch.tensor([score for _, score in candidates])
    kept = nms(coordinates, scores, .50)[:100].tolist()
    return [candidates[index] for index in kept]


def sample_training(train):
    boxes = train[BOX_COLUMNS].to_numpy()
    dims = boxes[:, 2:] - boxes[:, :2]
    usable = train.loc[np.max(dims, axis=1) < SIZE - 128].copy()
    usable['short'] = np.min(dims[np.max(dims, axis=1) < SIZE - 128], axis=1)
    calc = usable.loc[usable.abnormality_type.eq('calc')].sort_values('short').drop_duplicates('patient_id')
    calc = calc.head(len(calc)//2).sample(n=PATCH_COUNT_PER_KIND, random_state=42)
    mass = usable.loc[usable.abnormality_type.eq('mass') & ~usable.patient_id.isin(calc.patient_id)]
    mass = mass.drop_duplicates('patient_id').sample(n=PATCH_COUNT_PER_KIND, random_state=42)
    return list(calc.itertuples(index=False)) + list(mass.itertuples(index=False))


def decode(image, rows):
    if image is None or image.shape != (rows.H.iloc[0], rows.W.iloc[0]):
        raise ValueError('Native JPEG has unexpected dimensions')
    return apply_clahe(image)


def read_dev(archive, fingerprints, uid, rows):
    fingerprint = fingerprints[uid]
    data = archive.read(f"raw/jpeg/{uid}/{fingerprint['filename']}")
    if hashlib.sha256(data).hexdigest() != fingerprint['sha256']:
        raise ValueError('Development JPEG bytes changed')
    return decode(cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_GRAYSCALE), rows)


def stage_dataset(root, train, dev, raw_train, native_train, archive, fingerprints, pilot, baseline, exclude_uids):
    counts = {'calc': 0, 'mass': 0, 'hard_negative': 0, 'validation': 0}
    for split in ('train', 'val'):
        for folder in ('images', 'labels'):
            (root / folder / split).mkdir(parents=True)
    sources = train.groupby('image_uid', sort=False)
    archived_dev_hashes = {row['sha256'] for row in fingerprints.values()}
    train_hashes = set()
    rng = np.random.default_rng(42)
    selected = sample_training(train.loc[~train.image_uid.isin(exclude_uids)])
    if set(native_train) != {row.image_uid for row in selected}:
        raise ValueError('Native fingerprint set differs from the frozen training selection')
    for index, row in enumerate(selected):
        source = list_images(raw_train / row.image_uid)
        if len(source) != 1:
            raise ValueError('Expected one native training JPEG for the selected train-only UID')
        digest = sha256(source[0])
        if (digest != native_train[row.image_uid]['sha256']
                or source[0].name != native_train[row.image_uid]['filename']):
            raise ValueError('Selected native training JPEG changed')
        if digest in archived_dev_hashes or digest in train_hashes:
            raise ValueError('Duplicate native pixels suspected from identical JPEG bytes')
        train_hashes.add(digest)
        annotations = sources.get_group(row.image_uid)
        image = decode(load_gray(source[0]), annotations)
        gt = annotations[BOX_COLUMNS].to_numpy()
        target = np.asarray([getattr(row, k) for k in BOX_COLUMNS])
        for j, shift in enumerate([(0, 0), rng.integers(-96, 97, size=2)]):
            window = window_at(target, image.shape, shift)
            labels = patch_labels(window, gt)
            if labels is not None and len(labels):
                save_patch(root, 'train', f'lesion_{index:03d}_{j}', image, window, labels)
                counts[row.abnormality_type] += 1
        # Find a baseline proposal centered on tissue well outside every annotated lesion.
        for box, probability in predict_native(baseline, image)[:10]:
            if probability < .05 or np.max(iou(box, gt)) >= .10:
                continue
            window = window_at(box, image.shape)
            margin = gt + [-64, -64, 64, 64]
            labels = patch_labels(window, margin)
            if labels is not None and len(labels) == 0:
                save_patch(root, 'train', f'background_{index:03d}', image, window, labels)
                counts['hard_negative'] += 1
                break
    groups = dev.groupby('image_uid', sort=False)
    for index, uid in enumerate(pilot):
        rows = groups.get_group(uid)
        image = read_dev(archive, fingerprints, uid, rows)
        gt = rows[BOX_COLUMNS].to_numpy()
        for j, box in enumerate(gt):
            if np.max(box[2:] - box[:2]) >= SIZE - 128:
                continue
            window = window_at(box, image.shape)
            labels = patch_labels(window, gt)
            if labels is not None and len(labels):
                save_patch(root, 'val', f'lesion_{index:03d}_{j}', image, window, labels)
                counts['validation'] += 1
    if min(counts['calc'], counts['mass']) < PATCH_COUNT_PER_KIND or counts['hard_negative'] < 20 or not counts['validation']:
        raise ValueError(f'Insufficient verified detector patch coverage: {counts}')
    YAML.save(root / 'dataset.yaml', {'path': str(root), 'train': 'images/train', 'val': 'images/val',
                                     'names': {0: 'lesion'}})
    return counts


def patch_digest(root):
    digest = hashlib.sha256()
    files = [root / 'dataset.yaml', *root.glob('images/*/*.png'), *root.glob('labels/*/*.txt')]
    for path in sorted(files):
        digest.update(f'{path.relative_to(root).as_posix()} {sha256(path)}\n'.encode())
    return digest.hexdigest()


@torch.inference_mode()
def evaluate(archive, fingerprints, groups, ids, predictor, classifier):
    truth, probability, ap_rows = [], [], [[] for _ in range(10)]
    counts = {kind: {'tp': 0, 'total': 0} for kind in ('calc', 'mass')}
    size_counts = {kind: {band: {'tp': 0, 'total': 0} for band in SIZE_BANDS} for kind in counts}
    tp, fp, total = 0, 0, 0
    transform = eval_transform()
    for uid in ids:
        rows = groups.get_group(uid)
        image = read_dev(archive, fingerprints, uid, rows)
        ground = rows[BOX_COLUMNS].to_numpy()
        ranked = predictor(image)
        for k in range(10):
            matched = assign(ranked, ground, .50 + k*.05)
            ap_rows[k].extend((score, i in matched) for i, (_, score) in enumerate(ranked))
        kept = [p for p in ranked[:10] if round(p[1], 4) >= .05]
        matched = assign(kept, ground, .50)
        matched_indices = set(matched.values())
        short_sides = np.min(ground[:, 2:] - ground[:, :2], axis=1) * SIZE / max(image.shape)
        bands = np.digitize(short_sides, [16, 32, 64])
        for index, (kind, band) in enumerate(zip(rows.abnormality_type, bands, strict=True)):
            for summary in (counts[kind], size_counts[kind][SIZE_BANDS[band]]):
                summary['total'] += 1
                summary['tp'] += int(index in matched_indices)
        tp += len(matched)
        fp += len(kept) - len(matched)
        total += len(rows)
        truth.append(int(rows.label.eq('malignant').any()))
        crops = [crop_tensor(image, box, transform) for box, _ in kept]
        probability.append(round(float(classifier(torch.stack(crops).cuda()).sigmoid().max()), 4) if crops else 0.)
    ap = [average_precision(rows, total) for rows in ap_rows]
    return {'detector': {'tp': tp, 'fp': fp, 'fn': total - tp, 'f1': 2*tp/(total+tp+fp),
                         'precision': tp/max(1, tp+fp), 'recall': tp/total, 'fp_per_image': fp/len(ids),
                         'subtypes': counts, 'subtypes_by_1024_short_side': size_counts,
                         'map50': ap[0], 'map50_95': float(np.mean(ap))},
            'pipeline': metrics(truth, probability, .36)}


def qualifies(baseline, candidate):
    b, c = baseline['detector'], candidate['detector']
    calc = c['subtypes']['calc']
    return (calc['tp'] >= b['subtypes']['calc']['tp'] + max(2, int(np.ceil(.05*calc['total'])))
            and c['f1'] > b['f1'] and c['map50'] > b['map50']
            and c['fp_per_image'] <= 1.10 * b['fp_per_image'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('yolo', 'b4', 'manifest', 'corrected', 'native-dev-archive', 'raw-train',
                 'native-train-fingerprints', 'excluded-source-rows', 'out'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--resume', action='store_true', help='Resume the last saved training epoch or rerun evaluation')
    args = parser.parse_args()
    if not torch.cuda.is_available():
        raise RuntimeError('Colab GPU required for the P2 experiment')
    args.out = args.out.resolve()
    if (sha256(args.yolo) != CHECKPOINTS['detector'][1] or sha256(args.b4) != CHECKPOINTS['classifier'][1]
            or sha256(args.native_dev_archive) != NATIVE_DEV_SHA):
        raise ValueError('Frozen model checkpoint or development archive changed')
    train, _, dev = load_cohorts(args.manifest, args.corrected)
    cv2.setNumThreads(1)
    baseline = YOLO(str(args.yolo))
    classifier = load_b4(args.b4, 'cuda')
    pilot = pilot_ids(dev)
    groups = dev.groupby('image_uid', sort=True)
    excluded = incomplete_training_images(args.excluded_source_rows)
    native_train = {r['uid']: r for r in json.loads(args.native_train_fingerprints.read_text())}
    args.out.mkdir(parents=True, exist_ok=args.resume)
    identity = {'code': sha256(Path(__file__)), 'native_train': sha256(args.native_train_fingerprints),
                'torch': str(torch.__version__), 'ultralytics': ultralytics.__version__}
    run_path = args.out / 'training_inputs.json'
    trained_path = args.out / 'training_complete.json'
    weights = args.out / 'p2' / 'weights'
    with ZipFile(args.native_dev_archive) as archive:
        fingerprints = {row['uid']: row for row in json.loads(archive.read('fingerprints.json'))['images']}
        patches = args.out / 'native_patches'
        if args.resume:
            staged = json.loads(run_path.read_text())
            if (staged['identity'] != identity or not (weights / 'last.pt').is_file()
                    or patch_digest(patches) != staged['patch_sha256']):
                raise ValueError('P2 resume requires the original verified inputs and a saved epoch')
            counts = staged['training_patches']
        else:
            counts = stage_dataset(patches, train, dev, args.raw_train, native_train, archive,
                                   fingerprints, pilot, baseline, excluded)
            staged = {'identity': identity, 'training_patches': counts, 'patch_sha256': patch_digest(patches)}
            run_path.write_text(json.dumps(staged, indent=2) + '\n')
        overrides = dict(model=str(args.yolo), data=str(patches/'dataset.yaml'), device=0, imgsz=SIZE,
                         epochs=6, patience=2, batch=2, workers=2, seed=42, amp=True,
                         optimizer='AdamW', lr0=.0003, nbs=8, mosaic=0., fliplr=.5, scale=0.,
                         translate=0., hsv_h=0., hsv_s=0., hsv_v=0., val=True, plots=False,
                         project=str(args.out), name='p2', exist_ok=True)
        if not trained_path.exists():
            if args.resume:
                trainer = NativeP2Trainer(overrides=dict(model=str(weights / 'last.pt'),
                                                          resume=str(weights / 'last.pt'), device=0))
            else:
                trainer = NativeP2Trainer(overrides=overrides)
                trainer.model = seed_p2(baseline.model)
            trainer.train()
            trained_path.write_text(json.dumps({'best_sha256': sha256(weights / 'best.pt')}) + '\n')
        best = weights / 'best.pt'
        if sha256(best) != json.loads(trained_path.read_text())['best_sha256']:
            raise ValueError('Best P2 checkpoint changed between training and evaluation')
        candidate = YOLO(str(best))
        report = {'training_patches': counts, 'candidate_sha256': sha256(best),
                  'excluded_incomplete_training_images': len(excluded),
                  'strides': list(STRIDES), 'pilot_images': len(pilot)}
        predictors = {'baseline': lambda im: predict_native(baseline, im),
                      'p2': lambda im: predict_patches(candidate, im)}
        report['pilot'] = {name: evaluate(archive, fingerprints, groups, pilot, predict, classifier)
                           for name, predict in predictors.items()}
        report['passes_pilot_gate'] = qualifies(report['pilot']['baseline'], report['pilot']['p2'])
        target = args.out / 'metrics.json'
        target.write_text(json.dumps(report, indent=2) + '\n')
        if report['passes_pilot_gate']:
            report['full_development'] = {name: evaluate(archive, fingerprints, groups, list(groups.groups),
                                                        predict, classifier) for name, predict in predictors.items()}
            target.write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
