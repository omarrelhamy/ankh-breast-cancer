"""Read-only M2 annotation QA; run in mounted Colab, no models or training."""

import argparse
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw

if __package__:
    from .baseline import MANIFEST_SHA256, restore_prepared, sha256
else:
    from baseline import MANIFEST_SHA256, restore_prepared, sha256
if __package__:
    from .common import load_gray, mask_to_bbox
else:
    from common import load_gray, mask_to_bbox
if __package__:
    from .prepare_data import CASE_FILES, assign_splits, find_mask, list_images, load_cases, series_uid
else:
    from prepare_data import CASE_FILES, assign_splits, find_mask, list_images, load_cases, series_uid


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--drive', type=Path, default=Path('/content/drive/MyDrive/Ankh_Grad_Project'))
    ap.add_argument('--prepared', type=Path, default=Path('/content/data_clean_v1'))
    ap.add_argument('--raw', type=Path, required=True)
    a = ap.parse_args()
    out = a.drive / 'reports' / ('imaging_qa_' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ'))
    out.mkdir(parents=True, exist_ok=False)
    report = {
        'status': 'RUNNING',
        'training': False,
        'model_evaluation': False,
        'output': str(out),
        'raw': str(a.raw),
        'checks': {},
        'automatic_flags_are_not_confirmed_defects': True,
    }
    rows, tiles = [], []
    try:
        archive = a.drive / 'prepared_data_clean_v1.zip'
        with zipfile.ZipFile(archive) as z:
            bad = z.testzip()
            if bad is not None:
                raise ValueError('Prepared ZIP CRC failed: ' + bad)
        report['checks']['zip_crc'] = 'PASS'
        m = restore_prepared(archive, a.prepared)
        digest = sha256(a.prepared / 'manifest.csv')
        assert digest == MANIFEST_SHA256, 'Historical manifest hash mismatch'
        counts = m.groupby(['split', 'label']).size().to_dict()
        expected = {
            ('train', 'benign'): 1400,
            ('train', 'malignant'): 975,
            ('val', 'benign'): 235,
            ('val', 'malignant'): 170,
            ('test', 'benign'): 475,
            ('test', 'malignant'): 312,
        }
        assert counts == expected, f'Unexpected counts: {counts}'
        assert len(m) == 3567 and m.image_uid.nunique() == 3103
        assert m.groupby('patient_id').split.nunique().max() == 1
        report['checks'].update(
            manifest_sha256=digest,
            patient_isolation='PASS',
            manifest_and_file_membership='PASS',
            images=3103,
            lesions=3567,
            split_counts={f'{s}/{label}': int(n) for (s, label), n in counts.items()},
        )
        assert all((a.raw / 'csv' / f).is_file() for f in CASE_FILES), 'Original CSVs missing'
        assert (a.raw / 'jpeg').is_dir(), 'Original JPEG directory missing'
        cases = load_cases(a.raw / 'csv')
        cases['full_uid'] = cases.image_file_path.map(series_uid)
        cases, policy = assign_splits(cases, overlap_policy='test-priority')
        missing = []
        excluded = []
        for uid, group in cases.groupby('full_uid'):
            fulls = list_images(a.raw / 'jpeg' / uid)
            if not fulls:
                raise FileNotFoundError('Original mammogram missing: ' + uid)
            with Image.open(fulls[0]) as im:
                W, H = im.size
            for ordinal, (idx, r) in enumerate(group.iterrows()):
                label = 'malignant' if int(r.label) else 'benign'
                crop = a.prepared / 'classifier' / r.split / label / f'{uid}_{ordinal}.jpg'
                if not crop.is_file():
                    excluded.append({'source_row': int(idx), 'image_uid': uid, 'split': r.split})
                # Mirror find_mask selection without decoding thousands of full masks.
                candidates = []
                for col in ['roi_mask_file_path', 'cropped_image_file_path']:
                    for f in list_images(a.raw / 'jpeg' / series_uid(r[col])):
                        with Image.open(f) as im:
                            candidates.append((f, im.size, col))
                if any(size == (W, H) for _, size, _ in candidates):
                    continue
                options = [(f, size) for f, size, col in candidates if col == 'roi_mask_file_path']
                chosen = max(options, key=lambda x: x[1][0] * x[1][1]) if options else None
                if chosen is None or chosen[1][0] * chosen[1][1] < 0.5 * W * H:
                    missing.append({'source_row': int(idx), 'image_uid': uid, 'reason': 'no_usable_mask'})
                    continue
                f, (mw, mh) = chosen
                stats = {'mask_resized': 0}
                mask = find_mask(r, a.raw / 'jpeg', (H, W), stats)
                assert stats['mask_resized'] == 1
                box = mask_to_bbox(mask)
                flags = []
                if box is None:
                    flags.append('empty_mask')
                else:
                    x1, y1, x2, y2 = box
                    if (x2 - x1) * (y2 - y1) / (W * H) > 0.5:
                        flags.append('bbox_over_half_image')
                    if min(x2 - x1, y2 - y1) < 3:
                        flags.append('tiny_bbox')
                    if x1 == 0 or y1 == 0 or x2 == W or y2 == H:
                        flags.append('touches_image_edge')
                if abs((mw / mh) / (W / H) - 1) > 0.05:
                    flags.append('aspect_ratio_change_over_5pct')
                values = np.unique(mask)
                if len(values) > 16:
                    flags.append('many_gray_levels_possible_nonmask')
                foreground = float((mask > 127).mean())
                if foreground > 0.5:
                    flags.append('foreground_over_half_image')
                actual = m[m.image_uid.eq(uid)]
                label = 'malignant' if int(r.label) else 'benign'
                matched = actual[actual.label.eq(label)]
                if box is not None:
                    matched = matched[(matched[['x1', 'y1', 'x2', 'y2']].to_numpy() == np.array(box)).all(axis=1)]
                if box is not None and matched.empty:
                    flags.append('bbox_or_label_absent_from_manifest')
                rec = {
                    'case_id': len(rows) + 1,
                    'source_row': int(idx),
                    'image_uid': uid,
                    'split': r.split,
                    'source_mask': str(f),
                    'source_size': f'{mw}x{mh}',
                    'full_size': f'{W}x{H}',
                    'bbox': str(box),
                    'foreground_fraction': foreground,
                    'flags': ';'.join(flags),
                    'review_status': 'PENDING',
                    'review_note': '',
                }
                rows.append(rec)
                gray = load_gray(fulls[0])
                scale = min(250 / W, 330 / H)
                size = (max(1, round(W * scale)), max(1, round(H * scale)))
                preview = cv2.cvtColor(cv2.resize(gray, size), cv2.COLOR_GRAY2RGB)
                smallmask = cv2.resize(mask, size, interpolation=cv2.INTER_NEAREST) > 127
                preview[smallmask] = (0.6 * preview[smallmask] + 0.4 * np.array([255, 40, 40])).astype('uint8')
                if box:
                    cv2.rectangle(
                        preview,
                        (round(box[0] * scale), round(box[1] * scale)),
                        (round(box[2] * scale), round(box[3] * scale)),
                        (255, 230, 0),
                        1,
                    )
                tile = Image.new('RGB', (520, 395), '#161616')
                tile.paste(Image.fromarray(preview), (0, 35))
                maskview = cv2.resize(mask, size, interpolation=cv2.INTER_NEAREST)
                tile.paste(Image.fromarray(maskview).convert('RGB'), (260, 35))
                d = ImageDraw.Draw(tile)
                d.text((6, 6), f"Case {rec['case_id']:02d} | {r.split} | row {idx}", fill='white')
                d.text(
                    (6, 370),
                    ('FLAG: ' + ','.join(flags))[:76] if flags else 'No heuristic flag; visual review required',
                    fill='orange',
                )
                tiles.append(tile)
                print(f'Resized case {len(rows)}', flush=True)
        report['checks']['resized_cases_found'] = len(rows)
        report['checks']['no_usable_mask_candidates'] = len(missing)
        report['checks']['source_rows_without_saved_crop'] = len(excluded)
        (out / 'excluded_source_rows.json').write_text(json.dumps(excluded, indent=2))
        (out / 'missing_masks.json').write_text(json.dumps(missing, indent=2))
        pd.DataFrame(rows).to_csv(out / 'resized_mask_review.csv', index=False)
        for start in range(0, len(tiles), 20):
            subset = tiles[start : start + 20]
            sheet = Image.new('RGB', (520 * 4, 395 * ((len(subset) + 3) // 4)), '#161616')
            for i, tile in enumerate(subset):
                sheet.paste(tile, ((i % 4) * 520, (i // 4) * 395))
            sheet.save(out / f'contact_sheet_{start // 20 + 1:02d}.jpg', quality=92)
        assert len(rows) == 80, f'Expected 80 resized masks, found {len(rows)}; investigate provenance, do not rebuild'
        assert len(excluded) == 1, f'Expected one excluded source row, found {len(excluded)}'
        report['excluded_mask_cause'] = 'Requires visual/source confirmation; absence alone does not establish cause'
        report['flagged_cases'] = sum(bool(r['flags']) for r in rows)
        report['status'] = 'AUTOMATED_CHECKS_PASS_VISUAL_REVIEW_PENDING'
    except Exception as e:
        report['status'] = 'BLOCKED'
        report['error'] = f'{type(e).__name__}: {e}'
        raise
    finally:
        report['finished_utc'] = datetime.now(timezone.utc).isoformat()
        (out / 'qa_report.json').write_text(json.dumps(report, indent=2))
        summary = (
            '# M2 imaging QA\n\n'
            + json.dumps(report, indent=2)
            + '\n\nNext: review every contact-sheet case and fill review_status/review_note in resized_mask_review.csv. Heuristic flags are screening prompts, not proven corruption. Do not mark M2 complete before review. No rebuilding, training or model/test evaluation performed.\n'
        )
        (out / 'QA_REPORT.md').write_text(summary)
        (out / 'EXECUTION_STATE.md').write_text('# Colab QA execution state\n\n' + summary)
        print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
