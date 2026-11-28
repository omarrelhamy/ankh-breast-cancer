"""Paired development detection and two-stage evaluation on native mammograms."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import torch
from ultralytics import YOLO

from .cls_utils import eval_transform
from .common import apply_clahe, load_gray
from .localized_b4 import assign, crop_tensor, embeddings, load_b4, metrics, predict_boxes
from .resume_detector import SOURCE_SHA, pilot_ids, sha


def average_precision(rows, total):
    """101-point interpolated AP, with detections ranked by confidence."""
    ordered = sorted(rows, key=lambda row: -row[0])
    if not ordered:
        return 0.
    tp = np.cumsum([row[1] for row in ordered])
    recall = tp / total
    precision = tp / np.arange(1,len(tp)+1)
    return float(np.mean([np.max(precision[recall>=r],initial=0.) for r in np.linspace(0,1,101)]))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('baseline','recovered','continued','classifier','manifest','raw','fingerprints','out'):
        parser.add_argument('--'+name,type=Path,required=True)
    a=parser.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    if sha(a.recovered)!=SOURCE_SHA:
        raise ValueError('Parent checkpoint hash mismatch')
    torch.set_num_threads(4)
    cv2.setNumThreads(1)
    dev=pd.read_csv(a.manifest)
    if len(dev)!=405 or set(dev.split)!={'val'}:
        raise ValueError('Expected development annotations only')
    selected=pilot_ids(dev)
    assert len(selected)==48
    baseline_cls=load_b4(a.classifier,'cpu')
    tf=eval_transform()
    hashes={r['uid']:r['sha256'] for r in json.loads(a.fingerprints.read_text())['images']}
    out={}
    labels=[.50+.05*i for i in range(10)]
    for arm,checkpoint in [('original',a.baseline),('recovered',a.recovered),('resumed',a.continued)]:
        detector=YOLO(str(checkpoint))
        ranks=[[] for _ in labels]
        subtype={kind:{'tp':0,'total':0} for kind in ['mass','calc']}
        tp=fp=total=0
        y=[];p=[]; feature_rows=[]; crop_truth=[]; crop_kind=[]
        for idx,uid in enumerate(selected):
            source=a.raw/(uid+'.jpg')
            if sha(source)!=hashes[uid]:
                raise ValueError('Original fingerprint mismatch')
            anns=dev[dev.image_uid.eq(uid)]
            gray=load_gray(source)
            if gray.shape!=(anns.H.iloc[0],anns.W.iloc[0]):
                raise ValueError('Original image geometry mismatch')
            enhanced=apply_clahe(gray)
            ground=anns[['x1','y1','x2','y2']].to_numpy()
            boxes=predict_boxes(detector,enhanced)
            for records,iou in zip(ranks,labels):
                matched=assign(boxes,ground,iou)
                records.extend((c,i in matched) for i,(_,c) in enumerate(boxes))
            kept=[b for b in boxes[:10] if round(b[1],4)>=.05]
            matched=assign(kept,ground,.50)
            for lesion_type,counts in subtype.items():
                counts['total']+=int(anns.abnormality_type.eq(lesion_type).sum())
                counts['tp']+=sum(anns.iloc[i].abnormality_type==lesion_type for i in matched.values())
            tp+=len(matched);fp+=len(kept)-len(matched);total+=len(anns)
            scores=[]
            feats=torch.empty((0,1792))
            if kept:
                feats=embeddings(baseline_cls,[crop_tensor(enhanced,b,tf) for b,_ in kept],'cpu')
                with torch.no_grad():
                    scores=baseline_cls.classifier(feats).flatten().sigmoid().numpy().round(4)
                if arm=='original':
                    for box_index,ann_index in matched.items():
                        lesion=anns.iloc[ann_index]
                        crop_truth.append(int(lesion.label=='malignant'))
                        crop_kind.append(lesion.abnormality_type)
                        feature_rows.append(feats[box_index].numpy())
            y.append(int(anns.label.eq('malignant').any()))
            p.append(float(max(scores,default=0.)))
            if idx in (0,12,24,36) and arm!='recovered':
                example=cv2.cvtColor(enhanced,cv2.COLOR_GRAY2BGR)
                for x1,y1,x2,y2 in ground.astype(int):
                    cv2.rectangle(example,(x1,y1),(x2,y2),(60,220,100),13)
                for (b,_),prob in zip(kept,scores):
                    x1,y1,x2,y2=b.astype(int)
                    cv2.rectangle(example,(x1,y1),(x2,y2),(70,150,250),12)
                    cv2.putText(example,f'{prob:.2f}',(x1,max(y1-15,0)),cv2.FONT_HERSHEY_SIMPLEX,3.,(70,150,250),9)
                scale=540/max(gray.shape)
                cv2.imwrite(str(a.out/f'case_{idx:02d}_{arm}.jpg'),cv2.resize(example,None,fx=scale,fy=scale))
            if arm=='original':
                np.save(a.out/f'private_original_case_features_{idx:02d}.npy',feats.numpy())
        ap=[average_precision(r,total) for r in ranks]
        out[arm]=dict(checkpoint_sha256=sha(checkpoint), detector=dict(tp=tp,fp=fp,fn=total-tp,
            precision=tp/max(1,tp+fp),recall=tp/total,f1=2*tp/(total+tp+fp), map50=ap[0],
            map50_95=float(np.mean(ap)), by_type=subtype), pipeline=metrics(y,p,.36))
        if arm=='original':
            np.savez_compressed(a.out/'private_matched_features.npz',features=np.stack(feature_rows),
                                truth=crop_truth,kind=crop_kind,image_truth=y)
        print('EVALUATED',arm,out[arm]['detector']['f1'],out[arm]['pipeline']['f1'],flush=True)
        del detector
    (a.out/'paired_metrics.json').write_text(json.dumps(dict(images=len(selected),confidence=.05,iou=.5,
        ap_confidence_floor=.001,ap_max_detections=100,match='confidence-ordered greedy, one-to-one',
        arms=out),indent=2))


if __name__=='__main__':
    main()
