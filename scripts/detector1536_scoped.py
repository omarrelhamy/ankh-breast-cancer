"""Execute preregistered full-image 1024/1536 comparison, never tiles or holdout."""
import argparse,hashlib,json,time,platform,importlib.metadata
from pathlib import Path
import numpy as np
import torch
from sklearn.metrics import f1_score,roc_auc_score
from vision.cohort_amendment import load_amendment,verify_original_bytes
from vision.tiled_experiment import atomic_json,evaluate_image,seed_inference
from vision.experiment_metrics import classification,summarize,localization
from vision.pipeline import MammogramPipeline
from vision.tiling import iou

def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def describe(records,arm):
 m=classification([r['truth'] for r in records],[r[arm]['probability'] for r in records],.36);m['accuracy']=(m['tn']+m['tp'])/m['n']
 rows=[r[arm] for r in records];loc={k:sum(r['localization'][k] for r in rows) for k in ['tp','total','unmatched']};loc['recall']=loc['tp']/loc['total'];loc['unmatched_per_image']=loc['unmatched']/len(rows)
 loc['by_type']={}
 for k in ['mass','calc']:
  n=sum(r['localization']['by_type'][k]['total'] for r in rows);tp=sum(r['localization']['by_type'][k]['matched'] for r in rows);loc['by_type'][k]=dict(matched=tp,total=n,recall=tp/n)
 loc['recall_by_iou']={t:sum(r['localization_by_iou'][t]['tp'] for r in rows)/loc['total'] for t in ['0.25','0.5','0.75']}
 overlaps=[v for r in rows for v in r['matched_ious']];loc['mean_matched_iou']=float(np.mean(overlaps)) if overlaps else None
 m.update(localization=loc,mean_seconds=float(np.mean([r['seconds'] for r in rows])),p95_seconds=float(np.percentile([r['seconds'] for r in rows],95)),peak_allocated_bytes=max(r['peak_allocated_bytes'] for r in rows),no_detection_images=sum(not r['proposals'] for r in rows),no_detection_malignant_images=sum(not r[arm]['proposals'] and r['truth']==1 for r in records))
 m['by_image_lesion_type']={}
 for k in ['mass','calc']:
  rr=[r for r in records if k in r['types']];g=classification([r['truth'] for r in rr],[r[arm]['probability'] for r in rr],.36);g['accuracy']=(g['tn']+g['tp'])/g['n'];m['by_image_lesion_type'][k]=g
 return m

