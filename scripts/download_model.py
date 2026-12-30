import os, shutil
from pathlib import Path
from huggingface_hub import snapshot_download
root=Path(__file__).resolve().parents[1]
target=root/'models'/'Qwen2.5-VL-3B-Instruct'
snapshot_download(repo_id='Qwen/Qwen2.5-VL-3B-Instruct', local_dir=str(target), ignore_patterns=['*.bin','*.pt','*.pth','*.onnx','.cache/*'])
if not (target/'config.json').is_file() or not list(target.glob('*.safetensors')):
    raise RuntimeError('Model config or weights missing')
shutil.rmtree(target/'.cache',ignore_errors=True)
