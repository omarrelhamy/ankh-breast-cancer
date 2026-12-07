"""Replay B4's linear head from cached embeddings; compare KNN by patient."""
import argparse
import json
from pathlib import Path
import numpy as np
import torch
import joblib
from sklearn.metrics import f1_score,recall_score,precision_score,roc_auc_score
from vision.feature_knn import digest,predict_embeddings


def main():
    p=argparse.ArgumentParser()
    for name in ['results','identity','baseline','checkpoint','out']:
        p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args()
    rows=json.loads(a.identity.read_text())['data']['crops']['val']
    baseline=json.loads(a.baseline.read_text())
    original={r['path']:(int(y),float(q)) for r,y,q in
              zip(baseline['rows'],baseline['truth'],baseline['probability'])}
    y=np.array([int(r['label']=='malignant') for r in rows])
    ref=np.array([original[r['path']][1] for r in rows])
    assert all(original[r['path']][0]==v for r,v in zip(rows,y))
    features=np.load(a.results/'b4_embeddings.npz')['val']
    state=torch.load(a.checkpoint,map_location='cpu',weights_only=True)['model']
    with torch.inference_mode():
        replay=torch.sigmoid(torch.nn.functional.linear(torch.from_numpy(features),
            state['classifier.1.weight'],state['classifier.1.bias'])).flatten().numpy()
    error=float(np.max(np.abs(replay-ref)))
    assert error<=1e-4,('Frozen head replay failed',error)
    candidate=np.load(a.results/'development_predictions.npz')['probability']
    restored=joblib.load(a.results/'b4_knn.joblib')
    restored_probability=predict_embeddings(restored,features)
    artifact_error=float(np.max(np.abs(restored_probability-candidate)))
    assert artifact_error<1e-12
    def measure(prob,threshold):
        return dict(f1=float(f1_score(y,prob>=threshold)),
                    precision=float(precision_score(y,prob>=threshold)),
                    recall=float(recall_score(y,prob>=threshold)),
                    auc=float(roc_auc_score(y,prob)))
    groups=np.array([r['patient_id'] for r in rows]); patients=sorted(set(groups))
    clusters=[np.flatnonzero(groups==patient) for patient in patients]
    rng=np.random.default_rng(42); differences=[]
    for _ in range(1000):
        indices=np.concatenate([clusters[i] for i in rng.integers(len(patients),size=len(patients))])
        differences.append(f1_score(y[indices],candidate[indices]>=.5)-f1_score(y[indices],ref[indices]>=.44))
    low,high=np.percentile(differences,[2.5,97.5]).tolist()
    b,c=measure(ref,.44),measure(candidate,.5)
    report=dict(baseline_b4=b,knn=c,paired_patient_f1_delta_95=[low,high],
                patient_bootstrap_replicates=1000,patient_bootstrap_seed=42,
                baseline_head_replay_max_probability_error=error,
                knn_serialization_replay_max_probability_error=artifact_error,
                encoder_frozen=True,cnn_retraining=False,holdout_evaluation=False,
                checkpoint_sha256=digest(a.checkpoint),embeddings_sha256=digest(a.results/'b4_embeddings.npz'),
                selection_sha256=digest(a.results/'training_selection.json'),
                artifact_sha256=digest(a.results/'b4_knn.joblib'),
                target_089_met=c['f1']>=.89,
                candidate_improvement_established=low>0,
                full_pipeline_selection='retain_original_YOLO1024_B4; KNN predicted-crop pipeline unmeasured')
    a.out.write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
