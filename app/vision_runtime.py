"""Load torchvision's native operators before its Python registration code.
Keep DLL directory handles alive for the lifetime of the process on Windows.
"""
import os
import sys
from pathlib import Path

_dll_handles = []

def load_vision():
    import torch
    if getattr(sys, 'frozen', False) and sys.platform == 'win32':
        root = Path(sys._MEIPASS)
        vision = root / 'torchvision'
        for directory in (root, root / 'torch' / 'lib', vision):
            if directory.is_dir() and hasattr(os, 'add_dll_directory'):
                _dll_handles.append(os.add_dll_directory(str(directory)))
        # torchvision's normal loader can silently swallow a DLL load error.
        # Load the actual extension explicitly so missing DLLs are reported.
        candidates = sorted(vision.glob('_C*.pyd')) + sorted(vision.glob('_C*.dll'))
        if not candidates:
            raise RuntimeError(f'缺少 torchvision 原生扩展：{vision}')
        try:
            torch.ops.load_library(str(candidates[0]))
        except Exception as exc:
            raise RuntimeError(f'无法加载内置视觉扩展 {candidates[0]}：{exc}') from exc
    import torchvision
    # Verify the operator exists, not just the Python package.
    if not torchvision.extension._has_ops():
        raise RuntimeError('torchvision 原生算子未加载')
    torch.ops.torchvision.nms
    return torch, torchvision
