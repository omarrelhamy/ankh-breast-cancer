"""ONE preregistered fixed ensemble experiment. Requires authorized Colab Drive and CUDA.

Run with the existing locked GPU environment. Never reads test crop members.
Pipeline promotion is a separate gated step; this script only evaluates crops.
"""
import argparse
import csv
import hashlib
import json
import os
import random
import time
import zipfile
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score, roc_auc_score
from torch.utils.data import DataLoader, Dataset
from torchvision import models, transforms

REFERENCE = '43c0be1f74435f1d0db016b65db102d491e7500feaf7156cfae67caa56fa1fc7'
PREDICTIONS = '614ff478d5ad9c3e041b92dc51de2be0a7833fe2d9b4089ab3470043a523e7ca'
IDENTITY = '445e713a7d70ffd8584405bb21e306aa1fe7a462cc46a33042e5cf89ec47e432'
ARCHIVE = 'd31a66f8bb5b52cd3c2025093d409c062fdd2f1abb54006737db8d17f3b2edb6'
THRESHOLD = .48


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write_json(path, payload):
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(payload, indent=2, allow_nan=False))
    os.replace(temporary, path)


def save(path, payload):
    temporary = path.with_suffix('.tmp')
    torch.save(payload, temporary)
    os.replace(temporary, path)


