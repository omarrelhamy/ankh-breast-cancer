"""Existing Ankh baseline: validation only; no training or holdout image access."""


# Historical evaluator: retained for provenance, not the supported CLI.
def main():
    from pathlib import Path
    import json, sys, zipfile, hashlib, datetime, importlib.util, subprocess

    ROOT = Path('/content/drive/MyDrive/Ankh_Grad_Project')
    OUT = (
        ROOT
        / 'evaluation'
        / ('m3_validation_' + datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    )
    OUT.mkdir(parents=True, exist_ok=False)
    CODE = Path('/content/ankh_m3_code')
    CODE.mkdir(exist_ok=True)
    with zipfile.ZipFile(ROOT / 'vision_pipeline_restart.zip') as z:
        for n in z.namelist():
            p = Path(n)
            if p.suffix == '.py' and len(p.parts) == 2:
                (CODE / p.name).write_bytes(z.read(n))
    sys.path.insert(0, str(CODE))
    if importlib.util.find_spec('ultralytics') is None:
        subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'ultralytics==8.4.203'], check=True)
    import torch, numpy as np, pandas as pd, cv2
    from sklearn.metrics import (
        f1_score,
        precision_score,
        recall_score,
        roc_auc_score,
        confusion_matrix,
        roc_curve,
        precision_recall_curve,
    )
    from torchvision.datasets import ImageFolder
    from torch.utils.data import DataLoader
    import matplotlib.pyplot as plt
    from ultralytics import YOLO
    from cls_utils import build_model, eval_transform
    from common import load_gray, apply_clahe

    def save(name, obj):
        (OUT / name).write_text(json.dumps(obj, indent=2))

    def measure(y, p, t):
        y = np.asarray(y)
        p = np.asarray(p)
        pred = p >= t
        return dict(
            n=len(y),
            threshold=float(t),
            f1=float(f1_score(y, pred, zero_division=0)),
            precision=float(precision_score(y, pred, zero_division=0)),
            recall=float(recall_score(y, pred, zero_division=0)),
            auc=float(roc_auc_score(y, p)),
            confusion_TN_FP_FN_TP=confusion_matrix(y, pred, labels=[0, 1]).ravel().tolist(),
        )

    def charts(y, p, t, prefix):
        fig, axs = plt.subplots(1, 3, figsize=(13, 3.5))
        cm = confusion_matrix(y, np.asarray(p) >= t, labels=[0, 1])
        axs[0].imshow(cm, cmap='Blues')
        for (i, j), v in np.ndenumerate(cm):
            axs[0].text(j, i, str(v), ha='center')
        axs[0].set(title='Confusion matrix', xlabel='Predicted', ylabel='Actual', xticks=[0, 1], yticks=[0, 1])
        fpr, tpr, _ = roc_curve(y, p)
        axs[1].plot(fpr, tpr)
        axs[1].set(title='ROC', xlabel='FPR', ylabel='TPR')
        pr, re, _ = precision_recall_curve(y, p)
        axs[2].plot(re, pr)
        axs[2].set(title='Precision / recall', xlabel='Recall', ylabel='Precision')
        fig.tight_layout()
        fig.savefig(OUT / (prefix + '_plots.png'), dpi=150)
        plt.close(fig)

    expected = {
        'detector': (
            'detector/yolov8s_baseline_v1/weights/best.pt',
            '108b5c818b4d211739309ed3ad386861dabe419cf1eb3216e8ae2b8cbb9e7ec5',
        ),
        'classifier': (
            'classifier/efficientnet_b4_baseline_v1/best.pt',
            '7290e789d78455aece6928ce381e06ac5f2ee21551ca6158c6a7cb659f1859fa',
        ),
    }
    for relative, digest in expected.values():
        assert hashlib.sha256((ROOT / relative).read_bytes()).hexdigest() == digest
    DATA = Path('/content/ankh_m3_validation_data')
    DATA.mkdir(exist_ok=True)
    with zipfile.ZipFile(ROOT / 'prepared_data_clean_v1.zip') as z:
        for n in z.namelist():
            if n == 'manifest.csv' or n.startswith(('detector/images/val/', 'detector/labels/val/', 'classifier/val/')):
                p = (DATA / n).resolve()
                assert p.is_relative_to(DATA)
                if not n.endswith('/') and not p.exists():
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_bytes(z.read(n))
    manifest = pd.read_csv(DATA / 'manifest.csv')
    manifest = manifest[manifest.split.eq('val')].copy()
    assert len(manifest) == 405 and manifest.image_uid.nunique() == 355
    config = DATA / 'validation.yaml'
    config.write_text(f'path: {DATA}/detector\ntrain: images/val\nval: images/val\nnames:\n  0: lesion\n')
    device = '0' if torch.cuda.is_available() else 'cpu'
    print('VALIDATION_READY', len(manifest), manifest.image_uid.nunique(), 'device', device, flush=True)
    det = YOLO(str(ROOT / expected['detector'][0]))
    detmetrics = det.val(
        data=str(config),
        split='val',
        imgsz=1024,
        batch=8,
        device=device,
        conf=0.001,
        plots=True,
        project=str(OUT),
        name='detector',
        verbose=False,
        workers=0,
    )
    dm = {k: float(v) for k, v in detmetrics.results_dict.items()}
    save('detector_metrics.json', dm)
    print('DETECTOR_METRICS', json.dumps(dm), flush=True)
    ckpt = torch.load(ROOT / expected['classifier'][0], map_location='cpu', weights_only=True)
    assert ckpt['class_names'] == ['benign', 'malignant']
    model = build_model(pretrained=False)
    model.load_state_dict(ckpt['model'])
    model.to('cuda' if device == '0' else 'cpu')
    model.eval()
    tf = eval_transform()
    thr = float(ckpt['threshold'])
    ds = ImageFolder(DATA / 'classifier/val', transform=tf)
    ys = []
    ps = []
    with torch.inference_mode():
        for x, y in DataLoader(ds, batch_size=16, num_workers=0):
            ps.extend(torch.sigmoid(model(x.to(next(model.parameters()).device))).view(-1).cpu().tolist())
            ys.extend(y.tolist())
    cm = measure(ys, ps, thr)
    save('classifier_metrics.json', cm)
    pd.DataFrame({'crop': [Path(p).name for p, _ in ds.samples], 'truth': ys, 'probability': ps}).to_csv(
        OUT / 'classifier_predictions.csv', index=False
    )
    charts(ys, ps, thr, 'classifier')
    print('CLASSIFIER_METRICS', json.dumps(cm), flush=True)
    # Use archived pipeline unchanged apart from explicit trusted checkpoint deserialization compatibility.
    p = CODE / 'pipeline.py'
    source = p.read_text()
    source = source.replace(
        'torch.load(classifier_ckpt, map_location=self.device)',
        'torch.load(classifier_ckpt, map_location=self.device, weights_only=True)',
    )
    p.write_text(source)
    from pipeline import MammogramPipeline, annotate

    pipe = MammogramPipeline(
        ROOT / expected['detector'][0],
        ROOT / expected['classifier'][0],
        device='cuda' if device == '0' else 'cpu',
        det_conf=0.01,
    )
    import kagglehub

    RAW = Path(kagglehub.dataset_download('awsaf49/cbis-ddsm-breast-cancer-image-dataset'))
    (OUT / 'predictions').mkdir()
    (OUT / 'examples').mkdir()
    rows = []
    for i, (uid, g) in enumerate(manifest.groupby('image_uid', sort=True)):
        paths = sorted((RAW / 'jpeg' / uid).glob('*.jpg'))
        assert paths, uid
        result, enh = pipe.predict(paths[0])
        save('predictions/' + uid + '.json', result)
        rows.append(
            dict(
                image_uid=uid,
                truth=int(g.label.eq('malignant').any()),
                lesions=result['lesions'],
                original=str(paths[0]),
            )
        )
        if i < 8:
            assert cv2.imwrite(str(OUT / 'examples' / f'example_{i + 1:02d}.jpg'), annotate(enh, result))
        if (i + 1) % 25 == 0:
            print('PIPELINE_PROGRESS', i + 1, '/355', flush=True)
    save('pipeline_predictions.json', rows)
    comparison = []
    for confidence in [0.01, 0.05, 0.10, 0.20]:
        probs = [
            max(
                [l['malignancy_probability'] for l in r['lesions'] if l['detection_confidence'] >= confidence],
                default=0,
            )
            for r in rows
        ]
        met = measure([r['truth'] for r in rows], probs, thr)
        met['det_conf'] = confidence
        met['no_detection_images'] = sum(
            not any(l['detection_confidence'] >= confidence for l in r['lesions']) for r in rows
        )
        comparison.append(met)
    best = max(comparison, key=lambda v: (v['f1'], v['recall'], -v['det_conf']))
    save('pipeline_validation_comparison.json', comparison)
    probs = [
        max(
            [l['malignancy_probability'] for l in r['lesions'] if l['detection_confidence'] >= best['det_conf']],
            default=0,
        )
        for r in rows
    ]
    charts([r['truth'] for r in rows], probs, thr, 'pipeline')
    errors = []
    for r, p in zip(rows, probs):
        if int(p >= thr) != r['truth']:
            errors.append(
                dict(
                    image_uid=r['image_uid'],
                    truth=r['truth'],
                    probability=p,
                    error='FN' if r['truth'] else 'FP',
                    no_detection=p == 0,
                )
            )
    save('pipeline_errors.json', errors)
    for j, e in enumerate(sorted(errors, key=lambda e: -abs(e['truth'] - e['probability']))[:8]):
        r = next(r for r in rows if r['image_uid'] == e['image_uid'])
        res = json.loads((OUT / 'predictions' / (r['image_uid'] + '.json')).read_text())
        assert cv2.imwrite(
            str(OUT / 'examples' / f'error_{j + 1:02d}_{e["error"]}.jpg'),
            annotate(apply_clahe(load_gray(r['original'])), res),
        )
    summary = dict(
        status='VALIDATION_COMPLETE',
        split='val',
        detector=dm,
        classifier=cm,
        pipeline=best,
        all_operating_points=comparison,
        classifier_F1_target=0.85,
        classifier_target_gap=0.85 - cm['f1'],
        historical_classifier_f1=0.7267904509,
        historical_classifier_auc=0.8350187735,
        historical_detector_epoch50_map50=0.30094,
        training=False,
        final_test_access=False,
        checkpoint_hashes={k: v[1] for k, v in expected.items()},
        limitations=[
            'Validation is used for selection; not unbiased holdout performance',
            'Detector miss and binary-classifier errors compound in pipeline',
            'No detection is not absence of cancer',
            'Image-level outcomes are correlated within patient',
            'QA screen is not clinical annotation approval',
        ],
    )
    save('validation_summary.json', summary)
    analysis = f'# M3 validation-only baseline\n\n{json.dumps(summary, indent=2)}\n\nPipeline errors: {len(errors)}; no-detection false negatives: {sum(e["error"] == "FN" and e["no_detection"] for e in errors)}.\n\nNext experiment proposal (not run): prioritize the worse verified component. If classifier F1 remains below .85, compare one fresh low-learning-rate fine-tuning experiment, preserving the existing backbone/data/splits and threshold-selection protocol; request GPU training approval first. Detector-only improvement takes priority if misses dominate pipeline false negatives. Freeze all selection before requesting holdout approval.\n'
    (OUT / 'ERROR_ANALYSIS.md').write_text(analysis)
    (OUT / 'EXECUTION_STATE.md').write_text(analysis)
    subprocess.run([sys.executable, '-m', 'pip', 'freeze'], stdout=(OUT / 'environment.txt').open('w'), check=True)
    print('VALIDATION_COMPLETE', str(OUT), json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
