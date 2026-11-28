"""Replay frozen YOLO boxes at zero margin and cross-fit dual-view B4 features."""
import argparse
import hashlib
import json
import time
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
from PIL import Image
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .cls_utils import build_model, eval_transform
from .common import apply_clahe, load_gray, pad_box
from .meeting_replay import match, metrics, proposals

B4_SHA = '7290e789d78455aece6928ce381e06ac5f2ee21551ca6158c6a7cb659f1859fa'


def main():
    p=argparse.ArgumentParser()
    for name in ('cache','manifest','fingerprints','checkpoint','raw','out'):
        p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--wait-seconds',type=int,default=0)
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    torch.set_num_threads(6)
    cv2.setNumThreads(1)
    arch=json.loads(a.fingerprints.read_text())['images']
    hashes={r['uid']:r['sha256'] for r in arch}
    manifest=pd.read_csv(a.manifest)
    if len(manifest)!=405 or set(manifest.split)!={'val'} or manifest.image_uid.nunique()!=348:
        raise ValueError('Expected corrected development-only manifest')
    cache={r['image_uid']:r for r in json.loads(a.cache.read_text())}
    if not set(manifest.image_uid)<=set(cache):
        raise ValueError('Incomplete proposal cache')
    if hashlib.sha256(a.checkpoint.read_bytes()).hexdigest()!=B4_SHA:
        raise ValueError('B4 checkpoint mismatch')
    model=build_model(pretrained=False)
    model.load_state_dict(torch.load(a.checkpoint,map_location='cpu',weights_only=True)['model'])
    device='cuda' if torch.cuda.is_available() else 'cpu'
    model.eval().to(device)
    tf=eval_transform()
    cases={}; pairs=[]; feature_rows=[]
    pending=dict(list(manifest.groupby('image_uid',sort=True)))
    deadline=time.monotonic()+a.wait_seconds
    with torch.inference_mode():
        while pending:
            ready=[uid for uid in pending if (a.raw/(uid+'.jpg')).is_file()]
            if not ready:
                if time.monotonic()>=deadline: break
                time.sleep(2)
                continue
            for uid in ready:
                anns=pending.pop(uid)
                path=a.raw/(uid+'.jpg')
                if hashlib.sha256(path.read_bytes()).hexdigest()!=hashes[uid]:
                    raise ValueError('JPEG fingerprint mismatch')
                gray=load_gray(path)
                if gray.shape!=(anns.H.iloc[0],anns.W.iloc[0]):
                    raise ValueError('Image dimensions differ from manifest')
                boxes=proposals(cache[uid])
                hits=match(boxes,anns)
                zscores=[]
                if boxes:
                    enh=apply_clahe(gray)
                    views=[]; hit_rows=[]
                    for b in boxes:
                        x1,y1,x2,y2=pad_box(b['bbox_xyxy'],gray.shape[1],gray.shape[0],pad=0.)
                        views.append(tf(Image.fromarray(enh[y1:y2,x1:x2]).convert('RGB')))
                    for i,box in hits.items():
                        x1,y1,x2,y2=pad_box(box['bbox_xyxy'],gray.shape[1],gray.shape[0],pad=0.)
                        views.append(tf(Image.fromarray(gray[y1:y2,x1:x2]).convert('RGB')))
                        hit_rows.append((next(j for j,b in enumerate(boxes) if b is box),anns.iloc[i]))
                    vectors=[]
                    for i in range(0,len(views),8):
                        batch=torch.stack(views[i:i+8]).to(device)
                        vectors.append(model.avgpool(model.features(batch)).flatten(1))
                    features=torch.cat(vectors)
                    zscores=model.classifier(features[:len(boxes)]).sigmoid().flatten().cpu().numpy().round(4)
                    for j,(k,row) in enumerate(hit_rows):
                        feature_rows.append(torch.stack([features[k],features[len(boxes)+j]]).cpu().numpy())
                        pairs.append((row.patient_id,row.abnormality_type,int(row.label=='malignant')))
                cases[uid]=(int(anns.label.eq('malignant').any()),max((b['malignancy_probability'] for b in boxes),default=0.),
                            float(max(zscores,default=0.)),str(anns.patient_id.iloc[0]))
                if len(cases)%25==0:
                    print('Scored',len(cases),'of 348',flush=True)
    if not cases: raise RuntimeError('No verified originals')
    frame=pd.DataFrame(cases.values(),columns=['truth','archived_margin10','fresh_margin0','patient'])
    result={'images':len(cases),'expected':348,'device':device,'checkpoint_sha256':B4_SHA,
            'full_development':not pending,'pipeline':{c:metrics(frame.truth,frame[c],.36)
                for c in ['archived_margin10','fresh_margin0']}}
    if not pending and abs(result['pipeline']['archived_margin10']['f1']-.645933014354067)>1e-10:
        raise ValueError('Archived full baseline did not reproduce')
    if len(pairs)>=30:
        meta=pd.DataFrame(pairs,columns=['patient','type','truth'])
        z=np.stack(feature_rows)
        np.savez_compressed(a.out/'private_fusion_features.npz',enhanced=z[:,0],original=z[:,1])
        meta.to_csv(a.out/'private_fusion_lineage.csv',index=False)
        cv=StratifiedGroupKFold(5,shuffle=True,random_state=42)
        estimator=make_pipeline(StandardScaler(),LogisticRegression(C=.03,max_iter=500))
        arms={'enhanced':z[:,0],'original':z[:,1],'concatenated':np.concatenate([z[:,0],z[:,1]],axis=1)}
        scores={name:cross_val_predict(estimator,v,meta.truth,groups=meta.patient,cv=cv,
                                      method='predict_proba')[:,1] for name,v in arms.items()}
        result['fusion']={'scope':'Development-only patient-grouped out-of-fold feasibility; IoU >= .50 matched boxes only',
                          'groups':{kind:{name:metrics(meta.truth[m],prob[m],.5) for name,prob in scores.items()}
                            for kind,m in [('all',np.ones(len(meta),bool)),('mass',meta.type.eq('mass')),('calc',meta.type.eq('calc'))]}}
    (a.out/'metrics.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result),flush=True)


if __name__=='__main__':
    main()
