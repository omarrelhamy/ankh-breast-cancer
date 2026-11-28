"""Score the saved B4 head on exactly the original detector's native crops."""
import argparse
import json
from pathlib import Path

import numpy as np
import torch

from .localized_b4 import B4_SHA, metrics
from .resume_detector import sha


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('run','candidate','original','out'):
        parser.add_argument('--'+key,type=Path,required=True)
    a=parser.parse_args()
    torch.set_num_threads(2)
    native=np.load(a.run/'private_matched_features.npz',allow_pickle=False)
    candidate=torch.load(a.candidate,map_location='cpu',weights_only=True)
    if candidate['backbone_sha256']!=B4_SHA or sha(a.original)!=B4_SHA:
        raise ValueError('Classifier feature and checkpoint provenance mismatch')
    base=torch.load(a.original,map_location='cpu',weights_only=True)['model']
    original_head={'weight':base['classifier.1.weight'],'bias':base['classifier.1.bias']}
    adapted_head=candidate['head']
    y=native['image_truth']
    f=native['features']
    cases=[np.load(a.run/f'private_original_case_features_{i:02d}.npy',allow_pickle=False) for i in range(len(y))]
    report={}
    for name,head in [('original',original_head),('adapted',adapted_head)]:
        def predict(features):
            with torch.no_grad():
                return torch.nn.functional.linear(torch.as_tensor(features),**head).flatten().sigmoid().numpy().round(4)
        matched_scores=predict(f)
        scores=[max(predict(x),default=0.) for x in cases]
        report[name]={'pipeline':metrics(y,scores,.36),'matched_crop':metrics(native['truth'],matched_scores,.44),
                      'by_type':{kind:metrics(native['truth'][mask],matched_scores[mask],.44)
                       for kind in ('mass','calc') for mask in [native['kind']==kind] if mask.any()}}
    paired=json.loads((a.run/'paired_metrics.json').read_text())
    if report['original']['pipeline']!=paired['arms']['original']['pipeline']:
        raise ValueError('Original learned-head replay does not match pipeline scores')
    a.out.write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