def bootstrap(records,arms):
 patients=sorted({r['patient_id'] for r in records});assert len(patients)==183
 clusters={p:[i for i,r in enumerate(records) if r['patient_id']==p] for p in patients};rng=np.random.default_rng(42)
 samples={a:{k:[] for k in ['f1','accuracy','auc','precision','recall']} for a in arms}
 for _ in range(1000):
  ii=np.array([i for p in rng.choice(patients,len(patients),replace=True) for i in clusters[p]]);y=np.array([records[i]['truth'] for i in ii])
  for a in arms:
   p=np.array([records[i][a]['probability'] for i in ii]);b=p>=.36;tp=np.sum(b&(y==1));fp=np.sum(b&(y==0));fn=np.sum(~b&(y==1));n=samples[a]
   n['f1'].append(float(2*tp/(2*tp+fp+fn)) if 2*tp+fp+fn else 0.);n['accuracy'].append(float(np.mean(b==y)));n['precision'].append(float(tp/(tp+fp)) if tp+fp else 0.);n['recall'].append(float(tp/(tp+fn)) if tp+fn else 0.);n['auc'].append(float(roc_auc_score(y,p)) if len(set(y))==2 else np.nan)
 out=dict(replicates=1000,seed=42,patients=len(patients),selection_bias_removed=False,metrics_95={},paired_delta_95={},paired_f1_delta_98_333={})
 for a in arms:
  out['metrics_95'][a]={k:np.nanpercentile(v,[2.5,97.5]).tolist() for k,v in samples[a].items()}
  if a!='original1024':
   out['paired_delta_95'][a]={k:np.nanpercentile(np.array(v)-samples['original1024'][k],[2.5,97.5]).tolist() for k,v in samples[a].items()}
   out['paired_f1_delta_98_333'][a]=np.percentile(np.array(samples[a]['f1'])-samples['original1024']['f1'],[100/120,100-100/120]).tolist()
 return out

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,required=True);ap.add_argument('--resume',action='store_true');args=ap.parse_args();root=args.root;out=root/'outputs/detector1536_dual_20261125'
 assert torch.cuda.is_available()
 expected={'yolo_original.pt':'108b5c818b4d211739309ed3ad386861dabe419cf1eb3216e8ae2b8cbb9e7ec5','b4_original.pt':'7290e789d78455aece6928ce381e06ac5f2ee21551ca6158c6a7cb659f1859fa'}
 for n,h in expected.items():assert sha(root/n)==h
 original,manifest,fingerprints,audit,payload=load_amendment(root/'original_manifest.csv',root/'fingerprints.json');verify_original_bytes(original,fingerprints,root/'raw')
 bce=root/'outputs/b4_weighted_bce_dual_20261125';comparison=json.loads((bce/'comparison.json').read_text());passed=comparison['decision']=='candidate_for_pipeline_validation'
 arms=['original1024','original1536']+(['bce1024','bce1536'] if passed else [])
 contract=dict(experiment='original_yolo_full_image_1536',weights=expected,source_sha256=sha(__file__),protocol_sha256=sha(root/'protocol.md'),original_manifest_sha256=sha(root/'original_manifest.csv'),corrected_manifest_sha256=hashlib.sha256(payload).hexdigest(),fingerprints_sha256=sha(root/'fingerprints.json'),bce_comparison_sha256=sha(bce/'comparison.json'),bce_promoted=passed,arms=arms,settings=dict(imgsz=[1024,1536],proposal_conf=.01,retain_rounded4_conf=.05,max_lesions=10,threshold=.36,crop_pad=.10,seed=42,max_minutes=90),python=platform.python_version(),packages={p:importlib.metadata.version(p) for p in ['torch','torchvision','ultralytics','numpy','opencv-python']},gpu=torch.cuda.get_device_name(0),source_bundle_sha256=sha(root/'source.json'))
 if passed:contract['candidate_sha256']=sha(bce/'training/best.pt')
 if args.resume:assert json.loads((out/'contract.json').read_text())==contract
 else:out.mkdir(parents=True,exist_ok=False);(out/'pairs').mkdir();atomic_json(out/'contract.json',contract);(out/'validation_manifest_v2.csv').write_bytes(payload)
 seed_inference();pipe=MammogramPipeline(root/'yolo_original.pt',root/'b4_original.pt',device='cuda:0',det_conf=.01);pipe.threshold=.36
 original_model=pipe.classifier;candidate_model=None
 if passed:
  from vision.cls_utils import build_model
  candidate_model=build_model(pretrained=False);candidate_model.load_state_dict(torch.load(bce/'training/best.pt',map_location='cpu',weights_only=True)['model']);candidate_model.to(pipe.device).eval()
 start=time.monotonic();warmed=set();groups=list(manifest.groupby('image_uid',sort=True))
 for index,(uid,g) in enumerate(groups):
  p=out/'pairs'/f'{uid}.json'
  if p.exists():continue
  image=sorted((root/'raw/jpeg'/uid).glob('*.jpg'))[0];pair=dict(uid=uid,patient_id=str(g.patient_id.iloc[0]),truth=int(g.label.eq('malignant').any()),types=sorted(set(g.abnormality_type)))
  order=arms if index%2==0 else list(reversed(arms))
  for arm in order:
   pipe.imgsz=1536 if arm.endswith('1536') else 1024;pipe.classifier=candidate_model if arm.startswith('bce') else original_model
   if arm not in warmed:pipe.predict(image);warmed.add(arm)
   r=evaluate_image(pipe,image,g);r['localization_by_iou']={str(t):localization(r['lesions'],g,t) for t in [.25,.5,.75]};matched=set();values=[]
   for lesion in sorted(r['lesions'],key=lambda l:-l['detection_confidence']):
    overlaps=iou(np.array(lesion['bbox_xyxy']),g[['x1','y1','x2','y2']].to_numpy());eligible=[i for i,v in enumerate(overlaps) if i not in matched and v>=.5]
    if eligible:j=max(eligible,key=lambda j:overlaps[j]);matched.add(j);values.append(float(overlaps[j]))
   r['matched_ious']=values;pair[arm]=r
  atomic_json(p,pair)
  if (index+1)%20==0:print('DETECTOR_PAIRS',index+1,'/348',flush=True)
  if time.monotonic()-start>5400:break
 records=[json.loads(p.read_text()) for p in sorted((out/'pairs').glob('*.json'))];atomic_json(out/'status.json',dict(completed=len(records),expected=348,complete=len(records)==348))
 if len(records)!=348:print('DETECTOR_PARTIAL',len(records),flush=True);return
 metrics={a:describe(records,a) for a in arms};b=metrics['original1024'];assert [b[k] for k in ['tn','fp','fn','tp']]==[65,123,25,135] and abs(b['f1']-.645933014354067)<1e-10,'Original pipeline drift: no promotion'
 uncertainty=bootstrap(records,arms);t=metrics['original1536'];bl=b['localization'];tl=t['localization']
 detector_gates=dict(calc_recall_gain_at_least_005=tl['by_type']['calc']['recall']-bl['by_type']['calc']['recall']>=.05,overall_recall_not_lower=tl['recall']>=bl['recall'],unmatched_increase_at_most_10percent=tl['unmatched_per_image']<=1.1*bl['unmatched_per_image'],latency_at_most3x=t['mean_seconds']<=3*b['mean_seconds'],completed_without_oom=True)
 gates={}
 for a in arms[1:]:
  c=metrics[a];ci=uncertainty['paired_f1_delta_98_333'][a] if len(arms)>2 else uncertainty['paired_delta_95'][a]['f1']
  gates[a]=dict(f1_gain_at_least001=c['f1']-b['f1']>=.01,positive_paired_f1_interval=ci[0]>0,no_added_false_positives=c['fp']<=b['fp'],recall_drop_at_most002=c['sensitivity']>=b['sensitivity']-.02,auc_drop_at_most001=c['auc']>=b['auc']-.01,no_calc_localization_decline=c['localization']['by_type']['calc']['recall']>=bl['by_type']['calc']['recall'],latency_at_most3x=c['mean_seconds']<=3*b['mean_seconds'])
 accepted=[a for a in arms[1:] if all(gates[a].values()) and (not a.endswith('1536') or all(detector_gates.values()))];selected=max(accepted,key=lambda a:metrics[a]['f1']) if accepted else 'original1024'
 for n,h in expected.items():assert sha(root/n)==h
 report=dict(status='development_complete',metrics=metrics,patient_bootstrap=uncertainty,detector_gates=detector_gates,pipeline_gates=gates,selected=selected,target070_met={a:metrics[a]['f1']>=.70 for a in arms},holdout_access=False,training=False,contract=contract,comparison_family_size=len(arms)-1,subgroup_counts_overlap=True)
 atomic_json(out/'comparison.json',report);print('DETECTOR_COMPLETE',json.dumps({k:v for k,v in report.items() if k!='metrics'}),flush=True)
if __name__=='__main__':main()
