"""Bounded YOLOv8s fine-tuning on a small-lesion-enriched training sample."""
import argparse
import hashlib
import json
import shutil
import zipfile
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import torch
import yaml
from ultralytics import YOLO
from ultralytics.models.yolo.detect import DetectionTrainer


class ExternalEvaluationTrainer(DetectionTrainer):
    """Save the single trained checkpoint before running the paired raw-image evaluation."""
    def validate(self):
        return {}, None

    def final_eval(self):
        # Independent before/after comparison is performed after training below.
        return None

from .common import apply_clahe, load_gray, to_3ch
from .meeting_replay import match

ARCHIVE_SHA='d31a66f8bb5b52cd3c2025093d409c062fdd2f1abb54006737db8d17f3b2edb6'
YOLO_SHA='108b5c818b4d211739309ed3ad386861dabe419cf1eb3216e8ae2b8cbb9e7ec5'


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def main():
    p=argparse.ArgumentParser()
    for name in ['archive','checkpoint','manifest','fingerprints','raw','out']:
        p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args()
    a.out=a.out.resolve()
    a.out.mkdir(parents=True,exist_ok=False)
    if sha(a.archive)!=ARCHIVE_SHA or sha(a.checkpoint)!=YOLO_SHA:
        raise ValueError('Frozen source hash mismatch')
    torch.set_num_threads(4)
    cv2.setNumThreads(1)
    dev=pd.read_csv(a.manifest)
    if len(dev)!=405 or set(dev.split)!={'val'} or dev.image_uid.nunique()!=348:
        raise ValueError('Incorrect development manifest')
    patient_cases=dev.groupby('image_uid').agg(
        kind=('abnormality_type',lambda s:'+'.join(sorted(set(s)))),
        truth=('label',lambda s:int('malignant' in set(s))),patient=('patient_id','first')).reset_index()
    patient_cases=patient_cases.sample(frac=1,random_state=2911).drop_duplicates('patient')
    sampled=patient_cases[patient_cases.kind.isin(['mass','calc'])].groupby(['kind','truth']).head(12)
    if len(sampled)!=48:
        raise ValueError('Expected 48 patient-disjoint development pilot cases')
    raw_hashes={r['uid']:r['sha256'] for r in json.loads(a.fingerprints.read_text())['images']}
    with zipfile.ZipFile(a.archive) as z:
        manifest=pd.read_csv(z.open('manifest.csv'))
        train=manifest[manifest.split.eq('train')].copy()
        if set(train.patient_id)&set(dev.patient_id):
            raise ValueError('Patient leakage')
        train['area']=(train.x2-train.x1)*(train.y2-train.y1)/(train.W*train.H)
        calc=train[train.abnormality_type.eq('calc')].sort_values('area').drop_duplicates('patient_id')
        # Sample from the smallest half rather than overfitting a few extreme boxes.
        calc=calc.head(len(calc)//2).sample(n=24,random_state=42)
        mass=train[train.abnormality_type.eq('mass') & ~train.patient_id.isin(calc.patient_id)]
        mass=mass.drop_duplicates('patient_id').sample(n=16,random_state=42)
        for split,uids in [('train',list(calc.image_uid)+list(mass.image_uid)),('val',list(sampled.image_uid))]:
            for uid in uids:
                for folder,ext in [('images','jpg'),('labels','txt')]:
                    entry=f'detector/{folder}/{split}/{uid}.{ext}'
                    out=a.out/entry
                    out.parent.mkdir(parents=True,exist_ok=True)
                    with z.open(entry) as src,out.open('wb') as dst:
                        shutil.copyfileobj(src,dst)
    data=a.out/'detector.yaml'
    data.write_text(yaml.safe_dump({'path':str(a.out/'detector'),'train':'images/train',
                                     'val':'images/val','names':{0:'lesion'}}))
    model=YOLO(str(a.checkpoint))
    device=0 if torch.cuda.is_available() else 'cpu'
    opts=dict(data=str(data),epochs=1,imgsz=1024,batch=2,device=device,workers=0,freeze=22,nbs=2,
              optimizer='SGD',lr0=.0005,lrf=1.,warmup_epochs=0,amp=False,seed=42,
              mosaic=0,mixup=0,copy_paste=0,fliplr=0,flipud=0,translate=0,scale=0,
              hsv_h=0,hsv_s=0,hsv_v=0,degrees=0,shear=0,perspective=0,
              val=False,plots=False,project=str(a.out),name='fine_tune',verbose=False)
    (a.out/'training_config.json').write_text(json.dumps(dict(opts,training_images=40,small_calcification_images=24),indent=2))
    model.train(trainer=ExternalEvaluationTrainer,**opts)
    candidate=a.out/'fine_tune/weights/last.pt'
    if not candidate.is_file(): raise RuntimeError('Training produced no checkpoint')
    models={'baseline':YOLO(str(a.checkpoint)),'candidate':YOLO(str(candidate))}
    counts={key:dict(tp=0,fp=0,fn=0,localized={'calc':0,'mass':0},total={'calc':0,'mass':0}) for key in models}
    for index,uid in enumerate(sampled.image_uid):
        path=a.raw/(uid+'.jpg')
        if sha(path)!=raw_hashes[uid]: raise ValueError('Pilot source hash mismatch')
        gray=apply_clahe(load_gray(path))
        anns=dev[dev.image_uid.eq(uid)]
        for key,m in models.items():
            pred=m.predict(to_3ch(gray),imgsz=1024,conf=.01,max_det=10,device=device,verbose=False)[0]
            boxes=[dict(bbox_xyxy=b,detection_confidence=float(c)) for b,c in
                   zip(pred.boxes.xyxy.cpu().tolist(),pred.boxes.conf.cpu().tolist()) if round(c,4)>=.05]
            hits=match(boxes,anns)
            row=counts[key]
            row['tp']+=len(hits);row['fp']+=len(boxes)-len(hits);row['fn']+=len(anns)-len(hits)
            for kind in row['total']:
                row['total'][kind]+=int(anns.abnormality_type.eq(kind).sum())
                row['localized'][kind]+=sum(anns.iloc[i].abnormality_type==kind for i in hits)
            if index in (0,12,24,36):
                example=cv2.cvtColor(gray,cv2.COLOR_GRAY2BGR)
                for x1,y1,x2,y2 in anns[['x1','y1','x2','y2']].to_numpy(dtype=int):
                    cv2.rectangle(example,(x1,y1),(x2,y2),(60,220,100),12)
                for box in boxes:
                    x1,y1,x2,y2=map(int,box['bbox_xyxy'])
                    cv2.rectangle(example,(x1,y1),(x2,y2),(70,150,250),10)
                scale=520/max(gray.shape)
                cv2.imwrite(str(a.out/f'example_{index:02d}_{key}.jpg'),cv2.resize(example,None,fx=scale,fy=scale))
    for row in counts.values():
        tp,fp,fn=(row[k] for k in ('tp','fp','fn'))
        row.update(f1=2*tp/max(1,2*tp+fp+fn),precision=tp/max(1,tp+fp),recall=tp/max(1,tp+fn))
    result=dict(images=48,device=device,confidence=.05,iou=.50,candidate_sha256=sha(candidate),arms=counts)
    (a.out/'detector_comparison.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result),flush=True)


if __name__=='__main__':
    main()
