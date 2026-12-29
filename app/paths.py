import sys
from pathlib import Path

def get_resource_path(relative):
    root = Path(sys._MEIPASS) if getattr(sys, 'frozen', False) else Path(__file__).resolve().parents[1]
    return root / relative

def data_dir():
    import os
    p = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'YihanDictOCR'
    p.mkdir(parents=True, exist_ok=True)
    return p
