"""Frozen B4 embeddings; training-only grouped KNN selection, one dev evaluation.

CV is conditional on a supervised encoder already fitted on all training patients;
it is NOT an unbiased evaluation of the complete representation-learning pipeline.
"""

from __future__ import annotations
import hashlib
import itertools
import json
from pathlib import Path

import numpy as np
from sklearn.decomposition import PCA
from sklearn.metrics import f1_score, roc_auc_score, precision_score, recall_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.neighbors import NearestNeighbors, KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

B4_SHA = '7290e789d78455aece6928ce381e06ac5f2ee21551ca6158c6a7cb659f1859fa'
KS = (3, 5, 7, 11, 15)


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def metrics(y, p):
    return dict(
        n=len(y),
        f1=float(f1_score(y, p >= 0.5, zero_division=0)),
        precision=float(precision_score(y, p >= 0.5, zero_division=0)),
        recall=float(recall_score(y, p >= 0.5, zero_division=0)),
        auc=float(roc_auc_score(y, p)) if len(set(y)) == 2 else None,
        threshold=0.5,
    )


def validate_rows(rows):
    if set(rows) != {'train', 'val'}:
        raise ValueError('Only train and val rows are allowed')
    owners = {}
    patients = {}
    for split, records in rows.items():
        for row in records:
            if row['label'] not in {'benign', 'malignant'} or not row['patient_id']:
                raise ValueError('Invalid label or patient')
            rel = Path(row['path'])
            if rel.is_absolute() or '..' in rel.parts or rel.parts[0] != split:
                raise ValueError('Crop path escapes allowed split')
            owner = (split, row['patient_id'], row['label'])
            if row['sha256'] in owners and owners[row['sha256']] != owner:
                raise ValueError('Duplicate bytes across patient, split or label')
            owners[row['sha256']] = owner
            if row['patient_id'] in patients and patients[row['patient_id']] != split:
                raise ValueError('Patient leakage')
            patients[row['patient_id']] = split


def cache_embeddings(checkpoint, root, rows, output, device='cuda', batch=16):
    import torch
    from PIL import Image
    from .cls_utils import build_model, eval_transform

    validate_rows(rows)
    if digest(checkpoint) != B4_SHA:
        raise ValueError('Original B4 hash mismatch')
    contract = dict(
        checkpoint_sha256=B4_SHA,
        rows=rows,
        image_size=380,
        extraction='eval/features/avgpool/flatten; float32; original CLAHE JPEG',
        source_sha256=digest(__file__),
    )
    identity = hashlib.sha256(json.dumps(contract, sort_keys=True).encode()).hexdigest()
    output = Path(output)
    if output.exists():
        cached = np.load(output, allow_pickle=False)
        if str(cached['identity']) != identity:
            raise ValueError('Embedding cache identity mismatch')
        return {split: cached[split] for split in rows}
    model = build_model(pretrained=False)
    checkpoint_data = torch.load(checkpoint, map_location='cpu', weights_only=True)
    model.load_state_dict(checkpoint_data['model'])
    model.requires_grad_(False).to(device).eval()
    transform = eval_transform(380)
    result = {}
    for split, records in rows.items():
        features = []
        for start in range(0, len(records), batch):
            tensors = []
            for row in records[start : start + batch]:
                path = (Path(root) / row['path']).resolve()
                if not path.is_relative_to(Path(root).resolve()) or digest(path) != row['sha256']:
                    raise ValueError('Crop identity mismatch')
                with Image.open(path) as image:
                    tensors.append(transform(image.convert('RGB')))
            with torch.inference_mode():
                x = torch.stack(tensors).to(device)
                embedding = model.avgpool(model.features(x)).flatten(1)
                features.append(embedding.cpu().numpy())
            if start % 320 == 0:
                print('EMBEDDINGS', split, start, len(records), flush=True)
        result[split] = np.concatenate(features)
    temporary = output.with_suffix('.tmp.npz')
    np.savez_compressed(temporary, identity=identity, **result)
    temporary.replace(output)
    output.with_suffix('.json').write_text(json.dumps(contract, indent=2))
    return result


