"""Execute the registered B4 weighted-BCE trial on explicitly transferred dev files."""
import argparse,csv,hashlib,json,os,time,platform
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import torch
from vision import train_classifier as training
from vision.classifier_experiment import crop_predictions,compare

def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def dump(p,x):
    t=p.with_suffix('.tmp');t.write_text(json.dumps(x,indent=2,allow_nan=False));t.replace(p)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,required=True);ap.add_argument('--resume',action='store_true');a=ap.parse_args()
    root=a.root.resolve();out=root/'outputs/b4_weighted_bce_dual_20261125'
    assert torch.cuda.is_available(),'CUDA required'
    assert sha(root/'identity.json')=='445e713a7d70ffd8584405bb21e306aa1fe7a462cc46a33042e5cf89ec47e432'
    assert sha(root/'b4_original.pt')=='7290e789d78455aece6928ce381e06ac5f2ee21551ca6158c6a7cb659f1859fa'
    assert sha(root/'prepared/manifest.csv')=='c394cf9218ca48e3e964c2fc9cdee0f19244e513e3ed3aa3f390b6f27fa55925'
    identity=json.loads((root/'identity.json').read_text());audit=identity['data']
    owners={}
    for split,n,patients in [('train',2375,1034),('val',405,183)]:
        rows=audit['crops'][split];assert len(rows)==n and len({r['patient_id'] for r in rows})==patients
        for r in rows:
            p=root/'prepared/classifier'/r['path'];assert sha(p)==r['sha256']
            owner=(split,r['patient_id'],r['label']);assert r['sha256'] not in owners or owners[r['sha256']]==owner;owners[r['sha256']]=owner
    assert not {r['patient_id'] for r in audit['crops']['train']}&{r['patient_id'] for r in audit['crops']['val']}
    assert not (root/'prepared/classifier/test').exists()
    prepared=(root/'prepared').resolve();args=SimpleNamespace(prepared=prepared,device='cuda:0')
    contract=dict(experiment='b4_gamma0_weighted_bce',gamma=0,alpha=1400/2375,threshold=.44,epochs=30,patience=8,batch=16,workers=2,lr=.0001,weight_decay=.0001,seed=42,freeze_epochs=2,
        source_sha256=sha(__file__),protocol_sha256=sha(root/'protocol.md'),identity_sha256=sha(root/'identity.json'),baseline_sha256=sha(root/'b4_original.pt'),python=platform.python_version(),torch=str(torch.__version__))
    claim_hash=hashlib.sha256(json.dumps(contract,sort_keys=True).encode()).hexdigest()
    if a.resume:
        assert json.loads((out/'contract.json').read_text())==contract
        assert not (out/'comparison.json').exists()
        baseline=json.loads((out/'baseline_predictions.json').read_text())
    else:
        out.mkdir(parents=True,exist_ok=False);dump(out/'contract.json',contract)
        baseline=crop_predictions(root/'b4_original.pt',args,audit)
        old={r['crop']:r for r in csv.DictReader((root/'b4_predictions.csv').open())}
        archived=np.array([float(old[Path(r['path']).name]['probability']) for r in baseline['rows']])
        error=float(np.max(np.abs(archived-np.array(baseline['probability']))));assert error<=1e-4
        m=training.metrics_at(np.array(baseline['probability']),np.array(baseline['truth']),.44)
        assert abs(m['f1']-.726790450928382)<1e-10 and [m[k] for k in ['tn','fp','fn','tp']]==[165,70,33,137]
        dump(out/'baseline_predictions.json',baseline);dump(out/'baseline_replay.json',dict(metrics=m,max_error=error,gpu=torch.cuda.get_device_name(0)))
    training.best_threshold=lambda probs,truth:.44
    original_save=training.save_atomic;timer=time.monotonic()
    def guarded_save(payload,path):
        original_save(payload,path)
        if Path(path).name=='last.pt' and time.monotonic()-timer>7200:raise TimeoutError('120min complete-epoch budget; incomplete run must not promote')
    training.save_atomic=guarded_save
    training.seed_all(42);torch.backends.cudnn.benchmark=False;torch.use_deterministic_algorithms(True)
    argv=['--data',str(prepared/'classifier'),'--out',str(out/'training'),'--epochs','30','--batch','16','--lr','.0001','--weight-decay','.0001','--gamma','0','--alpha','auto','--freeze-epochs','2','--workers','2','--patience','8','--seed','42','--data-identity',claim_hash]
    if a.resume:argv+=['--resume',str(out/'training/last.pt')]
    training.main(argv)
    candidate=crop_predictions(out/'training/best.pt',args,audit)
    report=compare(baseline,candidate)
    b=report['baseline']['fixed_0_44'];c=report['candidate']['fixed_0_44']
    report['acceptance_gates']['recall_drop_at_most_002']=c['sensitivity']>=b['sensitivity']-.02
    report['decision']='candidate_for_pipeline_validation' if all(report['acceptance_gates'].values()) else 'retain_original_B4'
    report.update(contract=contract,training_complete=True,wall_training_seconds=time.monotonic()-timer,target_080_met=c['f1']>=.80,target_089_met=c['f1']>=.89,
        best_sha256=sha(out/'training/best.pt'),last_sha256=sha(out/'training/last.pt'),holdout_access=False)
    dump(out/'candidate_predictions.json',candidate);dump(out/'comparison.json',report)
    assert sha(root/'b4_original.pt')==contract['baseline_sha256']
    print('B4_BCE_COMPLETE',json.dumps(report),flush=True)

if __name__=='__main__':main()
