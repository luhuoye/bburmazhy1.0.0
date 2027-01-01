$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$env:PYTHONUTF8 = '1'
if (!(Test-Path 'models/Qwen2.5-VL-3B-Instruct/config.json')) { throw 'Model missing: run scripts/download_model.py first' }
# Dictionary may be added after installation; partial volumes must not be silently ignored.
python scripts/extract_dictionary.py
if ($LASTEXITCODE -ne 0) { throw 'Dictionary extraction failed' }
$opts = @('--noconfirm','--clean','--onedir','--name','bburmazhy','--windowed',
 '--icon','assets/app.ico','--version-file','assets/version_info.txt',
 '--add-data','assets;assets','--add-data','models;models','--add-data','data;data',
 '--collect-binaries','torchvision','--collect-all','transformers','--collect-all','torch','--collect-all','torchvision','--collect-all','accelerate',
 '--collect-all','pdfpainter','--collect-all','pdfsieve',
 '--copy-metadata','transformers','--copy-metadata','torch','--copy-metadata','torchvision',
 '--hidden-import','transformers.models.qwen2_5_vl.modeling_qwen2_5_vl','main.py')
python -m PyInstaller @opts
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed' }
if (!(Test-Path 'dist/bburmazhy/bburmazhy.exe')) { throw 'EXE missing' }

# Test the frozen executable, not only the build environment.
$p = Start-Process -FilePath 'dist/bburmazhy/bburmazhy.exe' -ArgumentList '--vision-self-test' -Wait -PassThru
if ($p.ExitCode -ne 0) { throw 'Frozen vision self-test failed; see build/vision-self-test.txt' }
