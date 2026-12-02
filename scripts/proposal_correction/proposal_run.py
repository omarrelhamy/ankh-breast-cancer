"""Run in the directory containing native train/dev ZIPs, manifests, cache and models."""
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import cv2
import numpy as np
import pandas as pd
import torch
from PIL import Image
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score, roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.preprocessing import normalize
from ultralytics import YOLO
from vision.cls_utils import build_model, eval_transform
from vision.common import apply_clahe, pad_box, to_3ch


def label_box(box, padded, group):
    gt = group[['x1','y1','x2','y2']].to_numpy()
    overlap = np.maximum(0,np.minimum(box[2:],gt[:,2:])-np.maximum(box[:2],gt[:,:2])).prod(1)
    iou = overlap / ((box[2:]-box[:2]).prod()+(gt[:,2:]-gt[:,:2]).prod(1)-overlap)
    gap = np.maximum(gt[:,:2]-padded[2:],padded[:2]-gt[:,2:]).max(1)
    if (iou>=.5).sum()==1 and (gap<0).sum()==1:
        return group.label.iloc[iou.argmax()]
    return 'background' if (gap>=64).all() else 'ambiguous'


def save_shard(path, rows, features):
    tmp=path.with_suffix('.tmp.npz')
    np.savez_compressed(tmp,rows=json.dumps(rows),features=np.concatenate(features) if features else np.empty((0,1792)))
    tmp.replace(path)


@torch.inference_mode()
def extract():
    torch.set_num_threads(4)
    cv2.setNumThreads(1)
    train=pd.read_csv('manifest.csv').query("split=='train'")
    dev=pd.read_csv('dev.csv')
    assert set(dev.split)=={'val'} and set(dev.patient_id).isdisjoint(train.patient_id)
    cache={r['image_uid']:r['lesions'] for r in json.loads(Path('cache.json').read_text())}
    detector=YOLO('models/detector_best.pt')
    b4=build_model(pretrained=False).eval()
    ck=torch.load('models/classifier_best.pt',map_location='cpu',weights_only=True)
    b4.load_state_dict(ck['model'])
    tf=eval_transform(ck.get('img_size',380))
    for split,cohort in [('train',train),('dev',dev)]:
        with ZipFile(split+'.zip') as z:
            if split=='train':
                files=json.loads(z.read('native-training-fingerprints.json'))
                prefix='native-train'
                assert len(files)==192 and all(r['uid']!='1.3.6.1.4.1.9590.100.1.2.390445679911979677723186008730880664974' for r in files)
            else:
                files=[r for r in json.loads(z.read('fingerprints.json'))['images'] if r['uid'] in set(dev.image_uid)]
                prefix='raw/jpeg'
                assert len(files)==348
            for start in range(0,len(files),24):
                path=Path(f'{split}_{start:03}.npz')
                if path.exists():
                    continue
                rows,features=[],[]
                for r in files[start:start+24]:
                    uid=r['uid']
                    group=cohort.loc[cohort.image_uid==uid]
                    raw=z.read(f"{prefix}/{uid}/{r['filename']}")
                    assert hashlib.sha256(raw).hexdigest()==r['sha256']
                    im=apply_clahe(cv2.imdecode(np.frombuffer(raw,np.uint8),0))
                    h,w=im.shape
                    assert (h,w)==(group.H.iloc[0],group.W.iloc[0])
                    if split=='train':
                        out=detector.predict(to_3ch(im),conf=.05,imgsz=1024,max_det=10,device='cpu',verbose=False)[0].boxes
                        props=[dict(bbox_xyxy=b.tolist(),detection_confidence=float(c)) for b,c in zip(out.xyxy,out.conf)]
                    else:
                        props=[p for p in cache[uid] if p['detection_confidence']>=.05]
                    tensors=[]
                    for p in props:
                        box=np.asarray(p['bbox_xyxy'])
                        padded=np.array(pad_box(box,w,h,pad=.1))
                        label=label_box(box,padded,group)
                        if split=='train' and label=='ambiguous':
                            continue
                        x,y,x2,y2=padded
                        tensors.append(tf(Image.fromarray(im[y:y2,x:x2]).convert('RGB')))
                        rows.append({**p,'uid':uid,'label':label,'patient':group.patient_id.iloc[0]})
                    if tensors:
                        features.append(b4.avgpool(b4.features(torch.stack(tensors))).flatten(1).numpy())
                save_shard(path,rows,features)
                print(path,flush=True)
        if split=='train':
            fit()


def load_split(split):
    blocks=[np.load(p) for p in sorted(Path('.').glob(split+'_*.npz'))]
    return pd.DataFrame([r for b in blocks for r in json.loads(str(b['rows']))]),normalize(np.concatenate([b['features'] for b in blocks]))


def fit():
    rows,x=load_split('train')
    assert rows.label.value_counts().to_dict()==dict(background=287,benign=100,malignant=96)
    for name,y in [('presence',rows.label!='background'),('pathology',rows.label)]:
        head=LogisticRegression(C=10,class_weight='balanced',max_iter=1000).fit(x,y)
        np.savez('head_'+name+'.npz',coef=head.coef_,intercept=head.intercept_,classes=head.classes_.astype(str))


def evaluate():
    from scipy.special import expit,softmax
    rows,x=load_split('dev')
    for name in ['presence','pathology']:
        h=np.load('head_'+name+'.npz')
        logits=x@h['coef'].T+h['intercept']
        rows[name]=expit(logits.ravel())*rows.malignancy_probability if name=='presence' else softmax(logits,axis=1)[:,list(h['classes']).index('malignant')]
    dev=pd.read_csv('dev.csv')
    dev['truth']=dev.label=='malignant'
    cases=dev.groupby('image_uid').agg(patient=('patient_id','first'),truth=('truth','max'))
    cases=cases.join(rows.groupby('uid')[['malignancy_probability','presence','pathology']].max()).fillna(0)
    cases['baseline']=cases.malignancy_probability>=.36
    assert confusion_matrix(cases.truth,cases.baseline).tolist()==[[65,123],[25,135]]
    for fold,(fit_idx,val) in enumerate(StratifiedGroupKFold(5,shuffle=True,random_state=21).split(cases,cases.truth,cases.patient)):
        fit=cases.iloc[fit_idx]
        needed=(fit.truth & fit.baseline).sum()
        for name in ['presence','pathology']:
            cutoff=fit.loc[fit.truth,name].nlargest(needed).min()
            cases.loc[cases.index[val],name+'_call']=(cases.iloc[val][name]>=cutoff).astype(int)
            cases.loc[cases.index[val],name+'_cutoff']=cutoff
        cases.loc[cases.index[val],'fold']=fold
    cases.to_csv('case_results.csv')
    for name in ['presence','pathology']:
        pred=cases[name+'_call']
        print(name,confusion_matrix(cases.truth,pred).tolist(),f1_score(cases.truth,pred),roc_auc_score(cases.truth,cases[name]))


if __name__=='__main__':
    extract()
    evaluate()
