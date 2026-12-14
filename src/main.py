from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from ui.main_window import MainWindow


def _resolve_icon_path() -> Path | None:
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    else:
        base = Path(__file__).resolve().parent.parent
    png_path = base / "icon.png"
    return png_path if png_path.exists() else None


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("bburmazhy")
    app.setApplicationVersion("1.0.0")
    app.setFont(QFont("Microsoft YaHei UI", 10))

    win = MainWindow(icon_path=_resolve_icon_path())
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
