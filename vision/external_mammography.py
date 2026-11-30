"""Matched evaluation of tensor-only, mammography-pretrained Digital Eye detectors."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import cv2
import numpy as np
import torch
from ultralytics import YOLO
from ultralytics.nn.tasks import DetectionModel, yaml_model_load

from .architecture_data import BOX_COLUMNS, load_cohorts
from .localized_b4 import assign
from .resume_detector import pilot_ids
from .score_continuation import average_precision


def model_for(path, meta):
    arch = meta['architecture']
    if arch not in ('yolov8s.yaml', 'yolo11s.yaml', 'yolo11m.yaml'):
        raise ValueError('Unexpected architecture')
    if meta['checkpoint_classes'] != {'0':'BIRADS45','1':'BIRADS12'}:
        raise ValueError('Unexpected checkpoint classes')
    wrapper = YOLO(arch, task='detect')
    model = DetectionModel(yaml_model_load(arch), ch=3, nc=2, verbose=False)
    model.load_state_dict(torch.load(path, weights_only=True, map_location='cpu'), strict=True)
    model.names = {0:'BIRADS45',1:'BIRADS12'}
    wrapper.model = model
    return wrapper


def native(archive, index, uid, rows):
    fp = index[uid]
    raw = archive.read(f"raw/jpeg/{uid}/{fp['filename']}")
    if hashlib.sha256(raw).hexdigest()!=fp['sha256']:
        raise ValueError('Unexpected development fingerprint')
    gray = cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_GRAYSCALE)
    if gray is None or gray.shape!=(rows.H.iloc[0], rows.W.iloc[0]):
        raise ValueError('Invalid native geometry')
    return gray


def evaluate(records, groups, cutoff=.05, class_index=None):
    ap, by_kind, tp, fp, total = [], {k:[0,0] for k in ('calc','mass')}, 0, 0, 0
    for uid, proposals in records.items():
        rows = groups.get_group(uid)
        ground = rows[BOX_COLUMNS].to_numpy()
        kinds = rows.abnormality_type.tolist()
        all_ranked = [(np.asarray(box),score) for box,score,k in proposals if class_index is None or class_index==k]
        matched = assign(all_ranked, ground, .50)
        ap.extend((score,i in matched) for i,(_,score) in enumerate(all_ranked))
        selected = [(box,score) for box,score in all_ranked[:10] if round(score,4)>=cutoff]
        matched = assign(selected,ground,.50)
        for i in matched.values():
            by_kind[kinds[i]][0]+=1
        for k in kinds:
            by_kind[k][1]+=1
        total+=len(kinds)
        tp+=len(matched)
        fp+=len(selected)-len(matched)
    return {'images':len(records), 'tp':tp,'fp':fp,'fn':total-tp,'f1':2*tp/(total+tp+fp),
            'precision':tp/max(1,tp+fp),'recall':tp/total,'ap50':average_precision(ap,total),
            'fp_per_image':fp/len(records),'subtypes':by_kind}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--cohort',choices=('pilot','full'),required=True)
    p.add_argument('--models',nargs='+',required=True)
    args=p.parse_args()
    data=args.root/'inputs'
    results=args.root/'results'
    results.mkdir(exist_ok=True)
    torch.set_num_threads(5)
    cv2.setNumThreads(1)
    _, _, dev=load_cohorts(data/'original_manifest.csv',data/'corrected.csv')
    groups=dev.groupby('image_uid',sort=True)
    ids=pilot_ids(dev) if args.cohort=='pilot' else list(groups.groups)
    assert len(ids)==(48 if args.cohort=='pilot' else 348)
    with ZipFile(data/'native.zip') as z:
        index={row['uid']:row for row in json.loads(z.read('fingerprints.json'))['images']}
        for name in args.models:
            file=results/f'{name}_{args.cohort}_proposals.json'
            if file.exists():
                records=json.loads(file.read_text())
                if set(records)!=set(ids):
                    raise ValueError('Mismatched persisted cohort')
            else:
                meta=json.loads((args.root/'clean'/f'{name}.json').read_text())
                model=model_for(args.root/'clean'/f'{name}.pth',meta)
                records={}
                for j,uid in enumerate(ids,1):
                    gray=native(z,index,uid,groups.get_group(uid))
                    image=cv2.cvtColor(gray,cv2.COLOR_GRAY2BGR)
                    pred=model.predict(image,imgsz=640,conf=.001,iou=.70,agnostic_nms=True,
                                       max_det=100,device='cpu',verbose=False)[0].boxes
                    records[uid]=[(b.tolist(),float(s),int(k)) for b,s,k in
                                  zip(pred.xyxy.cpu(),pred.conf.cpu(),pred.cls.cpu())]
                    if j%25==0 or j==len(ids):
                        print(name,args.cohort,j,len(ids),flush=True)
                file.write_text(json.dumps(records)+'\n')
            report={'all_classes':evaluate(records,groups),'birads45_only':evaluate(records,groups,class_index=0)}
            print(name,args.cohort,json.dumps(report),flush=True)
            (results/f'{name}_{args.cohort}.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
