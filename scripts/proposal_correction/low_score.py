"""Rerank low-confidence YOLO candidates with a train-only geometry and intensity model."""
from proposal_run import *
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from scipy.special import expit


@torch.inference_mode()
def main():
    torch.set_num_threads(2)
    cv2.setNumThreads(1)
    detector=YOLO('models/detector_best.pt')
    b4=build_model(pretrained=False).eval()
    ck=torch.load('models/classifier_best.pt',map_location='cpu',weights_only=True)
    b4.load_state_dict(ck['model'])
    tf=eval_transform(ck.get('img_size',380))
    for split in ['train','dev']:
        dev=pd.read_csv('dev.csv')
        cohort=pd.read_csv('manifest.csv').query("split=='train'") if split=='train' else dev
        assert set(cohort.split)==({'train'} if split=='train' else {'val'})
        if split=='train':
            assert set(cohort.patient_id).isdisjoint(dev.patient_id)
        with ZipFile(split+'.zip') as z:
            files=json.loads(z.read('native-training-fingerprints.json')) if split=='train' else json.loads(z.read('fingerprints.json'))['images']
            rows=[]
            for r in files:
                uid=r['uid']
                g=cohort.loc[cohort.image_uid==uid]
                if g.empty:
                    continue
                prefix='native-train' if split=='train' else 'raw/jpeg'
                raw=z.read(f"{prefix}/{uid}/{r['filename']}")
                assert hashlib.sha256(raw).hexdigest()==r['sha256']
                im=apply_clahe(cv2.imdecode(np.frombuffer(raw,np.uint8),0))
                h,w=im.shape
                boxes=detector.predict(to_3ch(im),conf=.0001,iou=.7,max_det=300,imgsz=1024,device='cpu',verbose=False)[0].boxes
                candidates=[]
                for b,c in zip(boxes.xyxy.numpy(),boxes.conf.numpy()):
                    if c>=.01:
                        continue
                    if np.any(b[2:] <= b[:2]):
                        continue
                    x,y,rgt,bot=pad_box(b,w,h)
                    patch=cv2.resize(im[y:bot,x:rgt],(32,32),interpolation=cv2.INTER_AREA)
                    bw,bh=b[2:]-b[:2]
                    f=[np.log(c),np.log(bw/w),np.log(bh/h),(y+bot)/(2*h),abs((x+rgt)/w-1),
                       patch.mean()/255,patch.std()/255,np.mean(patch<10)]
                    candidates.append((b,(x,y,rgt,bot),f))
                if not candidates:
                    continue
                if split=='train':
                    for b,p,f in candidates:
                        label=label_box(b,np.asarray(p),g)
                        if label!='ambiguous':
                            rows.append([*f,label!='background'])
                else:
                    idx=model.predict_proba([f for _,_,f in candidates])[:,1].argmax()
                    b,p,f=candidates[idx]
                    x,y,rgt,bot=p
                    t=tf(Image.fromarray(im[y:bot,x:rgt]).convert('RGB')).unsqueeze(0)
                    original=torch.sigmoid(b4(t)).item()
                    rows.append(dict(uid=uid,score=original,quality=model.predict_proba([f])[0,1],
                                     bbox=b.tolist(),matched=label_box(b,np.array(p),g)))
            if split=='train':
                a=np.asarray(rows)
                model=make_pipeline(StandardScaler(),LogisticRegression(C=.1,class_weight='balanced',max_iter=1000))
                model.fit(a[:,:-1],a[:,-1])
                scaler,lr=model.steps[0][1],model.steps[1][1]
                np.savez('low_ranker.npz',mean=scaler.mean_,scale=scaler.scale_,coef=lr.coef_,intercept=lr.intercept_)
                print('training proposals',len(a),'matched',a[:,-1].sum(),flush=True)
            else:
                pd.DataFrame(rows).to_csv('low_candidates.csv',index=False)


def compare():
    cases=pd.read_csv('case_results.csv').set_index('image_uid')
    prop=pd.read_csv('low_candidates.csv').set_index('uid')
    rescue=(prop.score*prop.quality).reindex(cases.index).fillna(0)
    cases['rescue_score']=rescue
    for fold in cases.fold.unique():
        fit=cases[cases.fold!=fold]
        # Preserve fit-fold specificity; allow at most the ranker's extra top-one candidate.
        negatives=fit.index[~fit.truth & ~fit.baseline]
        cutoff=rescue.loc[negatives].max()
        idx=cases.fold==fold
        cases.loc[idx,'call']=(cases.loc[idx,'baseline'] | (rescue[idx]>cutoff)).astype(int)
    cases.to_csv('low_cases.csv')
    print('rescue',confusion_matrix(cases.truth,cases.call).tolist(),f1_score(cases.truth,cases.call))


if __name__=='__main__':
    main()
