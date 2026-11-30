"""Evaluate the tensor-only HD00 YOLOv5m ROI detector with the same matching."""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile

import cv2
import numpy as np
import torch
from models.yolo import DetectionModel
from utils.augmentations import letterbox
from utils.general import non_max_suppression, scale_boxes

from .architecture_data import load_cohorts
from .external_mammography import evaluate, native
from .resume_detector import pilot_ids


@torch.inference_mode()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--cohort',choices=('pilot','full'),default='pilot')
    a=p.parse_args()
    torch.set_num_threads(4)
    cv2.setNumThreads(1)
    data=a.root/'inputs'
    _,_,dev=load_cohorts(data/'original_manifest.csv',data/'corrected.csv')
    groups=dev.groupby('image_uid',sort=True)
    ids=pilot_ids(dev) if a.cohort=='pilot' else list(groups.groups)
    net=DetectionModel(str(a.root/'legacy/models/yolov5m.yaml'),ch=3,nc=1)
    net.load_state_dict(torch.load(a.root/'clean/hd00.pth',map_location='cpu',weights_only=True),strict=True)
    net.eval()
    ranked={}
    with ZipFile(data/'native.zip') as archive:
        index={r['uid']:r for r in json.loads(archive.read('fingerprints.json'))['images']}
        for j,uid in enumerate(ids,1):
            gray=native(archive,index,uid,groups.get_group(uid))
            image=cv2.cvtColor(gray,cv2.COLOR_GRAY2RGB)
            boxed=letterbox(image,1024,auto=True,stride=32)[0]
            x=torch.from_numpy(np.ascontiguousarray(boxed.transpose(2,0,1))).float()[None]/255.
            pred=non_max_suppression(net(x)[0],conf_thres=.001,iou_thres=.70,agnostic=True,max_det=100)[0]
            pred[:,:4]=scale_boxes(x.shape[2:],pred[:,:4],gray.shape)
            ranked[uid]=[(row[:4].tolist(),float(row[4]),0) for row in pred]
            if j%25==0 or j==len(ids):
                print('HD00',a.cohort,j,flush=True)
    report=evaluate(ranked,groups)
    (a.root/'results'/f'hd00_{a.cohort}.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report),flush=True)


if __name__=='__main__':
    main()
