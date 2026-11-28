"""Measure YOLO input geometry and replay fixed development errors without training."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import cv2
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont
from scipy.optimize import linear_sum_assignment
from ultralytics.data.augment import LetterBox

from .architecture_data import BOX_COLUMNS, incomplete_training_images, load_cohorts, local_cache
from .common import apply_clahe, load_gray, to_3ch
from .meeting_replay import match, metrics
from .tiling import iou

BOX_RESOLUTIONS = (1536, 1024, 640)


def add_geometry(rows):
    frame = rows.copy()
    coords = frame[BOX_COLUMNS].to_numpy()
    native = frame[['W', 'H']].to_numpy()
    if not (np.isfinite(coords).all() and (coords[:, :2] >= 0).all() and
            (coords[:, 2:] <= native).all() and (coords[:, 2:] > coords[:, :2]).all()):
        raise ValueError('Manifest contains a box outside the native image')
    frame['native_width'], frame['native_height'] = (coords[:, 2:] - coords[:, :2]).T
    frame['short_native'] = frame[['native_width', 'native_height']].min(axis=1)
    frame['area_native'] = frame.native_width * frame.native_height
    for size in BOX_RESOLUTIONS:
        ratio = size / frame[['H', 'W']].max(axis=1)
        frame[f'short_{size}'] = frame.short_native * ratio
        frame[f'width_{size}'] = frame.native_width * ratio
        frame[f'height_{size}'] = frame.native_height * ratio
        frame[f'area_{size}'] = frame.area_native * ratio**2
    return frame


def quantiles(values):
    return np.quantile(values, [.1, .5, .9]).round(2).tolist()


def sizes(frame):
    result = {'n': len(frame), 'native_width_p10_p50_p90': quantiles(frame.native_width),
              'native_height_p10_p50_p90': quantiles(frame.native_height),
              'native_short_p10_p50_p90': quantiles(frame.short_native),
              'native_area_p10_p50_p90': quantiles(frame.area_native)}
    for size in BOX_RESOLUTIONS:
        short = frame[f'short_{size}']
        result[str(size)] = {'width_p10_p50_p90': quantiles(frame[f'width_{size}']),
                             'height_p10_p50_p90': quantiles(frame[f'height_{size}']),
                             'short_p10_p50_p90': quantiles(short),
                             'area_p10_p50_p90': quantiles(frame[f'area_{size}']),
                             'short_below_16': int((short < 16).sum()),
                             'short_below_32': int((short < 32).sum())}
    return result


def audit_labels(train, original_dev, directory, raw):
    summary = {}
    for split, manifest in [('train', train), ('val', original_dev)]:
        sizes_checked, counts = 0, 0
        max_edge_error, max_fixed_shape_shift = 0., 0.
        raw_seen, exif_nonidentity, exact_prepared_pixels = 0, 0, 0
        images = sorted((directory / 'images' / split).glob('*.jpg'))
        if not images:
            raise ValueError(f'No available {split} detector JPEGs')
        for path in images:
            rows = manifest.loc[manifest.image_uid.eq(path.stem)]
            if rows.empty or rows[['W', 'H']].drop_duplicates().shape[0] != 1:
                raise ValueError('Prepared JPEG lacks unambiguous source dimensions')
            w, h = rows[['W', 'H']].iloc[0]
            ratio = min(1., 1536 / max(w, h))
            expected_w, expected_h = round(w * ratio), round(h * ratio)
            with Image.open(path) as prepared:
                if prepared.size != (expected_w, expected_h):
                    raise ValueError('Prepared JPEG does not match longest-side preparation')
                sizes_checked += 1
            data = np.loadtxt(directory / 'labels' / split / (path.stem + '.txt'), ndmin=2)
            expected = rows[BOX_COLUMNS].to_numpy(dtype=float)
            if data.shape != (len(expected), 5) or not np.all(data[:, 0] == 0):
                raise ValueError('Detector label completeness or class differs from manifest')
            centers, widths = data[:, 1:3], data[:, 3:5]
            native = np.column_stack([centers - widths / 2, centers + widths / 2]) * [w, h, w, h]
            differences = np.max(np.abs(native[:, None] - expected[None, :]), axis=2)
            source, target = linear_sum_assignment(differences)
            max_edge_error = max(max_edge_error, float(differences[source, target].max()))
            if max_edge_error > .011:
                raise ValueError('YOLO labels disagree with the native manifest')
            counts += len(data)
            src = raw / path.name
            if split == 'val' and src.is_file():
                raw_seen += 1
                with Image.open(src) as original:
                    exif_nonidentity += int(original.getexif().get(274, 1) != 1)
                gray = load_gray(src)
                if gray.shape != (h, w):
                    raise ValueError('Native decode and manifest are in different frames')
                enhanced = apply_clahe(gray)
                if ratio < 1:
                    enhanced = cv2.resize(enhanced, (expected_w, expected_h), interpolation=cv2.INTER_AREA)
                ok, encoded = cv2.imencode('.jpg', enhanced, [cv2.IMWRITE_JPEG_QUALITY, 95])
                if not ok:
                    raise RuntimeError('Prepared pixel audit encoding failed')
                exact_prepared_pixels += int(np.array_equal(load_gray(path), cv2.imdecode(encoded, cv2.IMREAD_GRAYSCALE)))
                # Both square and rectangular padding preserve the same scaled content.
                rect = LetterBox((1024, 1024), auto=True, stride=32)(image=to_3ch(gray))
                square = LetterBox((1024, 1024), auto=False, stride=32)(image=to_3ch(gray))
                y, x = (square.shape[0] - rect.shape[0]) // 2, (square.shape[1] - rect.shape[1]) // 2
                max_fixed_shape_shift = max(max_fixed_shape_shift, float(max(y, x)))
                if not np.array_equal(square[y:y+rect.shape[0], x:x+rect.shape[1]], rect):
                    raise ValueError('Ultralytics square/rect padding changes resized content')
        summary[split] = dict(prepared_dimensions_checked=sizes_checked, archived_labels_checked=counts,
                              max_native_label_edge_error_px=round(max_edge_error, 6),
                              native_orientation_checked=raw_seen, exif_nonidentity=exif_nonidentity,
                              exact_decoded_preparation_replays=exact_prepared_pixels,
                              largest_rect_vs_square_padding_displacement_px=max_fixed_shape_shift)
    return summary


def audit_cached_boxes(dev, cache):
    results, proposals, examples = [], 0, {}
    for uid, rows in dev.groupby('image_uid', sort=True):
        boxes = cache[uid]
        proposals += len(boxes)
        matched = match(boxes, rows)
        gt = rows[BOX_COLUMNS].to_numpy()
        for i, row in enumerate(rows.itertuples()):
            overlap = max((iou(np.asarray(p['bbox_xyxy']), gt[i:i+1])[0] for p in boxes), default=0.)
            results.append(dict(kind=row.abnormality_type, outcome='hit' if i in matched else
                                ('no proposal' if not boxes else 'IoU < .1' if overlap < .1 else
                                 'IoU .1 to < .5' if overlap < .5 else 'one-to-one conflict'),
                                model_short=row.short_1024))
        examples[uid] = (rows, boxes, matched)
    frame = pd.DataFrame(results)
    total, tp = len(frame), int(frame.outcome.eq('hit').sum())
    by_type = {}
    for kind, rows in frame.groupby('kind'):
        counts = rows.outcome.value_counts().to_dict()
        bins = {}
        for low, high in ((0, 16), (16, 32), (32, 64), (64, np.inf)):
            group = rows.loc[(rows.model_short >= low) & (rows.model_short < high)]
            bins[f'{low}–{high}'] = {'n': len(group), 'hits': int(group.outcome.eq('hit').sum())}
        by_type[kind] = {'n': len(rows), 'recall': counts.get('hit', 0) / len(rows),
                         'outcomes': counts, 'short_side_px_at_1024': bins}
    return dict(images=len(cache), tp=tp, fp=proposals-tp, fn=total-tp,
                f1=2*tp/(total+proposals), recall=tp/total,
                fp_per_image=(proposals-tp)/len(cache), by_type=by_type), examples


def review_archived_masks(dev_train, path):
    checked = pd.read_csv(path)
    checked = checked.loc[checked.split.isin(['train', 'val'])]
    hits, ratios = 0, []
    for row in checked.itertuples():
        if not isinstance(row.bbox, str):
            continue
        box = ast.literal_eval(row.bbox)
        rw, rh = map(int, row.source_size.split('x'))
        w, h = map(int, row.full_size.split('x'))
        ratios.append(abs((rw/rh)/(w/h)-1))
        same = dev_train.loc[dev_train.image_uid.eq(row.image_uid)]
        hits += int((same[BOX_COLUMNS].to_numpy() == box).all(axis=1).any())
    return dict(train_development_rows=len(checked), saved_box_matches=hits, rows_with_box=len(ratios),
                aspect_scale_difference_p10_p50_p90=quantiles(ratios),
                scope='Archived source mask measurements and reviewed native boxes')


def review_crops(archive_path, rows, crop_scores):
    expected = rows.groupby(['split', 'label', 'image_uid']).size()
    with ZipFile(archive_path) as archive:
        identity = json.loads(archive.read('identity.json'))['data']['crops']
        names = {}
        for split, lineage in identity.items():
            for item in lineage:
                path = 'prepared/classifier/' + item['path']
                names[path] = item['sha256']
        for path, digest in names.items():
            if hashlib.sha256(archive.read(path)).hexdigest() != digest:
                raise ValueError('Crop archive differs from known lineage')
    parts = [Path(p).parts for p in names]
    crops = pd.DataFrame([(p[2], p[3], Path(p[4]).stem.rsplit('_', 1)[0])
                          for p in parts], columns=['split', 'label', 'image_uid'])
    if not crops.groupby(['split', 'label', 'image_uid']).size().equals(expected):
        raise ValueError('Crop file membership differs from historical annotations')
    predictions = pd.read_csv(crop_scores)
    if len(predictions) != 405:
        raise ValueError('Expected frozen development crop score coverage')
    return {'verified_train_crops': int(crops.split.eq('train').sum()),
            'verified_development_crops': int(crops.split.eq('val').sum()),
            'fixed_thresholds': {'b4': .44, 'resnet': .48, 'equal_weight_ensemble': .48},
            'metrics': {kind: {name: metrics(group.truth, score, threshold)
                               for name, score, threshold in [('b4', group.b4, .44),
                                   ('resnet', group.reference, .48),
                                   ('equal_weight_ensemble', (group.b4 + group.reference) / 2, .48)]}
                        for kind, group in [('all', predictions), *list(predictions.groupby('lesion_type'))]}}


def color_boxes(canvas, boxes, color, transform, width):
    draw = ImageDraw.Draw(canvas)
    for x1, y1, x2, y2 in boxes:
        draw.rectangle([transform(x1, y1), transform(x2, y2)], outline=color, width=width)


def render_examples(examples, archive_path, destination):
    missed, unmatched = [], []
    for uid, (rows, boxes, matched) in examples.items():
        ground = rows[BOX_COLUMNS].to_numpy()
        for i, row in enumerate(rows.itertuples()):
            if row.abnormality_type == 'calc' and i not in matched and row.short_1024 < 32:
                missed.append((row.short_1024, uid, ground[i], f'Missed calcification  |  {row.short_1024:.1f} px at 1024'))
        for box in boxes:
            if max(iou(np.asarray(box['bbox_xyxy']), ground), default=0.) < .05:
                confidence = box['detection_confidence']
                unmatched.append((-confidence, uid, box['bbox_xyxy'], f'Unmatched proposal  |  confidence {confidence:.2f}'))
    chosen = []
    seen = set()
    for pool in (missed, unmatched):
        for _, uid, box, label in sorted(pool, key=lambda item: (item[0], item[1])):
            patient = examples[uid][0].patient_id.iloc[0]
            if patient in seen:
                continue
            seen.add(patient)
            chosen.append((uid, box, label))
            if len(chosen) in (2, 4):
                break
    panel, gap, header = 320, 18, 112
    image = Image.new('RGB', (3*panel+4*gap, header+len(chosen)*(panel+45)+gap), '#171a20')
    draw = ImageDraw.Draw(image)
    font = lambda size: ImageFont.truetype('DejaVuSans.ttf', size)
    draw.text((gap, 17), 'ANKH development mammograms', fill='white', font=font(27))
    draw.text((gap, 55), 'Green  Annotation     •     Orange  Retained YOLO proposal', fill='#e7eaf1', font=font(16))
    for c, title in enumerate(('Whole mammogram', 'Native crop', 'Same crop after YOLO resize')):
        draw.text((gap+c*(panel+gap), 87), title, fill='#e7eaf1', font=font(16))
    with ZipFile(archive_path) as archive:
        fingerprints = {p['uid']: p for p in json.loads(archive.read('fingerprints.json'))['images']}
        for index, (uid, target, label) in enumerate(chosen):
            rows, proposals, _ = examples[uid]
            source = archive.read(f"raw/jpeg/{uid}/{fingerprints[uid]['filename']}")
            gray = apply_clahe(cv2.imdecode(np.frombuffer(source, np.uint8), cv2.IMREAD_GRAYSCALE))
            h, w = gray.shape
            x1, y1, x2, y2 = target
            side = min(max(384, round(1.4*max(x2-x1, y2-y1))), w, h)
            left = max(0, min(w-side, round((x1+x2)/2-side/2)))
            top = max(0, min(h-side, round((y1+y2)/2-side/2)))
            yy = header+index*(panel+45)
            draw.text((gap, yy+4), label, font=font(17), fill='white')
            scale = panel/max(w, h)
            full = Image.fromarray(gray).resize((round(w*scale), round(h*scale))).convert('RGB')
            local = Image.fromarray(gray[top:top+side, left:left+side]).resize((panel,panel)).convert('RGB')
            r = 1024/max(w, h)
            resized = cv2.resize(gray, (round(w*r), round(h*r)), interpolation=cv2.INTER_LINEAR)
            rectangle = (round(left*r), round(top*r), round((left+side)*r), round((top+side)*r))
            small = Image.fromarray(resized).crop(rectangle).resize((panel,panel), Image.Resampling.NEAREST).convert('RGB')
            for c, sheet in enumerate((full, local, small)):
                tf = (lambda x, y: (x*scale, y*scale)) if c == 0 else (
                    lambda x, y: ((x-left)*panel/side, (y-top)*panel/side))
                color_boxes(sheet, rows[BOX_COLUMNS].to_numpy(), '#58eb9a', tf, 2)
                color_boxes(sheet, [p['bbox_xyxy'] for p in proposals], '#ffb56e', tf, 2)
                image.paste(sheet, (gap+c*(panel+gap)+(panel-sheet.width)//2, yy+33))
    image.save(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('manifest', 'corrected', 'cache', 'prepared-detector', 'native-sample', 'native-dev-archive',
                 'classifier-archive', 'crop-scores', 'mask-qa', 'excluded-source-rows',
                 'detector-history', 'out', 'figure'):
        parser.add_argument('--' + name, type=Path, required=True)
    a = parser.parse_args()
    train, original_dev, dev = load_cohorts(a.manifest, a.corrected)
    splits = {'train': add_geometry(train), 'development': add_geometry(dev)}
    cache = local_cache(a.cache, original_dev, dev)
    detector, examples = audit_cached_boxes(splits['development'], cache)
    history = pd.read_csv(a.detector_history)
    loss_keys = [k for k in history if k.endswith('_loss') or k in ['epoch', 'metrics/mAP50(B)', 'metrics/mAP50-95(B)']]
    history = history[loss_keys]
    losses = history.loc[history.epoch.isin([1, 10, 27, 36, 48, 50])].to_dict('records')
    mask_rows = pd.concat([train, original_dev], ignore_index=True)
    incomplete = incomplete_training_images(a.excluded_source_rows)
    retained = train.loc[train.image_uid.isin(incomplete)]
    result = dict(geometry={split: {kind: sizes(group) for kind, group in rows.groupby('abnormality_type')}
                            for split, rows in splits.items()},
                  native_to_1024_ratio_p10_p50_p90=quantiles(1024/dev[['W','H']].max(axis=1)),
                  annotation_counts={split: rows.groupby(['abnormality_type','label']).size()
                                     .unstack().to_dict(orient='index') for split, rows in splits.items()},
                  labels_and_orientation=audit_labels(train, original_dev, a.prepared_detector, a.native_sample),
                  detector=detector, original_detector_loss_history_rows=losses,
                  annotation_completeness={'known_incomplete_training_images': len(incomplete),
                                           'still_in_detector_training_manifest': retained.image_uid.nunique(),
                                           'other_annotations_on_those_images': len(retained),
                                           'original_development_images': original_dev.image_uid.nunique(),
                                           'unique_development_images': dev.image_uid.nunique()},
                  archived_resized_mask_review=review_archived_masks(mask_rows, a.mask_qa),
                  classifier=review_crops(a.classifier_archive, mask_rows, a.crop_scores))
    render_examples(examples, a.native_dev_archive, a.figure)
    a.out.write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    main()
