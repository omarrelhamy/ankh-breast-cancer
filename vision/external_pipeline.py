"""Score external lesion proposals with the two frozen pathology classifiers."""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile

import cv2
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np
import torch
from torchvision.models import resnet50

from .architecture_data import BOX_COLUMNS, load_cohorts, local_cache
from .baseline import sha256
from .cls_utils import eval_transform
from .common import apply_clahe
from .external_mammography import native
from .localized_b4 import assign, crop_tensor, load_b4
from .meeting_replay import metrics

RESNET_SHA='43c0be1f74435f1d0db016b65db102d491e7500feaf7156cfae67caa56fa1fc7'


def load_resnet(path):
    if sha256(path)!=RESNET_SHA:
        raise ValueError('Frozen ResNet checkpoint changed')
    model=torch.nn.Module()
    net=resnet50(weights=None)
    model.features=torch.nn.Sequential(*list(net.children())[:-1])
    model.classifier=torch.nn.Sequential(torch.nn.Dropout(.4),torch.nn.Linear(2048,1))
    model.load_state_dict(torch.load(path,weights_only=True,map_location='cpu')['model'],strict=True)
    return model.eval()


def render(path, examples):
    fig, axes=plt.subplots(len(examples),2,figsize=(9,4.4*len(examples)),squeeze=False,layout='constrained')
    for (label, gray, truth, old, new), panels in zip(examples,axes,strict=True):
        for ranked, ax, name in zip((old,new),panels,('Frozen YOLOv8s','KETEM YOLO11s, BI-RADS 4–5'),strict=True):
            ax.imshow(gray,cmap='gray')
            for boxes,color in ((truth,'#ffcf4b'),([b for b,_ in ranked],'#4ed8ff')):
                for x1,y1,x2,y2 in boxes:
                    ax.add_patch(Rectangle((x1,y1),x2-x1,y2-y1,fill=False,edgecolor=color,linewidth=1.15))
            ax.set_title(f'{label}\n{name}',fontsize=9)
            ax.axis('off')
    fig.suptitle('CBIS-DDSM development examples | yellow annotation, blue model proposal',fontsize=12)
    fig.savefig(path,dpi=160)
    plt.close(fig)


@torch.inference_mode()
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root',type=Path,required=True)
    ap.add_argument('--figure',type=Path,required=True)
    a=ap.parse_args()
    data, out=a.root/'inputs',a.root/'results'
    torch.set_num_threads(5)
    cv2.setNumThreads(1)
    _,orig,dev=load_cohorts(data/'original_manifest.csv',data/'corrected.csv')
    b4_reference=local_cache(data/'pipeline.json',orig,dev)
    resnet_reference=local_cache(data/'resnet.json',orig,dev)
    proposals=json.loads((out/'yolo11_s_full_proposals.json').read_text())
    b4=load_b4(data/'classifier_best.pt','cpu')
    resnet=load_resnet(data/'resnet.pt')
    transform=eval_transform()
    trace,examples=[],{}
    with ZipFile(data/'native.zip') as archive:
        index={r['uid']:r for r in json.loads(archive.read('fingerprints.json'))['images']}
        for j,(uid,rows) in enumerate(dev.groupby('image_uid',sort=True),1):
            current=b4_reference[uid]
            other=resnet_reference[uid]
            if [(r['bbox_xyxy'],r['detection_confidence']) for r in current]!=[(r['bbox_xyxy'],r['detection_confidence']) for r in other]:
                raise ValueError('Frozen proposal correspondence changed')
            old=[(np.array(r['bbox_xyxy']),r['detection_confidence']) for r in current]
            new=[(np.array(box),c) for box,c,k in proposals[uid] if k==0 and round(c,4)>=.05][:10]
            score=max((r['malignancy_probability'] for r in current),default=0.)
            blend=max(((r['malignancy_probability']+s['malignancy_probability'])/2
                       for r,s in zip(current,other,strict=True)),default=0.)
            external_score=external_resnet=external_blend=0.
            if new:
                gray=native(archive,index,uid,rows)
                enhanced=apply_clahe(gray)
                x=torch.stack([crop_tensor(enhanced,box,transform) for box,_ in new])
                p=b4(x).sigmoid().flatten()
                q=resnet.classifier(resnet.features(x).flatten(1)).sigmoid().flatten()
                external_score,external_resnet,external_blend=(round(float(v.max()),4) for v in (p,q,(p+q)/2))
            truth=rows.label.eq('malignant').to_numpy()
            trace.append([int(truth.any()),score,blend,external_score,external_resnet,external_blend])
            ground=rows[BOX_COLUMNS].to_numpy()
            matched_old=set(assign(old,ground,.50).values())
            matched_new=set(assign(new,ground,.50).values())
            if 'External-only localization' not in examples and any(truth[i] for i in matched_new-matched_old):
                examples['External-only localization']=(gray,ground,old,new)
            if ('Calcification missed by external detector' not in examples and
                    any(rows.iloc[i].abnormality_type=='calc' for i in matched_old-matched_new)):
                gray=native(archive,index,uid,rows)
                examples['Calcification missed by external detector']=(gray,ground,old,new)
            if j%50==0 or j==348:
                print('Integrated mammograms',j,flush=True)
    scores=np.asarray(trace)
    keys=('frozen_yolo_b4','frozen_yolo_b4_resnet','external_b4','external_resnet','external_b4_resnet')
    result={k:metrics(scores[:,0],scores[:,i],.36) for i,k in enumerate(keys,1)}
    if len(trace)!=348 or abs(result['frozen_yolo_b4']['f1']-.645933014354067)>1e-12:
        raise ValueError('Frozen reference failed to reproduce')
    if examples:
        render(a.figure,[(label,*payload) for label,payload in examples.items()])
    (out/'external_pipeline.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result),flush=True)


if __name__=='__main__':
    main()
