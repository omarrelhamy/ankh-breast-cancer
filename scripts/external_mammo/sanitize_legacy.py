"""Read and rebuild the hash-pinned HD00 YOLOv5 model in isolation."""
import hashlib
import importlib
import json
from pathlib import Path

import torch
from models.yolo import DetectionModel
from sanitize import ALLOWED, deny_network_and_exec

EXPECTED='1c5e78dd23e1e06cccf0fabb6ab48ac88838efb92c46ae43378a5896092797bb'
path=Path('weights/hd00.pt')
if hashlib.file_digest(path.open('rb'),'sha256').hexdigest()!=EXPECTED:
    raise ValueError('Unexpected HD00 digest')
torch.set_num_threads(2)
deny_network_and_exec()
scope={**ALLOWED,'models.common':'C3 Conv Bottleneck Concat SPPF','models.yolo':'DetectionModel Detect'}
permitted={f'{mod}.{n}':getattr(importlib.import_module(mod),n) for mod,names in scope.items() for n in names.split()}
names=torch.serialization.get_unsafe_globals_in_checkpoint(path)
unknown=set(names)-permitted.keys()
if unknown:
    raise ValueError(f'Unexpected legacy model pickle classes: {unknown}')
with torch.serialization.safe_globals([permitted[n] for n in names]):
    ckpt=torch.load(path,weights_only=True,map_location='cpu')
original=ckpt.get('ema') or ckpt['model']
net=DetectionModel('/experiment/legacy/models/yolov5m.yaml',ch=3,nc=1)
state={k:v.detach().float().clone() for k,v in original.state_dict().items()}
net.load_state_dict(state,strict=True)
meta={'sha256':EXPECTED,'classes':original.names,'architecture':'YOLOv5m',
      'train_arguments_present':bool(ckpt.get('train_args') or ckpt.get('opt'))}
print(json.dumps(meta),flush=True)
torch.save(state,Path('clean')/'hd00.pth')
(Path('clean')/'hd00.json').write_text(json.dumps(meta,indent=2)+'\n')
