"""Fit a regularized linear head to frozen B4 features using training patients only."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import torch
from torchvision.datasets import ImageFolder
from torch.utils.data import DataLoader
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.preprocessing import StandardScaler

from .cls_utils import eval_transform
from .localized_b4 import load_b4
from .meeting_replay import metrics
from .staged_b4 import stage_crops


def features(root):
    saved=root/'inputs'/'b4_features.npz'
    if saved.exists():
        return dict(np.load(saved,allow_pickle=False))
    net=load_b4(root/'inputs'/'classifier_best.pt','cpu')
    records={}
    with TemporaryDirectory(dir=root) as tmp, torch.inference_mode():
        directory=Path(tmp)
        lineage=stage_crops(root/'inputs'/'crops.zip', directory)
        for split in ('train','val'):
            ds=ImageFolder(directory/split,transform=eval_transform())
            loader=DataLoader(ds,batch_size=8,num_workers=0)
            vectors, prob=[],[]
            for i,(x,_) in enumerate(loader,1):
                v=net.avgpool(net.features(x)).flatten(1)
                vectors.append(v.numpy())
                prob.append(net.classifier(v).sigmoid().flatten().numpy())
                if i%60==0 or i==len(loader):
                    print('B4 feature batches',split,i,len(loader),flush=True)
            records[split+'_x']=np.concatenate(vectors)
            records[split+'_p']=np.concatenate(prob)
            records[split+'_y']=np.asarray(ds.targets)
            for key in ('patient_id','abnormality_type'):
                records[split+'_'+key]=np.asarray([lineage[Path(s)][key] for s,_ in ds.samples],dtype=str)
    np.savez_compressed(saved,**records)
    return records


def fit(scale_x,y,c):
    return LogisticRegression(C=c,max_iter=250,random_state=42).fit(scale_x,y)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root',type=Path,required=True)
    args=ap.parse_args()
    torch.set_num_threads(5)
    d=features(args.root)
    x,y,g=(d['train_'+k] for k in ('x','y','patient_id'))
    xv,yv=d['val_x'],d['val_y']
    baseline=metrics(yv,d['val_p'],.44)
    if abs(baseline['f1']-.726790450928382)>1e-9 or set(g)&set(d['val_patient_id']):
        raise ValueError('Frozen reference differs or patient overlap')
    groups=StratifiedGroupKFold(n_splits=4,shuffle=True,random_state=42)
    choices=(.001,.01,.1,1.)
    predictions={c:np.zeros(len(y)) for c in choices}
    for a,b in groups.split(x,y,g):
        scaler=StandardScaler().fit(x[a])
        a_x,b_x=scaler.transform(x[a]),scaler.transform(x[b])
        for c in choices:
            predictions[c][b]=fit(a_x,y[a],c).predict_proba(b_x)[:,1]
    minimum_tp=int(((d['train_p']>=.44)&(y==1)).sum())
    candidates=[]
    for c,p in predictions.items():
        for threshold in np.linspace(.05,.95,181):
            calls=p>=threshold
            tp=int(np.sum(calls&(y==1)))
            fp=int(np.sum(calls&(y==0)))
            if tp>=minimum_tp:
                candidates.append((2*tp/(tp+fp+int(y.sum())),tp,-fp,-c,float(threshold)))
    _,_,_,minus_c,thr=max(candidates)
    c=-minus_c
    scaler=StandardScaler().fit(x)
    model=fit(scaler.transform(x),y,c)
    val=model.predict_proba(scaler.transform(xv))[:,1]
    result={'frozen':baseline,'candidate':metrics(yv,val,thr),'train_oof':metrics(y,predictions[c],thr),
            'train_crops':len(y),'development_crops':len(yv),'C':c,'threshold':thr,'fitting':'training patients only'}
    for kind in ('calc','mass'):
        mask=d['val_abnormality_type']==kind
        result[kind]={'frozen':metrics(yv[mask],d['val_p'][mask],.44),'candidate':metrics(yv[mask],val[mask],thr)}
    out=args.root/'results'
    out.mkdir(exist_ok=True)
    np.savez(out/'b4_linear_head.npz',mean=scaler.mean_,scale=scaler.scale_,coef=model.coef_,intercept=model.intercept_,threshold=thr)
    (out/'b4_feature_head.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result),flush=True)


if __name__=='__main__':
    main()
