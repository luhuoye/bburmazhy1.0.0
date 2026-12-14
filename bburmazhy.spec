# -*- coding: utf-8 -*-
# PyInstaller:  pyinstaller bburmazhy.spec
# 依赖全部内置：PySide6 / PyMuPDF 会被打进 exe（onefile），目标机无需安装 Python
import os
from PyInstaller.utils.hooks import collect_data_files

block_cipher = None
datas = [('app/data', 'app/data'), ('assets', 'assets')]
for pkg in ('PySide6',):
    try:
        datas += collect_data_files(pkg)
    except Exception:
        pass

a = Analysis(
    ['run.py'],
    pathex=[os.getcwd()],
    binaries=[],
    datas=datas,
    hiddenimports=['pymupdf', 'fitz', 'PySide6.QtSvg', 'PySide6.QtPrintSupport'],
    hookspath=[], runtime_hooks=[], excludes=['tkinter', 'numpy', 'matplotlib', 'scipy'],
    win_no_prefer_redirects=False, win_private_assemblies=False,
    cipher=block_cipher, noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)
exe = EXE(
    pyz, a.scripts, a.binaries, a.zipfiles, a.datas, [],
    name='bburmazhy',
    debug=False, bootloader_ignore_signals=False, strip=False, upx=False,
    upx_exclude=[], runtime_tmpdir=None,
    console=False, disable_windowed_traceback=False, target_arch=None,
    codesign_identity=None, entitlements_file=None,
    icon=os.path.join('assets', 'app.ico'),
    version='version_info.rc',
)
