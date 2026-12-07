"""Replay fixed-.48 private paired probabilities; no training or threshold search."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, roc_auc_score


def score(y,p):
    pred=p>=.48
    return [f1_score(y,pred,zero_division=0),accuracy_score(y,pred),roc_auc_score(y,p) if len(set(y))==2 else np.nan,
            precision_score(y,pred,zero_division=0),recall_score(y,pred,zero_division=0)]


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('csv',type=Path);parser.add_argument('out',type=Path)
    args=parser.parse_args()
    rows=list(csv.DictReader(args.csv.open()))
    assert len(rows)==405 and len({r['patient_id'] for r in rows})==183
    y=np.array([int(r['truth']) for r in rows]);b=np.array([float(r['reference']) for r in rows]);c=np.array([float(r['candidate']) for r in rows])
    ids=np.array([r['patient_id'] for r in rows]);types=np.array([r['lesion_type'] for r in rows])
    patients=sorted(set(ids));clusters={p:np.where(ids==p)[0] for p in patients}
    rng=np.random.default_rng(42);samples={kind:[] for kind in ['all','mass','calc']}
    for _ in range(1000):
        selected=np.concatenate([clusters[p] for p in rng.choice(patients,len(patients),replace=True)])
        for kind in samples:
            index=selected if kind=='all' else selected[types[selected]==kind]
            bs,cs=np.array(score(y[index],b[index])),np.array(score(y[index],c[index]))
            samples[kind].append([bs,cs,cs-bs])
    report=dict(input_sha256=hashlib.sha256(args.csv.read_bytes()).hexdigest(),threshold=.48,patients=183,replicates=1000,seed=42,
                selection_bias_removed=False,scope='Post-training descriptive uncertainty; preregistered promotion gates unchanged',groups={})
    for kind,values in samples.items():
        ci=np.nanpercentile(values,[2.5,97.5],axis=0)
        report['groups'][kind]={name:{metric:ci[:,j,i].tolist() for i,metric in enumerate(['f1','accuracy','auc','precision','recall'])}
                               for j,name in enumerate(['reference','candidate','paired_delta'])}
    before=b>=.48;after=c>=.48
    report['paired_errors']=dict(reference_correct_candidate_wrong=int(((before==y)&(after!=y)).sum()),
         reference_wrong_candidate_correct=int(((before!=y)&(after==y)).sum()),
         both_wrong=int(((before!=y)&(after!=y)).sum()),both_correct=int(((before==y)&(after==y)).sum()),
         new_false_positives=int(((y==0)&~before&after).sum()),resolved_false_positives=int(((y==0)&before&~after).sum()),
         new_false_negatives=int(((y==1)&before&~after).sum()),recovered_true_positives=int(((y==1)&~before&after).sum()))
    args.out.write_text(json.dumps(report,indent=2,allow_nan=False))
    print(json.dumps(report['paired_errors']))


if __name__=='__main__':main()
