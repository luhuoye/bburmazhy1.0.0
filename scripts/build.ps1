$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$env:PYTHONUTF8 = '1'
if (!(Test-Path 'models/NuosuBburma-OCR/config.json')) { throw 'Model missing: run scripts/download_model.py first' }
# Dictionary may be added after installation; partial volumes must not be silently ignored.
python scripts/extract_dictionary.py
if ($LASTEXITCODE -ne 0) { throw 'Dictionary extraction failed' }
$opts = @('--noconfirm','--clean','--onedir','--name','bburmazhy','--windowed',
 '--icon','assets/app.ico','--version-file','assets/version_info.txt',
 '--add-data','assets;assets','--add-data','models;models','--add-data','data;data',
 '--collect-all','paddleformers','--collect-all','paddle',
 '--collect-all','pdfpainter','--collect-all','pdfsieve',
 '--copy-metadata','paddleformers','--copy-metadata','paddlepaddle',
 '--hidden-import','paddle','main.py')
python -m PyInstaller @opts
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed' }
if (!(Test-Path 'dist/bburmazhy/bburmazhy.exe')) { throw 'EXE missing' }