class Square:
    def __call__(self, image):
        w, h = image.size
        size = max(w, h)
        canvas = Image.new('RGB', (size, size), (0, 0, 0))
        canvas.paste(image, ((size-w)//2, (size-h)//2))
        return canvas


def transform(training=False):
    steps = [Square(), transforms.Resize((380, 380))]
    if training:
        steps += [transforms.RandomHorizontalFlip(), transforms.RandomVerticalFlip(), transforms.RandomRotation(15)]
    return transforms.Compose(steps + [transforms.ToTensor(), transforms.Normalize([.485,.456,.406],[.229,.224,.225])])


class Model(torch.nn.Module):
    def __init__(self, pretrained=False):
        super().__init__()
        net = models.resnet50(weights=models.ResNet50_Weights.IMAGENET1K_V1 if pretrained else None)
        self.features = torch.nn.Sequential(*list(net.children())[:-1])
        self.classifier = torch.nn.Sequential(torch.nn.Dropout(.4), torch.nn.Linear(2048,1))

    def forward(self, x):
        return self.classifier(self.features(x).flatten(1))


class Crops(Dataset):
    def __init__(self, root, rows, training=False):
        self.root, self.rows, self.transform = root, rows, transform(training)

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, index):
        row = self.rows[index]
        with Image.open(self.root / row['path']) as image:
            image = self.transform(image.convert('RGB'))
        return image, int(row['label'] == 'malignant')


@torch.no_grad()
def predict(model, loader):
    model.eval()
    return np.concatenate([torch.sigmoid(model(x.cuda()).view(-1)).cpu().numpy() for x, _ in loader])


def metrics(y, p):
    pred = p >= THRESHOLD
    return dict(n=len(y), threshold=THRESHOLD, f1=float(f1_score(y,pred,zero_division=0)),
                accuracy=float(accuracy_score(y,pred)), auc=float(roc_auc_score(y,p)) if len(set(y))==2 else None,
                precision=float(precision_score(y,pred,zero_division=0)), recall=float(recall_score(y,pred,zero_division=0)),
                confusion_TN_FP_FN_TP=confusion_matrix(y,pred,labels=[0,1]).ravel().tolist())


def compare(rows, baseline, candidate):
    y = np.array([r['label']=='malignant' for r in rows], dtype=int)
    reports = {}
    for kind in ('all','mass','calc'):
        mask = np.array([kind=='all' or r['abnormality_type']==kind for r in rows])
        reports[kind] = {name:metrics(y[mask],p[mask]) for name,p in [('reference',baseline),('candidate',candidate)]}
    patients = sorted({r['patient_id'] for r in rows})
    clusters = {patient:[i for i,r in enumerate(rows) if r['patient_id']==patient] for patient in patients}
    rng = np.random.default_rng(42)
    samples = []
    for _ in range(1000):
        ids = [i for patient in rng.choice(patients,len(patients),replace=True) for i in clusters[patient]]
        b,c = metrics(y[ids],baseline[ids]),metrics(y[ids],candidate[ids])
        samples.append([b['f1'],c['f1'],c['f1']-b['f1']])
    interval = np.percentile(samples,[2.5,97.5],axis=0).T.tolist()
    b,c = reports['all']['reference'],reports['all']['candidate']
    gates = dict(f1_at_least_080=c['f1']>=.80, paired_f1_lower_bound_positive=interval[2][0]>0,
                 auc_drop_at_most_001=c['auc']>=b['auc']-.01, recall_drop_at_most_002=c['recall']>=b['recall']-.02,
                 subgroup_f1_drop_at_most_002=all(reports[k]['candidate']['f1']>=reports[k]['reference']['f1']-.02 for k in ['mass','calc']))
    return dict(groups=reports, patient_bootstrap=dict(replicates=1000,seed=42,patients=len(patients),
                reference_f1_95=interval[0],candidate_f1_95=interval[1],paired_f1_delta_95=interval[2],selection_bias_removed=False),
                acceptance_gates=gates, decision='eligible_for_pipeline_evaluation' if all(gates.values()) else 'retain_original_pipeline')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--identity', type=Path, required=True)
    parser.add_argument('--protocol', type=Path, required=True)
    parser.add_argument('--work', type=Path, default=Path('/content/ankh_resnet_contrast_inputs'))
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    assert torch.cuda.is_available(), 'CUDA required; do not train on CPU'
    assert args.root.is_dir() and args.protocol.is_file(), 'Authorized mounted Drive and registered protocol required'
    assert sha(args.identity)==IDENTITY, 'Saved strict provenance audit changed'
    audit = json.loads(args.identity.read_text())['data']
    assert audit['test_image_access'] is False and audit['cross_split_identical_pixel_duplicates']==0
    assert audit['original_manifest_sha256']=='c394cf9218ca48e3e964c2fc9cdee0f19244e513e3ed3aa3f390b6f27fa55925'
    rows = {s:sorted(audit['crops'][s],key=lambda r:(r['label'],r['path'])) for s in ['train','val']}
    assert [len(rows[s]) for s in ['train','val']]==[2375,405]
    assert [len({r['patient_id'] for r in rows[s]}) for s in ['train','val']]==[1034,183]
    assert not {r['patient_id'] for r in rows['train']} & {r['patient_id'] for r in rows['val']}
    archive = args.root/'prepared_data_clean_v1.zip'
    assert sha(archive)==ARCHIVE
    expected = {r['path']:r for s in rows for r in rows[s]}
    assert len(expected)==2780
    args.work.mkdir(exist_ok=True,parents=True)
    with zipfile.ZipFile(archive) as source:
        found = set()
        for member in source.infolist():
            parts = Path(member.filename).parts
            if member.is_dir() or 'classifier' not in parts:
                continue
            rel = Path(*parts[parts.index('classifier')+1:]).as_posix()
            if not rel.startswith(('train/','val/')):
                continue
            assert rel in expected and rel not in found, 'Unexpected or duplicate crop'
            target = args.work/rel
            assert target.resolve().is_relative_to(args.work.resolve())
            if not target.exists():
                target.parent.mkdir(parents=True,exist_ok=True)
                with source.open(member) as stream, target.open('xb') as dest:
                    import shutil
                    shutil.copyfileobj(stream,dest)
            assert sha(target)==expected[rel]['sha256'], 'Crop bytes changed'
            found.add(rel)
        assert found==set(expected)
    assert {p.relative_to(args.work).as_posix() for p in args.work.rglob('*.jpg')}==set(expected)
    owners = {}
    for r in expected.values():
        owner = (r['path'].split('/')[0],r['patient_id'],r['label'])
        assert r['sha256'] not in owners or owners[r['sha256']]==owner
        owners[r['sha256']]=owner
    reference = args.root/'classifier/resnet50_comparison_v1/best.pt'
    predictions = args.root/'classifier/resnet50_comparison_v1/resnet50_predictions.csv'
    assert sha(reference)==REFERENCE and sha(predictions)==PREDICTIONS
    saved = {r['crop']:r for r in csv.DictReader(predictions.open())}
    assert len(saved)==405 and set(saved)=={Path(r['path']).name for r in rows['val']}
    for r in rows['val']:
        old=saved[Path(r['path']).name]
        assert int(old['truth'])==int(r['label']=='malignant') and old['lesion_type']==r['abnormality_type']
    torch.set_num_threads(2)
    random.seed(42);np.random.seed(42);torch.manual_seed(42);torch.cuda.manual_seed_all(42)
    train = DataLoader(Crops(args.work,rows['train'],True),batch_size=16,shuffle=True,num_workers=2,pin_memory=True)
    val = DataLoader(Crops(args.work,rows['val']),batch_size=16,shuffle=False,num_workers=2,pin_memory=True)
    model=Model().cuda()
    state=torch.load(reference,map_location='cuda',weights_only=True)
    assert abs(float(state['threshold'])-.48)<1e-9 and state['img_size']==380 and state['class_names']==['benign','malignant']
    model.load_state_dict(state['model'])
    baseline=predict(model,val)
    archived=np.array([float(saved[Path(r['path']).name]['probability']) for r in rows['val']])
    assert np.max(np.abs(baseline-archived))<=1e-4, 'Fresh historical probability replay failed; do not train'
    y=np.array([r['label']=='malignant' for r in rows['val']],dtype=int)
    assert metrics(y,baseline)['confusion_TN_FP_FN_TP']==[174,61,30,140]
    assert np.max(np.abs(baseline-archived))<=1e-4
    out=args.root/'classifier/fixed_ensemble_last_20261124'
    out.mkdir(exist_ok=False)
    bpath=args.root/'classifier/efficientnet_b4_baseline_v1/best.pt'
    bcsv=args.root/'classifier/resnet50_comparison_v1/efficientnetb4_predictions.csv'
    assert sha(bpath)=='7290e789d78455aece6928ce381e06ac5f2ee21551ca6158c6a7cb659f1859fa'
    assert sha(bcsv)=='2db4aeee0c611de346a83faf8faf25858775556c9b5765b3226e872b426e135e'
    del model,state
    torch.cuda.empty_cache()
    model=models.efficientnet_b4(weights=None)
    model.classifier=torch.nn.Sequential(torch.nn.Dropout(.4,inplace=True),torch.nn.Linear(model.classifier[1].in_features,1))
    model=model.cuda();state=torch.load(bpath,map_location='cuda',weights_only=True);model.load_state_dict(state['model'])
    b4=predict(model,val)
    saved_b4={r['crop']:r for r in csv.DictReader(bcsv.open())}
    assert set(saved_b4)==set(saved)
    old_b4=np.array([float(saved_b4[Path(r['path']).name]['probability']) for r in rows['val']])
    assert np.max(np.abs(b4-old_b4))<=1e-4
    for row in rows['val']:assert int(saved_b4[Path(row['path']).name]['truth'])==int(row['label']=='malignant')
    candidate=(baseline+b4)/2
    report=compare(rows['val'],baseline,candidate)
    report.update(experiment='fixed_equal_mean_ensemble',new_training=False,new_weights=False,holdout_access=False,
        protocol_sha256=sha(args.protocol),source_sha256=sha(__file__),identity_sha256=IDENTITY,
        reference_sha256=REFERENCE,b4_sha256=sha(bpath),resnet_max_error=float(np.max(np.abs(baseline-archived))),
        b4_max_error=float(np.max(np.abs(b4-old_b4))),b4_common_threshold=metrics(y,b4),
        environment=dict(torch=str(torch.__version__),gpu=torch.cuda.get_device_name(0)))
    with (out/'paired_predictions.csv').open('w',newline='') as stream:
        writer=csv.writer(stream);writer.writerow(['crop','patient_id','lesion_type','truth','reference','b4','candidate'])
        for row,t,b,v,c in zip(rows['val'],y,baseline,b4,candidate):writer.writerow([row['path'],row['patient_id'],row['abnormality_type'],int(t),float(b),float(v),float(c)])
    report['predictions_sha256']=sha(out/'paired_predictions.csv')
    write_json(out/'comparison.json',report)
    assert sha(reference)==REFERENCE
    print('ENSEMBLE_COMPLETE',json.dumps(report),flush=True)


if __name__=='__main__':main()
