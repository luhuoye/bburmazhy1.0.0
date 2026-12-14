# -*- coding: utf-8 -*-
# PyInstaller:  pyinstaller bburmazhy.spec
# 依赖全部内置：PySide6 / PyMuPDF 会被打进 exe（onefile），目标机无需安装 Python
import os

block_cipher = None

# 图标、彝文字表数据、界面字体一起打进 exe
datas = [
    ('app/data', 'app/data'),
    ('assets', 'assets'),
]

# 软件只用到了 Qt Widgets / Gui / Core，其余插件一并排除：
# 体积更小，也避免打包时去找 MIMAPI64.dll、Qt6WebViewQuick.dll 这类缺失依赖
qt_plugin_excludes = [
    'PySide6.QtQml', 'PySide6.QtQuick', 'PySide6.QtQuick3D', 'PySide6.QtQmlMeta',
    'PySide6.QtQmlModels', 'PySide6.QtQmlWorkerScript', 'PySide6.QtShaderTools',
    'PySide6.QtMultimedia', 'PySide6.QtMultimediaWidgets', 'PySide6.QtWebEngineCore',
    'PySide6.QtWebEngineWidgets', 'PySide6.QtWebView', 'PySide6.QtWebChannel',
    'PySide6.Qt3DCore', 'PySide6.Qt3DRender', 'PySide6.QtBluetooth', 'PySide6.QtNfc',
    'PySide6.QtPositioning', 'PySide6.QtLocation', 'PySide6.QtSensors',
    'PySide6.QtSerialPort', 'PySide6.QtSerialBus', 'PySide6.QtSql',
    'PySide6.QtTest', 'PySide6.QtDesigner', 'PySide6.QtHelp', 'PySide6.QtPdf',
    'PySide6.QtPdfWidgets', 'PySide6.QtCharts', 'PySide6.QtDataVisualization',
    'PySide6.QtGraphs', 'PySide6.QtTextToSpeech', 'PySide6.QtSpatialAudio',
    'PySide6.QtHttpServer', 'PySide6.QtOpcUa', 'PySide6.QtRemoteObjects',
    'PySide6.QtScxml', 'PySide6.QtStateMachine', 'PySide6.QtUiTools',
    'PySide6.QtWebSockets', 'PySide6.QtNetworkAuth', 'PySide6.QtConcurrent',
]

a = Analysis(
    ['run.py'],
    pathex=[os.getcwd()],
    binaries=[],
    datas=datas,
    hiddenimports=['pymupdf', 'fitz', 'PySide6.QtSvg', 'PySide6.QtPrintSupport'],
    hookspath=[], runtime_hooks=[],
    excludes=['tkinter', 'numpy', 'matplotlib', 'scipy', 'pandas',
              'PySide6.Addons', 'onnxruntime', 'torch'] + qt_plugin_excludes,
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