def grouped_search(x, y, patients, pca_dimensions=(None, 64, 128)):
    """Fit scalers/PCA on each fitting fold only; reuse neighbor distances."""
    x, y, patients = np.asarray(x), np.asarray(y), np.asarray(patients)
    if len(x) != len(y) or len(y) != len(patients) or not np.isfinite(x).all():
        raise ValueError('Invalid embedding arrays')
    folds = list(StratifiedGroupKFold(5, shuffle=True, random_state=42).split(x, y, patients))
    configs = list(itertools.product(pca_dimensions, ('euclidean', 'cosine'), KS, ('uniform', 'distance')))
    probs = {config: np.zeros(len(y)) for config in configs}
    fold_record = []
    with threadpool_limits(limits=2):
        for fold, (fit, score) in enumerate(folds):
            if set(patients[fit]) & set(patients[score]):
                raise ValueError('Grouped fold leakage')
            scaler = StandardScaler().fit(x[fit])
            a, b = scaler.transform(x[fit]), scaler.transform(x[score])
            fold_record.append(dict(fold=fold, fit_n=len(fit), score_n=len(score), patient_overlap=0))
            for dims in pca_dimensions:
                aa, bb = a, b
                if dims is not None:
                    pca = PCA(n_components=dims, svd_solver='randomized', random_state=42).fit(a)
                    aa, bb = pca.transform(a), pca.transform(b)
                for metric in ('euclidean', 'cosine'):
                    nn = NearestNeighbors(n_neighbors=15, metric=metric, algorithm='brute').fit(aa)
                    distance, index = nn.kneighbors(bb)
                    labels = y[fit][index]
                    for k in KS:
                        for weighting in ('uniform', 'distance'):
                            weights = np.ones_like(distance[:, :k])
                            if weighting == 'distance':
                                zeros = distance[:, :k] == 0
                                weights = 1 / np.maximum(distance[:, :k], np.finfo(float).tiny)
                                has_zero = zeros.any(axis=1)
                                weights[has_zero] = zeros[has_zero]
                            p = (weights * labels[:, :k]).sum(1) / weights.sum(1)
                            probs[(dims, metric, k, weighting)][score] = p
            print('GROUPED_FOLD_COMPLETE', fold, flush=True)
    results = [dict(pca=d, metric=m, k=k, weights=w, **metrics(y, probs[(d, m, k, w)])) for d, m, k, w in configs]
    # Fixed tie rule: F1, recall, AUC, then original grid order.
    best = max(results, key=lambda r: (r['f1'], r['recall'], r['auc']))
    return best, results, fold_record


def fit_selected(x, y, config):
    steps = [('scaler', StandardScaler())]
    if config['pca'] is not None:
        steps.append(('pca', PCA(config['pca'], svd_solver='randomized', random_state=42)))
    steps.append(
        (
            'knn',
            KNeighborsClassifier(
                n_neighbors=config['k'], weights=config['weights'], metric=config['metric'], algorithm='brute'
            ),
        )
    )
    return Pipeline(steps).fit(x, y)


def predict_embeddings(estimator, embeddings):
    return estimator.predict_proba(embeddings)[:, list(estimator.classes_).index(1)]


def run(checkpoint, root, identity_path, out, device='cuda'):
    import joblib

    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    if (out / 'development_metrics.json').exists():
        raise ValueError('Development already evaluated: read saved result')
    rows = json.loads(Path(identity_path).read_text())['data']['crops']
    validate_rows(rows)
    embeddings = cache_embeddings(checkpoint, root, rows, out / 'b4_embeddings.npz', device)
    y = {s: np.array([r['label'] == 'malignant' for r in records], dtype=int) for s, records in rows.items()}
    groups = np.array([r['patient_id'] for r in rows['train']])
    best, grid, folds = grouped_search(embeddings['train'], y['train'], groups)
    selection = dict(
        selected=best,
        grid=grid,
        folds=folds,
        selection_split='train',
        encoder_cv_limitation=__doc__,
        holdout_access=False,
    )
    # Persist selection BEFORE accessing development labels for scoring.
    (out / 'training_selection.json').write_text(json.dumps(selection, indent=2))
    model = fit_selected(embeddings['train'], y['train'], best)
    joblib.dump(model, out / 'b4_knn.joblib')
    p = predict_embeddings(model, embeddings['val'])
    report = dict(
        all=metrics(y['val'], p),
        target_f1_089=metrics(y['val'], p)['f1'] >= 0.89,
        selected=best,
        holdout_access=False,
        patient_overlap=0,
    )
    for kind in ('mass', 'calc'):
        mask = np.array([r['abnormality_type'] == kind for r in rows['val']])
        report[kind] = metrics(y['val'][mask], p[mask])
    (out / 'development_metrics.json').write_text(json.dumps(report, indent=2))
    np.savez_compressed(out / 'development_predictions.npz', probability=p, truth=y['val'])
    print('KNN_DEVELOPMENT_RESULT', json.dumps(report), flush=True)


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser()
    for name in ('checkpoint', 'root', 'identity', 'out'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--device', default='cuda')
    a = parser.parse_args()
    run(a.checkpoint, a.root, a.identity, a.out, a.device)
