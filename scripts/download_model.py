import os
from pathlib import Path
from huggingface_hub import snapshot_download
root=Path(__file__).resolve().parents[1]
target=root/'models'/'NuosuBburma-OCR'
snapshot_download(repo_id=os.environ.get('MODEL_REPO','nanxidajun/NuosuBburma-OCR'), revision=os.environ.get('MODEL_REVISION','main'),local_dir=str(target))
if not (target/'config.json').is_file(): raise RuntimeError('模型缺少 config.json')
if not list(target.glob('*.safetensors')): raise RuntimeError('模型缺少权重')
