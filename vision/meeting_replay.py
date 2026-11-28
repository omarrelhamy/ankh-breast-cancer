"""Evaluate saved development proposals and score paired crop margins."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, precision_recall_curve, roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .tiling import iou


def metrics(y, score, threshold):
    tn, fp, fn, tp = map(int, confusion_matrix(y, np.asarray(score) >= threshold, labels=[0, 1]).ravel())
    return dict(n=tn+fp+fn+tp, tn=tn, fp=fp, fn=fn, tp=tp,
                f1=2*tp/max(1,2*tp+fp+fn), accuracy=(tn+tp)/max(1,tn+fp+fn+tp),
                recall=tp/max(1,tp+fn), precision=tp/max(1,tp+fp),
                specificity=tn/max(1,tn+fp),
                auc=float(roc_auc_score(y, score)) if len(set(y)) == 2 else None)


def proposals(row, confidence=.05):
    return [p for p in row['lesions'] if p['detection_confidence'] >= confidence]


def match(boxes, annotations):
    available = set(range(len(annotations)))
    mapping = {}
    for box in sorted(boxes,key=lambda x:-x['detection_confidence']):
        overlap = iou(np.array(box['bbox_xyxy']), annotations[['x1','y1','x2','y2']].to_numpy())
        eligible = [idx for idx in sorted(available) if overlap[idx] >= .5]
        if eligible:
            idx = max(eligible,key=lambda k:overlap[k])
            available.remove(idx)
            mapping[idx] = box
    return mapping


def tune_threshold_oof(scores, labels, groups):
    scores=np.asarray(scores)
    labels=np.asarray(labels)
    cv=StratifiedGroupKFold(5,shuffle=True,random_state=42)
    predicted=np.zeros(len(scores),dtype=int)
    thresholds=[]
    for fit,check in cv.split(scores,labels,groups):
        precision,recall,threshold=precision_recall_curve(labels[fit],scores[fit])
        f1=2*precision[:-1]*recall[:-1]/np.maximum(1e-12,precision[:-1]+recall[:-1])
        selected=float(threshold[np.argmax(f1)])
        predicted[check]=scores[check]>=selected
        thresholds.append(selected)
    return predicted,thresholds


def audit(cache, original, corrected, ensemble, detector):
    src = original[original.split.eq('val')].reset_index(drop=True)
    if not src.drop(columns='image_uid').equals(corrected.drop(columns='image_uid')):
        raise ValueError('Annotation mismatch')
    if len(src)!=405 or (original.groupby('patient_id').split.nunique()>1).any():
        raise ValueError('Invalid split')
    aliases = dict(zip(src.image_uid,corrected.image_uid))
    if {r['image_uid'] for r in cache} != set(aliases):
        raise ValueError('Invalid cache coverage')
    canonical = {}
    for row in cache:
        uid=aliases[row['image_uid']]
        if uid in canonical and canonical[uid]['lesions']!=row['lesions']:
            raise ValueError('Unequal alias predictions')
        canonical[uid]=row
    rows=[]; lesion_rows=[]; proposal_rows=[]; subtype={}; fn_causes={}; fp_causes={}; fp_boxes=0
    for uid, anns in corrected.groupby('image_uid',sort=True):
        row=canonical[uid]
        boxes=proposals(row)
        matches=match(boxes,anns)
        fp_boxes+=len(boxes)-len(matches)
        for rank,box in enumerate(boxes,1):
            x1,y1,x2,y2=box['bbox_xyxy']
            width=(x2-x1)/anns.W.iloc[0]
            height=(y2-y1)/anns.H.iloc[0]
            match_type=next((anns.iloc[i].abnormality_type for i,hit in matches.items() if box is hit),'unmatched')
            proposal_rows.append((anns.patient_id.iloc[0],int(match_type!='unmatched'),
                                  box['detection_confidence'],rank,np.log(max(width*height,1e-12)),
                                  np.log(max(width,1e-12)/max(height,1e-12)),match_type))
        top=sorted(boxes,key=lambda b:-b['malignancy_probability'])
        truth=int(anns.label.eq('malignant').any())
        maximum=top[0]['malignancy_probability'] if top else 0.
        malignant_matches=[matches[i] for i,(_,a) in enumerate(anns.iterrows()) if i in matches and a.label=='malignant']
        if truth and maximum<.36:
            cause='matched_malignant_below_threshold' if malignant_matches else ('no_retained_proposal' if not boxes else 'proposals_but_no_matched_malignant_lesion')
            fn_causes[cause]=fn_causes.get(cause,0)+1
        if not truth and maximum>=.36:
            cause='winning_box_matches_benign_lesion' if any(top[0] is b for b in matches.values()) else 'winning_box_unmatched'
            fp_causes[cause]=fp_causes.get(cause,0)+1
        second=top[1]['malignancy_probability'] if len(top)>1 else 0.
        strongest=max((p['detection_confidence'] for p in boxes),default=0.)
        product=max((p['malignancy_probability']*p['detection_confidence'] for p in boxes),default=0.)
        rows.append((uid,anns.patient_id.iloc[0],truth,maximum,second,strongest,product,len(boxes)))
        for i,(_,a) in enumerate(anns.iterrows()):
            coords=a[['x1','y1','x2','y2']].to_numpy(dtype=float)
            if not (0<=coords[0]<coords[2]<=a.W and 0<=coords[1]<coords[3]<=a.H):
                raise ValueError('Box outside source dimensions')
            best=max((float(iou(np.array(p['bbox_xyxy']),coords[None])[0]) for p in boxes),default=0.)
            bucket=subtype.setdefault(a.abnormality_type,dict(total=0,matched=0,no_proposals=0,iou_below_01=0,iou_01_to_05=0,matching_conflict=0))
            bucket['total']+=1
            key='matched' if i in matches else 'no_proposals' if not boxes else 'iou_below_01' if best<.1 else 'iou_01_to_05' if best<.5 else 'matching_conflict'
            bucket[key]+=1
            if i in matches:
                lesion_rows.append((a.abnormality_type,int(a.label=='malignant'),matches[i]['malignancy_probability']))
    expected_crops=pd.DataFrame(lesion_rows,columns=['type','truth','p'])
    if len(ensemble)!=405 or ensemble.patient_id.nunique()!=183 or len(canonical)!=348:
        raise ValueError('Unexpected cohort size')
    if abs(metrics(ensemble.truth,ensemble.b4,.44)['f1']-.726790450928382)>1e-10:
        raise ValueError('B4 baseline mismatch')
    frame=pd.DataFrame(rows,columns=['uid','patient','truth','maximum','second','confidence','product','count'])
    pipeline=metrics(frame.truth,frame.maximum,.36)
    if abs(pipeline['f1']-.645933014354067)>1e-10:
        raise ValueError('Baseline mismatch')
    def crossfit(x,y,groups):
        cv=StratifiedGroupKFold(5,shuffle=True,random_state=42)
        return cross_val_predict(make_pipeline(StandardScaler(),LogisticRegression(C=1,max_iter=500)),
                                 x,y,groups=groups,cv=cv,method='predict_proba')[:,1]
    # Fixed feature list and fixed .5 threshold. No full-development fit is scored.
    pooled=crossfit(frame[['maximum','second','confidence','product','count']],frame.truth,frame.patient)
    pooled=np.where(frame['count']>0,pooled,0.)
    e=ensemble
    fixed=.5*(e.b4+e.reference)
    blend=crossfit(e[['b4','reference']],e.truth,e.patient_id)
    fixed_call,fixed_thresholds=tune_threshold_oof(fixed,e.truth,e.patient_id)
    b4_call,b4_thresholds=tune_threshold_oof(e.b4,e.truth,e.patient_id)
    # Conservative proposal filter, limited to the original .05/top-10 cache.
    # Train on greedy localization labels and keep the original matching order.
    pr=pd.DataFrame(proposal_rows,columns=['patient','truth','confidence','rank','log_area','log_aspect','matched_type'])
    pr_scores=crossfit(pr.iloc[:,2:-1],pr.truth,pr.patient)
    mask=pr_scores>=.20
    retained_tp=int(pr.truth[mask].sum())
    retained_fp=int(mask.sum())-retained_tp
    dmatch=sum(v['matched'] for v in subtype.values())
    result=dict(pipeline=pipeline, calibrated_aggregation_oof=metrics(frame.truth,pooled,.5),
                detector=dict(tp=dmatch,fp=fp_boxes,fn=405-dmatch,f1=2*dmatch/(405+dmatch+fp_boxes),
                              precision=dmatch/(dmatch+fp_boxes),recall=dmatch/405,
                              historical_map50=detector['metrics/mAP50(B)'],iou=.5,confidence=.05),
                detector_filtered_oof=dict(tp=retained_tp,fp=retained_fp,fn=405-retained_tp,
                    f1=2*retained_tp/(405+retained_tp+retained_fp),
                    precision=retained_tp/max(1,retained_tp+retained_fp),recall=retained_tp/405,
                    cutoff=.20,retained_by_type={k:int(pr.loc[mask,'matched_type'].eq(k).sum()) for k in ['mass','calc']},matching='fixed original one-to-one assignments; conservative, no rematching'),
                detector_by_type=subtype,pipeline_fn_causes=fn_causes,pipeline_fp_causes=fp_causes,
                crops={}, selected_aggregation_threshold=.5,
                b4_fold_thresholds=b4_thresholds, ensemble_fold_thresholds=fixed_thresholds)
    lesions=expected_crops
    for kind in ['all','mass','calc']:
        m=np.ones(len(e),dtype=bool) if kind=='all' else e.lesion_type.eq(kind)
        q=lesions if kind=='all' else lesions[lesions.type.eq(kind)]
        def threshold_metrics(calls,score):
            result=metrics(e.truth[m],calls[m],.5)
            result['auc']=metrics(e.truth[m],score[m],.5)['auc']
            return result
        result['crops'][kind]=dict(b4_threshold_oof=threshold_metrics(b4_call,e.b4),
            ensemble_threshold_oof=threshold_metrics(fixed_call,fixed),b4=metrics(e.truth[m],e.b4[m],.44),
            resnet=metrics(e.truth[m],e.reference[m],.48),fixed=metrics(e.truth[m],fixed[m],.48),
            calibrated_oof=metrics(e.truth[m],blend[m],.5),matched_yolo_crops=metrics(q.truth,q.p,.44))
    frame['candidate']=pooled
    return result,frame,canonical


def ensemble_pipeline(frame, canonical, original, resnet):
    source={r['image_uid']:r for r in original}
    other={r['image_uid']:r for r in resnet}
    if set(source)!=set(other):
        raise ValueError('Unpaired ResNet cache')
    # Validate every alias, box and confidence before reading ResNet scores.
    for uid, row in source.items():
        a=[(p['bbox_xyxy'],p['detection_confidence']) for p in row['lesions']]
        b=[(p['bbox_xyxy'],p['detection_confidence']) for p in other[uid]['lesions']]
        if a!=b:
            raise ValueError('Different detector proposals in ResNet cache')
    scores=[]
    for uid in frame.uid:
        row=canonical[uid]
        pairs=zip(row['lesions'], other[row['image_uid']]['lesions'])
        scores.append(max(((a['malignancy_probability']+b['malignancy_probability'])/2
                           for a,b in pairs if a['detection_confidence']>=.05),default=0.))
    calls,thresholds=tune_threshold_oof(scores,frame.truth,frame.patient)
    candidate=metrics(frame.truth,calls,.5)
    candidate['auc']=float(roc_auc_score(frame.truth,scores))
    baseline=frame.maximum.to_numpy()>=.36
    truth=frame.truth.to_numpy()
    clusters=[np.flatnonzero(frame.patient.to_numpy()==p) for p in sorted(frame.patient.unique())]
    rng=np.random.default_rng(42)
    diffs=[]
    for _ in range(1000):
        ix=np.concatenate([clusters[j] for j in rng.integers(len(clusters),size=len(clusters))])
        def f1(pred):
            tp=int(np.sum(truth[ix] & pred[ix]))
            return 2*tp/max(1,int(np.sum(truth[ix])+np.sum(pred[ix])))
        diffs.append(f1(calls)-f1(baseline))
    return dict(fixed_036=metrics(frame.truth,scores,.36), grouped_oof=candidate,
                fold_thresholds=thresholds, f1_delta_ci95=np.percentile(diffs,[2.5,97.5]).tolist())


def pilot(canonical, corrected, fingerprints, raw, checkpoint, output):
    import torch
    from PIL import Image, ImageOps, ImageDraw
    from .common import load_gray, apply_clahe, pad_box
    from .cls_utils import build_model, eval_transform
    torch.set_num_threads(5)
    if hashlib.sha256(checkpoint.read_bytes()).hexdigest()!='7290e789d78455aece6928ce381e06ac5f2ee21551ca6158c6a7cb659f1859fa':
        raise ValueError('Original B4 checkpoint digest mismatch')
    model=build_model(pretrained=False)
    model.load_state_dict(torch.load(checkpoint,map_location='cpu',weights_only=True)['model'])
    model.eval()
    tf=eval_transform()
    tasks=[]; meta=[]; previews=[]; case_truth={}; case_indices={}
    for path in sorted(raw.glob('*.jpg')):
        uid=path.stem
        if hashlib.sha256(path.read_bytes()).hexdigest()!=fingerprints[uid]:
            raise ValueError('Original image digest mismatch')
        anns=corrected[corrected.image_uid.eq(uid)]
        gray=load_gray(path)
        if gray.shape!=(anns.H.iloc[0],anns.W.iloc[0]):
            raise ValueError('Original image shape mismatch')
        enh=apply_clahe(gray)
        boxes=proposals(canonical[uid])
        matches=match(boxes,anns)
        case_truth[uid]=int(anns.label.eq('malignant').any())
        case_indices[uid]={arm:[] for arm in ['yolo_10','yolo_00','yolo_25']}
        for proposal in boxes:
            for arm,margin in [('yolo_10',.10),('yolo_00',0),('yolo_25',.25)]:
                x1,y1,x2,y2=pad_box(proposal['bbox_xyxy'],gray.shape[1],gray.shape[0],pad=margin)
                case_indices[uid][arm].append(len(tasks))
                tasks.append(tf(Image.fromarray(enh[y1:y2,x1:x2]).convert('RGB')))
        for i,(_,a) in enumerate(anns.iterrows()):
            if i not in matches:
                continue
            annotation=list(a[['x1','y1','x2','y2']])
            proposal=matches[i]
            j=next(j for j,box in enumerate(boxes) if box is proposal)
            box=proposal['bbox_xyxy']
            x1,y1,x2,y2=pad_box(annotation,a.W,a.H,pad=.10)
            entries=[('ground_truth',len(tasks))]
            tasks.append(tf(Image.fromarray(enh[y1:y2,x1:x2]).convert('RGB')))
            entries.extend((arm,idx[j]) for arm,idx in case_indices[uid].items())
            for arm,index in entries:
                meta.append((uid,a.patient_id,a.abnormality_type,int(a.label=='malignant'),
                             arm,float(proposal['malignancy_probability']),index))
            if len(previews)<8:
                previews.append((uid,a.abnormality_type,ImageOps.contain(Image.fromarray(enh).convert('RGB'),(320,330)),gray.shape,annotation,box,entries))
    if not tasks:
        return None
    with torch.inference_mode():
        p=torch.cat([model(torch.stack(tasks[i:i+8])).sigmoid().flatten() for i in range(0,len(tasks),8)]).numpy()
    pairs=pd.DataFrame(meta,columns=['uid','patient','kind','truth','arm','archived','index']); pairs['score']=p[pairs['index']]
    pairs.to_csv(output/'private_margin_scores.csv',index=False)
    result=dict(images=len(list(raw.glob('*.jpg'))), matched_lesions=len(meta)//4, groups={})
    for label in ['all','mass','calc']:
        f=pairs if label=='all' else pairs[pairs.kind.eq(label)]
        if not f.empty:
            result['groups'][label]={k:metrics(x.truth,x.score,.44) for k,x in f.groupby('arm')}
    replay=pairs[pairs.arm.eq('yolo_10')]
    result['cached_probability_mae']=float((replay.score-replay.archived).abs().mean())
    result['same_48_image_pipeline']={}
    for arm in ['yolo_10','yolo_00','yolo_25']:
        scores=[max((float(p[i]) for i in case_indices[u][arm]),default=0.) for u in case_truth]
        result['same_48_image_pipeline'][arm]=metrics(list(case_truth.values()),scores,.36)
    # Select qualitative examples before viewing scores, using sorted matched records.
    sheet=Image.new('RGB',(1000,380*min(len(previews),4)), '#101620')
    draw=ImageDraw.Draw(sheet)
    for j,(_,kind,img,shape,gt,box,entries) in enumerate(previews[:4]):
        for k,(margin,score) in enumerate([(.10,p[entries[1][1]]),(0,p[entries[2][1]]),(.25,p[entries[3][1]])]):
            x=8+k*332;y=5+j*380
            image=img.copy(); d=ImageDraw.Draw(image); sx=img.width/shape[1];sy=img.height/shape[0]
            for bb,color in [(gt,'#56e1ab'),(box,'#ff9a54'),(pad_box(box,shape[1],shape[0],pad=margin),'#62abff')]:
                d.rectangle([bb[0]*sx,bb[1]*sy,bb[2]*sx,bb[3]*sy],outline=color,width=2)
            sheet.paste(image,(x,y+30))
            draw.text((x,y),f'{kind} | margin {margin:.0%} | B4 score {score:.3f}',fill='white')
    sheet.save(output/'Mammogram_Margin_Examples.png')
    return result


def main():
    parser=argparse.ArgumentParser()
    for name in ['cache','original','corrected','ensemble','detector','out']:
        parser.add_argument('--'+name,type=Path,required=True)
    for name in ['raw','fingerprints','checkpoint','resnet-cache']:
        parser.add_argument('--'+name,type=Path)
    a=parser.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    corrected=pd.read_csv(a.corrected)
    original_cache=json.loads(a.cache.read_text())
    result,frame,canonical=audit(original_cache,pd.read_csv(a.original),corrected,
                                pd.read_csv(a.ensemble),json.loads(a.detector.read_text()))
    if a.resnet_cache:
        result['ensemble_pipeline']=ensemble_pipeline(frame,canonical,original_cache,json.loads(a.resnet_cache.read_text()))
    if a.raw:
        fps={r['uid']:r['sha256'] for r in json.loads(a.fingerprints.read_text())['images']}
        result['paired_crop_margin_pilot']=pilot(canonical,corrected,fps,a.raw,a.checkpoint,a.out)
    (a.out/'meeting_metrics.json').write_text(json.dumps(result,indent=2))
    frame.to_csv(a.out/'private_case_scores.csv',index=False)


if __name__=='__main__':
    main()
