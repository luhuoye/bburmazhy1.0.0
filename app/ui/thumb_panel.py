# -*- coding: utf-8 -*-
"""左侧缩略图栏
· 单击缩略图 -> 中间显示该页大图
· 右键缩略图 -> 显示该页内出现的文字清单与数量（按频率/阅读顺序）
"""
from typing import List, Dict, Optional

from PySide6.QtCore import Qt, Signal, QSize, QThread
from PySide6.QtGui import QPixmap, QIcon, QFont, QAction
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QListWidget, QListWidgetItem,
                               QLabel, QMenu, QHBoxLayout, QPushButton, QSizePolicy,
                               QProgressDialog, QApplication)

from ..core.document import Document, ThumbLoader

THUMB_W = 148

class ThumbItem(QListWidgetItem):
    def __init__(self, idx: int, label: str):
        super().__init__(label)
        self.page_index = idx
        self.setSizeHint(QSize(THUMB_W + 24, THUMB_W * 1.42))
        self.setTextAlignment(Qt.AlignCenter)
        f = QFont(); f.setPointSize(9)
        self.setFont(f)

class ThumbPanel(QWidget):
    page_activated = Signal(int)          # 请求显示某页
    page_remove_requested = Signal(int)

    def __init__(self, doc: Document, parent=None):
        super().__init__(parent)
        self.doc = doc
        self._loader: Optional[ThumbLoader] = None
        self._counts: Dict[int, Dict[str, int]] = {}   # page -> {char: n}

        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(6)

        head = QHBoxLayout()
        self.title = QLabel("缩略图")
        self.title.setStyleSheet("font-weight:600;color:#c9c9d1;")
        self.btn_reload = QPushButton("重扫")
        self.btn_reload.setToolTip("重新生成全部缩略图")
        self.btn_reload.setMaximumWidth(48)
        self.btn_reload.clicked.connect(self.reload_all)
        head.addWidget(self.title)
        head.addStretch(1)
        head.addWidget(self.btn_reload)
        lay.addLayout(head)

        self.list = QListWidget()
        self.list.setIconSize(QSize(THUMB_W, int(THUMB_W * 1.3)))
        self.list.setViewMode(QListWidget.IconMode)
        self.list.setMovement(QListWidget.Static)
        self.list.setResizeMode(QListWidget.Adjust)
        self.list.setFlow(QListWidget.TopToBottom)
        self.list.setWrapping(False)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setSpacing(6)
        self.list.itemClicked.connect(self._on_click)
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._on_menu)
        self.list.setStyleSheet(
            "QListWidget{background:#16171d;border:1px solid #2c2e38;border-radius:6px;}"
            "QListWidget::item{color:#a9abb8;border-radius:4px;padding:2px;}"
            "QListWidget::item:selected{background:#00d3a7;color:#0b0c10;}"
            "QListWidget::item:hover{background:#24262f;}")
        lay.addWidget(self.list, 1)

        self.info = QLabel("共 0 页")
        self.info.setStyleSheet("color:#7f8291;font-size:11px;")
        lay.addWidget(self.info)

    # ---------- 数据 ----------
    def set_counts(self, page: int, counts: Dict[str, int]):
        self._counts[page] = counts
        self._refresh_badge(page)

    def _refresh_badge(self, page: int):
        it = self.list.item(page)
        if not isinstance(it, ThumbItem):
            return
        n = sum(self._counts.get(page, {}).values())
        base = self.doc.pages[page].label.split(" · ")[-1] if page < len(self.doc.pages) else str(page + 1)
        it.setText(f"{base}\n已标 {n} 字" if n else base)

    def rebuild(self):
        self.list.clear()
        self._loader_stop()
        for i, p in enumerate(self.doc.pages):
            self.list.addItem(ThumbItem(i, p.label))
            self._refresh_badge(i)
        self.info.setText(f"共 {len(self.doc.pages)} 页")
        self.start_loading()

    def start_loading(self):
        idxs = [i for i in range(self.list.count())]
        self._loader = ThumbLoader(self.doc, idxs, THUMB_W * 2, self)
        self._loader.one.connect(self._set_thumb)
        self._loader.finished.connect(self._load_done)
        self._loader.start()

    def _loader_stop(self):
        if self._loader and self._loader.isRunning():
            self._loader.stop()
            self._loader.wait(1500)
        self._loader = None

    def reload_all(self):
        for p in self.doc.pages:
            p.thumb = None
        self.rebuild()

    def _set_thumb(self, i: int, pm):
        it = self.list.item(i)
        if isinstance(it, ThumbItem) and pm and not pm.isNull():
            it.setIcon(QIcon(pm))

    def _load_done(self):
        self._loader = None

    # ---------- 交互 ----------
    def _on_click(self, it):
        if isinstance(it, ThumbItem):
            self.page_activated.emit(it.page_index)

    def _on_menu(self, pos):
        it = self.list.itemAt(pos)
        if not isinstance(it, ThumbItem):
            return
        page = it.page_index
        counts = self._counts.get(page, {})
        chars = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu{background:#1b1c23;color:#e6e6ea;border:1px solid #34363f;}"
            "QMenu::item:selected{background:#00d3a7;color:#0b0c10;}"
            "QMenu::separator{background:#34363f;height:1px;}")
        total = sum(counts.values())
        head = menu.addAction(f"第 {page + 1} 页　共 {total} 个标注字　{total and len(counts) or 0} 种")
        head.setEnabled(False)
        menu.addSeparator()
        if chars:
            # 文字云式的紧凑列表（每行：字 ×次数）
            lines = [f"{ch} ×{n}" for ch, n in chars]
            # 分块显示，避免菜单过长
            for k in range(0, len(lines), 12):
                blk = "　".join(lines[k:k + 12])
                act = menu.addAction(blk)
                act.setEnabled(False)
            menu.addSeparator()
            copy = menu.addAction("复制该页文字（按阅读顺序）")
            copy.triggered.connect(lambda: self._copy_page(page))
            copy_all = menu.addAction("复制统计（字 + 次数）")
            copy_all.triggered.connect(lambda: self._copy_stat(page))
        else:
            act = menu.addAction("（本页还没有标注文字）")
            act.setEnabled(False)
        menu.addSeparator()
        jump = menu.addAction("打开这一页")
        jump.triggered.connect(lambda: self.page_activated.emit(page))
        menu.exec(self.list.mapToGlobal(pos))

    def _copy_page(self, page: int):
        from ..core import annotations as A  # noqa
        # 由主窗口注入的 store 通过属性获取
        store = getattr(self, "_store", None)
        if store is None:
            return
        txt = "".join(store.chars_on_page(page))
        QApplication.clipboard().setText(txt)

    def _copy_stat(self, page: int):
        counts = self._counts.get(page, {})
        txt = "\n".join(f"{ch}\t{n}" for ch, n in
                        sorted(counts.items(), key=lambda kv: -kv[1]))
        QApplication.clipboard().setText(txt)

    def bind_store(self, store):
        self._store = store
