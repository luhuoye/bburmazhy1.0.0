import os
from pathlib import Path
from huggingface_hub import snapshot_download
root = Path(__file__).resolve().parents[1]
target = root / 'models' / 'NuosuBburma-OCR'
snapshot_download(repo_id=os.environ.get('MODEL_REPO','nanxidajun/NuosuBburma-OCR'),
                  revision=os.environ.get('MODEL_REVISION','main'), local_dir=str(target),
                  ignore_patterns=['.git/*', '.cache/*'])
if not (target / 'config.json').is_file() or not list(target.rglob('*.safetensors')):
    raise RuntimeError('Model config or weights missing')
# Local download bookkeeping is not required in the distribution.
import shutil
shutil.rmtree(target / '.cache', ignore_errors=True)
