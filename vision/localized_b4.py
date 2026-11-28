"""Adapt the original B4 decision layer on train-only localized proposals."""
import argparse
import io
import json
import zipfile
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
from PIL import Image
import torch
from ultralytics import YOLO
from sklearn.metrics import confusion_matrix, roc_auc_score

from .cls_utils import build_model, eval_transform
from .common import pad_box, to_3ch
from .resume_detector import ARCHIVE_SHA, sha
from .tiling import iou

B4_SHA = '7290e789d78455aece6928ce381e06ac5f2ee21551ca6158c6a7cb659f1859fa'
YOLO_SHA = '108b5c818b4d211739309ed3ad386861dabe419cf1eb3216e8ae2b8cbb9e7ec5'


def metrics(y, score, threshold):
    tn, fp, fn, tp = map(int, confusion_matrix(y, np.asarray(score)>=threshold,labels=[0,1]).ravel())
    return dict(n=tn+fp+fn+tp,tn=tn,fp=fp,fn=fn,tp=tp,f1=2*tp/max(1,2*tp+fp+fn),
                accuracy=(tp+tn)/max(1,tp+tn+fp+fn),precision=tp/max(1,tp+fp),recall=tp/max(1,tp+fn),
                specificity=tn/max(1,tn+fp),auc=float(roc_auc_score(y,score)) if len(set(y))==2 else None)


def predict_boxes(detector, image, device='cpu'):
    boxes = detector.predict(to_3ch(image),imgsz=1024,conf=.001,max_det=100,
                             device=device,verbose=False)[0].boxes
    return [(np.asarray(b),float(s)) for b,s in zip(boxes.xyxy.cpu().tolist(),boxes.conf.cpu().tolist())]


def assign(boxes, ground, threshold):
    """Confidence-ordered one-to-one localization at a fixed IoU."""
    unmatched = set(range(len(ground)))
    matches = {}
    for index, (box, score) in enumerate(boxes):
        overlap = iou(box,ground)
        eligible = [i for i in sorted(unmatched) if overlap[i]>=threshold]
        if eligible:
            best = max(eligible,key=lambda i:overlap[i])
            unmatched.remove(best)
            matches[index] = best
    return matches


def crop_tensor(image,box,transform):
    h,w=image.shape
    x1,y1,x2,y2=pad_box(box,w,h,pad=.10)
    return transform(Image.fromarray(image[y1:y2,x1:x2]).convert('RGB'))


def embeddings(model,tensors,device):
    with torch.no_grad():
        return torch.cat([model.avgpool(model.features(torch.stack(tensors[i:i+8]).to(device))).flatten(1).cpu()
                          for i in range(0,len(tensors),8)])


