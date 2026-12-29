$ErrorActionPreference = 'Stop'
if (!(Test-Path 'data/dictionary/彝汉大词典.pdf')) {
    python scripts/extract_dictionary.py
    if ($LASTEXITCODE -ne 0) { throw '词典分卷解压失败' }
}
if (!(Test-Path 'models/NuosuBburma-OCR/config.json')) { throw '请先下载模型' }
python -m PyInstaller --noconfirm --clean --onedir --name bburmazhy --icon assets/app.ico --version-file assets/version_info.txt --add-data "assets;assets" --windowed `
 --add-data 'models;models' --add-data 'data;data' `
 --collect-data paddlex --collect-binaries paddle --copy-metadata paddlex --copy-metadata paddleocr `
 --hidden-import paddlex --hidden-import paddleocr --collect-all paddleformers `
 --collect-all paddle --collect-all pdfpainter --collect-all pdfsieve main.py
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed' }
