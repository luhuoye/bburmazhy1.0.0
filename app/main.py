# -*- coding: utf-8 -*-
"""bburmazhy 1.0.0 —— 《彝汉大词典》彝文识别软件
入口：初始化高 DPI、字体、openssl 等运行时环境，随后启动主窗口。
"""
import os
import sys
import traceback

# ---- 打包后资源路径（PyInstaller onefile 解压到 sys._MEIPASS）----
from .paths import res_path, app_dir

os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
os.environ.setdefault("QT_AUTO_SCREEN_SCALE_FACTOR", "1")

from PySide6.QtCore import Qt, QCoreApplication
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication, QMessageBox

from .ui.main_window import MainWindow
from . import __version__, __appname__

APP_ID = "net.lugu.bburmazhy.1"

def install_fonts(app: QApplication):
    """内置字体注册：优先使用随包字体，保证彝文/中文正常显示"""
    family_cn, family_yi = None, None
    candidates = [
        ("NotoSansYi-Regular.ttf", "yi"),
        ("NotoSansSC-Regular.ttf", "cn"),
        ("wqy-microhei.ttc", "cn"),
        ("msyh.ttc", "cn"),
        ("simhei.ttf", "cn"),
    ]
    for fn, kind in candidates:
        p = res_path(os.path.join("assets", "fonts", fn))
        if not os.path.exists(p):
            continue
        fid = QFontDatabase.addApplicationFont(p)
        fams = QFontDatabase.applicationFontFamilies(fid)
        if not fams:
            continue
        if kind == "yi":
            family_yi = fams[0]
        else:
            family_cn = fams[0]
    # 全局默认字体
    f = QFont()
    pref = [x for x in (family_cn, "Microsoft YaHei", "WenQuanYi Micro Hei", "SimHei") if x]
    f.setFamilies(pref + [QFont().defaultFamily()])
    f.setPointSize(10)
    app.setFont(f)
    # 彝文专用字体（字符级回退）
    if family_yi:
        yf = QFont(family_yi)
        yf.setPointSizeF(f.pointSizeF() * 1.35)
        app.setFont(yf, "YiGlyph")
    return family_cn, family_yi

def main() -> int:
    QCoreApplication.setApplicationName(__appname__)
    QCoreApplication.setApplicationVersion(__version__)
    QCoreApplication.setOrganizationName("泸沽实验三班")
    QCoreApplication.setOrganizationDomain("lugu.lab")
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        except Exception:
            pass

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationDisplayName(f"{__appname__} {__version__}")

    from PySide6.QtGui import QIcon
    icon = QIcon(res_path(os.path.join("assets", "app.ico")))
    if not icon.isNull():
        app.setWindowIcon(icon)

    install_fonts(app)

    win = MainWindow()
    win.showMaximized()
    return app.exec()

def excepthook(etype, value, tb):
    msg = "".join(traceback.format_exception(etype, value, tb))
    sys.stderr.write(msg)
    try:
        QMessageBox.critical(None, "bburmazhy 运行错误",
                             f"发生未处理的异常：\n\n{value}\n\n详见 logs/error.log")
        os.makedirs(os.path.join(app_dir(), "logs"), exist_ok=True)
        with open(os.path.join(app_dir(), "logs", "error.log"), "a", encoding="utf-8") as f:
            f.write(msg + "\n" + "-" * 60 + "\n")
    except Exception:
        pass

if __name__ == "__main__":
    sys.excepthook = excepthook
    sys.exit(main())
