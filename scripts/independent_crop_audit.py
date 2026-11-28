import json,hashlib,argparse
from pathlib import Path
import numpy as np
from sklearn.metrics import roc_auc_score
ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,required=True);root=ap.parse_args().root;r=json.loads((root/'comparison.json').read_text());b=json.loads((root/'baseline_predictions.json').read_text());c=json.loads((root/'candidate_predictions.json').read_text());assert b['rows']==c['rows'] and b['truth']==c['truth']
y=np.array(b['truth']);bp=np.array(b['probability']);cp=np.array(c['probability']);kind=np.array([x['abnormality_type'] for x in b['rows']]);patients=np.array([x['patient_id'] for x in b['rows']]);groups={p:np.flatnonzero(patients==p) for p in sorted(set(patients))};assert len(groups)==183 and len(y)==405
names=['f1','accuracy','auc','precision','recall']
def metrics(y,p):
 pred=p>=.44;tp=int(np.sum(pred&(y==1)));fp=int(np.sum(pred&(y==0)));fn=int(np.sum(~pred&(y==1)));tn=int(np.sum(~pred&(y==0)))
 return dict(f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.,accuracy=(tp+tn)/len(y),auc=float(roc_auc_score(y,p)) if len(set(y))==2 else np.nan,precision=tp/(tp+fp) if tp+fp else 0.,recall=tp/(tp+fn) if tp+fn else 0.,confusion_TN_FP_FN_TP=[tn,fp,fn,tp],n=len(y))
point={}
for k in ['all','mass','calc']:
 ii=np.ones(len(y),bool) if k=='all' else kind==k;point[k]={'original':metrics(y[ii],bp[ii]),'weighted_bce':metrics(y[ii],cp[ii])}
 for a,rr in [('original','baseline'),('weighted_bce','candidate')]:
  g=r[rr]['fixed_0_44'] if k=='all' else r[rr]['by_type'][k]
  assert abs(point[k][a]['f1']-g['f1'])<1e-12 and abs(point[k][a]['auc']-g['auc'])<1e-12
rng=np.random.default_rng(42);sample={k:{a:{n:[] for n in names} for a in ['original','weighted_bce']} for k in ['all','mass','calc']}
for _ in range(1000):
 ii=np.concatenate([groups[p] for p in rng.choice(list(groups),len(groups),replace=True)])
 for k in sample:
  jj=ii if k=='all' else ii[kind[ii]==k]
  for a,p in [('original',bp),('weighted_bce',cp)]:
   m=metrics(y[jj],p[jj])
   for n in names:sample[k][a][n].append(m[n])
ci={}
for k in sample:
 ci[k]={a:{n:np.nanpercentile(v,[2.5,97.5]).tolist() for n,v in ss.items()} for a,ss in sample[k].items()};ci[k]['paired_delta']={n:np.nanpercentile(np.array(sample[k]['weighted_bce'][n])-sample[k]['original'][n],[2.5,97.5]).tolist() for n in names}
assert np.allclose(ci['all']['paired_delta']['f1'],r['patient_bootstrap']['f1_delta_95_percentile'])
changes={k:0 for k in ['original_correct_candidate_wrong','original_wrong_candidate_correct','disagreements']}
for yy,bb,cc in zip(y,bp>=.44,cp>=.44):
 changes['original_correct_candidate_wrong']+=int(bb==yy and cc!=yy);changes['original_wrong_candidate_correct']+=int(bb!=yy and cc==yy);changes['disagreements']+=int(bb!=cc)
out=dict(status='independently_recomputed_from_saved_private_probabilities',threshold=.44,replicates=1000,seed=42,patients=183,selection_bias_removed=False,points=point,patient_bootstrap_95=ci,paired_error_changes=changes,input_sha256={n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in ['baseline_predictions.json','candidate_predictions.json','comparison.json']},holdout_access=False)
(root/'independent_crop_audit.json').write_text(json.dumps(out,indent=2,allow_nan=False));print(json.dumps({'points':point['all'],'uncertainty':ci['all'],'changes':changes},indent=2))
