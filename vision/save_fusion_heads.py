"""Export experimental, patient-isolated fusion fold heads as numeric arrays."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.preprocessing import StandardScaler

from .meeting_replay import metrics


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',type=Path,required=True)
    parser.add_argument('--b4',type=Path,required=True)
    a=parser.parse_args()
    features=np.load(a.run/'private_fusion_features.npz',allow_pickle=False)
    metadata=pd.read_csv(a.run/'private_fusion_lineage.csv')
    truth=metadata.truth.to_numpy()
    x=np.concatenate([features['enhanced'],features['original']],axis=1)
    folds=StratifiedGroupKFold(5,shuffle=True,random_state=42)
    arrays={}
    predictions=np.zeros(len(x))
    for fold,(fit,check) in enumerate(folds.split(x,truth,metadata.patient)):
        if set(metadata.patient.iloc[fit])&set(metadata.patient.iloc[check]):
            raise ValueError('Patient leakage')
        scaler=StandardScaler().fit(x[fit])
        clf=LogisticRegression(C=.03,max_iter=500).fit(scaler.transform(x[fit]),truth[fit])
        predictions[check]=clf.predict_proba(scaler.transform(x[check]))[:,1]
        arrays.update({f'{fold}_mean':scaler.mean_,f'{fold}_scale':scaler.scale_,
                       f'{fold}_coef':clf.coef_,f'{fold}_intercept':clf.intercept_})
    state=torch.load(a.b4,map_location='cpu',weights_only=True)['model']
    logits=torch.nn.functional.linear(torch.from_numpy(features['enhanced']),state['classifier.1.weight'],
                                      state['classifier.1.bias']).flatten().sigmoid().numpy()
    report=json.loads((a.run/'metrics.json').read_text())
    replay=metrics(truth,predictions,.5)
    expected=report['fusion']['groups']['all']['concatenated']
    if not all(np.isclose(value,expected[key],rtol=0,atol=1e-12) for key,value in replay.items()):
        raise ValueError('Saved fold heads do not reproduce the reported result')
    report['fusion']['frozen_b4_same_enhanced_crops']={kind:metrics(truth[mask],logits[mask],.44)
      for kind,mask in [('all',np.ones(len(x),bool)),('calc',metadata.type.eq('calc')),('mass',metadata.type.eq('mass'))]}
    np.savez_compressed(a.run/'research_fusion_fold_heads.npz',**arrays)
    (a.run/'metrics.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