def load_b4(path,device):
    if sha(path)!=B4_SHA:
        raise ValueError('Unexpected frozen classifier checkpoint')
    model=build_model(pretrained=False)
    model.load_state_dict(torch.load(path,map_location='cpu',weights_only=True)['model'])
    return model.eval().to(device)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('archive','detector','b4','ensemble','out'):
        parser.add_argument('--'+name,type=Path,required=True)
    a=parser.parse_args()
    if sha(a.archive)!=ARCHIVE_SHA or sha(a.detector)!=YOLO_SHA:
        raise ValueError('Unexpected archive or detector checkpoint')
    torch.manual_seed(42)
    torch.set_num_threads(4)
    cv2.setNumThreads(1)
    device='cuda' if torch.cuda.is_available() else 'cpu'
    angular_device=0 if device=='cuda' else 'cpu'
    a.out.mkdir(parents=True,exist_ok=False)
    model=load_b4(a.b4,device)
    transform=eval_transform()
    detector=YOLO(str(a.detector))
    tensors=[]; train_truth=[]; counts={}
    with zipfile.ZipFile(a.archive) as z:
        manifest=pd.read_csv(z.open('manifest.csv'))
        train=manifest[manifest.split.eq('train')]
        val=manifest[manifest.split.eq('val')]
        if set(train.patient_id)&set(val.patient_id):
            raise ValueError('Patient split overlap')
        sampling=train.sample(frac=1,random_state=742).drop_duplicates('patient_id')
        sampling=sampling.groupby(['abnormality_type','label']).head(48)
        for row in sampling.itertuples(index=False):
            raw=z.read(f'detector/images/train/{row.image_uid}.jpg')
            image=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_GRAYSCALE)
            if image is None:
                raise RuntimeError('Training JPEG cannot be decoded')
            gt=train[train.image_uid.eq(row.image_uid)]
            h,w=image.shape
            ground=gt[['x1','y1','x2','y2']].to_numpy()*[w/row.W,h/row.H,w/row.W,h/row.H]
            boxes=[b for b in predict_boxes(detector,image,angular_device)[:10] if b[1]>=.05]
            for p,g in assign(boxes,ground,.50).items():
                lesion=gt.iloc[g]
                key=(lesion.abnormality_type,lesion.label)
                if counts.get(key,0)>=24:
                    continue
                tensors.append(crop_tensor(image,boxes[p][0],transform))
                train_truth.append(int(lesion.label=='malignant'))
                counts[key]=counts.get(key,0)+1
        if min(train_truth.count(0),train_truth.count(1))<12:
            raise RuntimeError('Too few correctly localized training crops')
        print('Matched train crops',len(tensors),counts,flush=True)
        features=embeddings(model,tensors,device)
        old=model.classifier[1].cpu()
        head=torch.nn.Linear(old.in_features,1)
        head.load_state_dict(old.state_dict())
        anchor=[p.detach().clone() for p in head.parameters()]
        optim=torch.optim.SGD(head.parameters(),lr=.003,momentum=.8)
        train_y=torch.tensor(train_truth,dtype=torch.float32)
        generator=torch.Generator().manual_seed(42)
        for epoch in range(3):
            for ix in torch.randperm(len(train_y),generator=generator).split(12):
                logits=head(features[ix]).flatten()
                penalty=sum((p-original).square().sum() for p,original in zip(head.parameters(),anchor))
                loss=torch.nn.functional.binary_cross_entropy_with_logits(logits,train_y[ix])+.2*penalty
                optim.zero_grad()
                loss.backward()
                optim.step()
        checkpoint=a.out/'b4_localized_head.pt'
        torch.save(dict(head=head.state_dict(),backbone_sha256=B4_SHA,threshold=.44,
                        optimizer=optim.state_dict(),epochs=3),checkpoint)
        print('B4 head saved',flush=True)
        del tensors,features,detector
        val_scores=[]; candidate_scores=[]; y=[]
        paths=sorted(n for n in z.namelist() if n.startswith('classifier/val/') and n.endswith('.jpg'))
        if len(paths)!=405:
            raise ValueError('Expected 405 original development annotation crops')
        archived=pd.read_csv(a.ensemble)
        for i in range(0,len(paths),8):
            tensors=[]
            for path in paths[i:i+8]:
                with Image.open(io.BytesIO(z.read(path))) as im:
                    tensors.append(transform(im.convert('RGB')))
                y.append(int(path.split('/')[2]=='malignant'))
            f=embeddings(model,tensors,device)
            with torch.no_grad():
                val_scores.extend(old(f).sigmoid().flatten().tolist())
                candidate_scores.extend(head(f).sigmoid().flatten().tolist())
        if len(archived)!=405 or len(set(archived.crop))!=405:
            raise ValueError('Unexpected ensemble crop cohort')
        by_crop=archived.assign(crop=archived.crop.map(lambda name:Path(name).name)).set_index('crop')
        keys=[Path(path).name for path in paths]
        aligned=by_crop.loc[keys]
        if list(aligned.truth)!=y:
            raise ValueError('Ensemble and archive class labels differ')
        reference=(aligned.reference+aligned.b4)/2.
        result=dict(training_crops={':'.join(k):v for k,v in counts.items()},
                    trained_head_sha256=sha(checkpoint), ensemble_operating_threshold=.48,
                    archived_ensemble=metrics(y,reference,.48), baseline=metrics(y,val_scores,.44),
                    candidate=metrics(y,candidate_scores,.44),
                    paired_by_type={t:{'baseline':metrics(np.asarray(y)[mask],np.asarray(val_scores)[mask],.44),
                                       'candidate':metrics(np.asarray(y)[mask],np.asarray(candidate_scores)[mask],.44)}
                                    for t in ('mass','calc') for mask in [aligned.lesion_type.eq(t)]},
                    archived_b4_max_abs_difference=float(np.max(np.abs(np.asarray(val_scores)-aligned.b4))))
    (a.out/'classifier_metrics.json').write_text(json.dumps(result,indent=2))
    print('B4_EVALUATION',json.dumps(result),flush=True)


if __name__=='__main__':
    main()
