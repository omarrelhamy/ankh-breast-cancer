"""Restore the published head-only trial and extend it by one saved epoch."""
import argparse
import hashlib
import zipfile
from pathlib import Path

import pandas as pd
import torch
import yaml
from ultralytics.models.yolo.detect import DetectionTrainer

ARCHIVE_SHA = 'd31a66f8bb5b52cd3c2025093d409c062fdd2f1abb54006737db8d17f3b2edb6'
SOURCE_SHA = 'e365741e399626aabcc13b79e8f3f8c29322c0d6d2b5daf7f6478c9c5aa74388'


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def pilot_ids(dev):
    patients = dev.groupby('image_uid').agg(
        kind=('abnormality_type', lambda s: '+'.join(sorted(set(s)))),
        truth=('label', lambda s: int('malignant' in set(s))),
        patient=('patient_id', 'first')).reset_index()
    patients = patients.sample(frac=1, random_state=2911).drop_duplicates('patient')
    return list(patients[patients.kind.isin(['mass', 'calc'])].groupby(['kind','truth']).head(12).image_uid)


class SavedEpochTrainer(DetectionTrainer):
    def validate(self):
        return {}, None

    def final_eval(self):
        # Keep the optimizer state. Independent evaluation runs after checkpointing.
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('archive', 'checkpoint', 'manifest', 'out'):
        parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    if sha(args.archive) != ARCHIVE_SHA or sha(args.checkpoint) != SOURCE_SHA:
        raise ValueError('Unexpected archive or parent checkpoint hash')
    torch.set_num_threads(4)
    corrected = pd.read_csv(args.manifest)
    if len(corrected) != 405 or set(corrected.split) != {'val'} or corrected.image_uid.nunique() != 348:
        raise ValueError('Expected the corrected development manifest')
    val_ids = pilot_ids(corrected)
    with zipfile.ZipFile(args.archive) as z:
        manifest = pd.read_csv(z.open('manifest.csv'))
        train = manifest[manifest.split.eq('train')].copy()
        if set(train.patient_id) & set(corrected.patient_id):
            raise ValueError('Train/development overlap')
        train['area'] = (train.x2-train.x1)*(train.y2-train.y1)/(train.W*train.H)
        calc = train[train.abnormality_type.eq('calc')].sort_values('area').drop_duplicates('patient_id')
        calc = calc.head(len(calc)//2).sample(n=24, random_state=42)
        mass = train[train.abnormality_type.eq('mass') & ~train.patient_id.isin(calc.patient_id)]
        mass = mass.drop_duplicates('patient_id').sample(n=16, random_state=42)
        for split, uids in [('train', list(calc.image_uid)+list(mass.image_uid)), ('val', val_ids)]:
            for uid in uids:
                for directory, extension in [('images','jpg'),('labels','txt')]:
                    name = f'detector/{directory}/{split}/{uid}.{extension}'
                    z.extract(name, out)
    data = out/'detector.yaml'
    data.write_text(yaml.safe_dump(dict(path=str(out/'detector'), train='images/train', val='images/val',
                                        names={0:'lesion'})))
    checkpoint = torch.load(args.checkpoint, map_location='cpu', weights_only=False)
    if checkpoint['epoch'] != 0 or checkpoint['optimizer'] is None or checkpoint['ema'] is None:
        raise ValueError('Expected a resumable epoch-one checkpoint')
    staged = out/'resume_input.pt'
    checkpoint['train_args'].update(epochs=2, data=str(data), project=str(out),
                                    save_dir=str(out/'epoch2'), name='epoch2')
    torch.save(checkpoint, staged)
    del checkpoint
    SavedEpochTrainer(overrides=dict(model=str(staged), resume=str(staged), data=str(data),
        save_dir=str(out/'epoch2'), device=0 if torch.cuda.is_available() else 'cpu')).train()
    output = out/'epoch2/weights/last.pt'
    final = torch.load(output, map_location='cpu', weights_only=False)
    if final['epoch'] != 1 or final['optimizer'] is None:
        raise RuntimeError('Continuation did not complete epoch two')
    print('RESUMED_EPOCH_2', sha(output), 'updates', final['updates'], flush=True)


if __name__ == '__main__':
    main()
