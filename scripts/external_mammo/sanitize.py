"""Convert the hash-pinned Digital Eye release files to plain tensor state."""
import ctypes
import errno
import hashlib
import importlib
import json
from pathlib import Path

import torch
from ultralytics import YOLO

MODELS = {
    'yolo8_s': ('a53501de377e37b878bbd92594b577ebb48e9356007552c61dfa544adfd03b2f', 'yolov8s.yaml'),
    'yolo11_s': ('4d4ff958accc0c165a51cd6a5fd39962cefb05dca15c7302e81d790d60cfe758', 'yolo11s.yaml'),
    'yolo11_m': ('f67ef4e01f90c159d995653064e756a466fa6302f727772d3b9774f19824960a', 'yolo11m.yaml'),
}
ALLOWED = {
    'torch.nn.modules.pooling': 'MaxPool2d',
    'torch.nn.modules.upsampling': 'Upsample',
    'torch.nn.modules.activation': 'SiLU',
    'torch.nn.modules.batchnorm': 'BatchNorm2d',
    'torch.nn.modules.container': 'ModuleList Sequential',
    'torch.nn.modules.conv': 'Conv2d',
    'torch.nn.modules.linear': 'Identity',
    'ultralytics.nn.tasks': 'DetectionModel',
    'ultralytics.nn.modules.head': 'Detect',
    'ultralytics.nn.modules.conv': 'Concat Conv DWConv',
    'ultralytics.nn.modules.block': 'Attention Bottleneck C2f C2PSA C3k C3k2 DFL PSABlock SPPF',
}


def deny_network_and_exec():
    lib = ctypes.CDLL('libseccomp.so.2')
    lib.seccomp_init.argtypes = [ctypes.c_uint32]
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    lib.seccomp_load.argtypes = [ctypes.c_void_p]
    ctx = lib.seccomp_init(0x7fff0000)
    if not ctx:
        raise RuntimeError('Could not initialize syscall filter')
    for call in ('socket', 'socketpair', 'execve', 'execveat', 'ptrace'):
        code = lib.seccomp_syscall_resolve_name(call.encode())
        if code < 0 or lib.seccomp_rule_add(ctx, 0x00050000 | errno.EPERM, code, 0):
            raise RuntimeError('Could not add syscall filter rule')
    if lib.seccomp_load(ctx):
        raise RuntimeError('Could not enforce syscall filter')
    import socket
    try:
        socket.socket()
    except PermissionError:
        return
    raise RuntimeError('Network isolation test failed')


def main():
    torch.set_num_threads(2)
    deny_network_and_exec()
    permitted = {f'{module}.{name}': getattr(importlib.import_module(module), name)
                 for module, names in ALLOWED.items() for name in names.split()}
    for stem, (expected, trusted_arch) in MODELS.items():
        path = Path('weights') / (stem+'.pt')
        with path.open('rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != expected:
                raise ValueError(f'Publisher hash mismatch: {stem}')
        globals_seen = torch.serialization.get_unsafe_globals_in_checkpoint(path)
        unknown = set(globals_seen) - permitted.keys()
        if unknown:
            raise ValueError(f'Unapproved pickle globals: {unknown}')
        with torch.serialization.safe_globals([permitted[key] for key in globals_seen]):
            check = torch.load(path, weights_only=True, map_location='cpu')
        original = check.get('ema') or check['model']
        # Rebuild with local package YAML and copy only tensors. Never run the deserialized model.
        from ultralytics.nn.tasks import DetectionModel, yaml_model_load
        rebuilt = DetectionModel(yaml_model_load(trusted_arch), ch=3, nc=2, verbose=False)
        tensors = {key: value.detach().float().clone() for key, value in original.state_dict().items()}
        rebuilt.load_state_dict(tensors, strict=True)
        args = check.get('train_args') or {}
        meta = {'name': stem, 'sha256': expected, 'architecture': trusted_arch,
                'checkpoint_classes': {str(k):str(v) for k,v in original.names.items()},
                'train_args': {k:args.get(k) for k in ('imgsz','data','task','epochs','rect','scale','degrees','fliplr')},
                'publisher_version': check.get('version'), 'pickle_globals': sorted(globals_seen)}
        torch.save(tensors, Path('clean')/(stem+'.pth'))
        (Path('clean')/(stem+'.json')).write_text(json.dumps(meta, indent=2)+'\n')
        print(json.dumps(meta), flush=True)


if __name__ == '__main__':
    main()
