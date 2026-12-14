# -*- coding: utf-8 -*-
"""标注对话框：为框选区域指定彝文字符
多种检索方式（可混用，自动识别）：
  · 直接输入/粘贴彝文字     ꆈ
  · Unicode 码点            U+A188 / 0xA188 / A188 / 41352
  · 凉山规范拼音            nuo / nyip / bb / mg …
  · Unicode 字符名片段      NUO
  · 声母 + 韵母 + 声调筛选  下拉框
  · 最近使用 / 本词典已出现字符
结果以大字网格展示，单击即选中，回车确认。
"""
from typing import List, Optional

from PySide6.QtCore import Qt, QTimer, Signal, QSize, QEvent
from PySide6.QtGui import QFont, QColor, QBrush, QPen, QKeyEvent
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLineEdit,
                               QListWidget, QListWidgetItem, QLabel, QPushButton,
                               QComboBox, QGroupBox, QFormLayout, QStyle,
                               QAbstractItemView, QApplication)
from PySide6.QtGui import QShortcut

from ..core.yitable import YiChar, get_table

STYLE = """
QDialog{background:#1e1f26;color:#e8e8ea;}
QLabel{color:#c9c9d1;}
QLineEdit{background:#12131a;color:#f0f0f2;border:1px solid #3a3b45;
          border-radius:6px;padding:6px 8px;font-size:14px;}
QLineEdit:focus{border-color:#00d3a7;}
QListWidget{background:#12131a;border:1px solid #3a3b45;border-radius:6px;}
QListWidget::item{color:#e8e8ea;border-radius:4px;margin:1px;}
QListWidget::item:selected{background:#00d3a7;color:#0b0c10;}
QListWidget::item:hover{background:#2a2c37;}
QPushButton{background:#2a2c37;color:#e8e8ea;border:1px solid #3f414d;
            border-radius:6px;padding:6px 12px;}
QPushButton:hover{background:#34374a;}
QPushButton:default{background:#00d3a7;color:#0b0c10;border-color:#00d3a7;font-weight:600;}
QComboBox{background:#12131a;color:#e8e8ea;border:1px solid #3a3b45;border-radius:6px;padding:4px;}
QGroupBox{color:#9ea0ad;border:1px solid #34363f;border-radius:8px;margin-top:8px;}
QGroupBox::title{subcontrol-origin:margin;left:10px;padding:0 4px;}
"""

class _CharItem(QListWidgetItem):
    def __init__(self, c: YiChar, extra: str = ""):
        super().__init__(f"{c.char}   {c.syllable:<8} {c.code}   {extra}")
        self.yi = c
        f = QFont("YiGlyph")
        if f.family() not in QFont().families():
            f = QFont()
        f.setPointSize(20)
        self.setFont(f)
        self.setSizeHint(self.sizeHint().expandedTo(QSize(10, 42)))

class AnnotateDialog(QDialog):
    accepted_char = Signal(str, str)

    def __init__(self, parent=None, current: str = "", note: str = "",
                 recent: Optional[List[str]] = None,
                 page_chars: Optional[List[str]] = None,
                 rect_info: str = ""):
        super().__init__(parent)
        self.setWindowTitle("标注彝文 · bburmazhy")
        self.setMinimumSize(560, 560)
        self.setStyleSheet(STYLE)
        self.setWindowModality(Qt.ApplicationModal)
        self.table = get_table()
        self.result: Optional[YiChar] = None
        self._loop_guard = False
        self._recent = recent or []
        self._page_chars = page_chars or []

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)

        if rect_info:
            tip = QLabel(f"当前选区：{rect_info}")
            tip.setStyleSheet("color:#7f8291;font-size:12px;")
            root.addWidget(tip)

        # ---- 搜索输入 ----
        self.edit = QLineEdit()
        self.edit.setPlaceholderText(
            "输入彝文 / Unicode(U+A188、0xA188、A188、41352) / 拼音(nuo、nyip、bb) / 名称片段…")
        self.edit.textChanged.connect(lambda _: self._debounce())
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._search)
        root.addWidget(self.edit)

        # ---- 声母 / 韵母 / 声调 ----
        fb = QGroupBox("声母 · 韵母 · 声调 筛选")
        fl = QFormLayout(fb)
        fl.setContentsMargins(10, 6, 10, 8)
        self.cb_ini = QComboBox(); self.cb_ini.setEditable(False)
        self.cb_fin = QComboBox(); self.cb_fin.setEditable(False)
        self.cb_tone = QComboBox()
        self.cb_ini.addItem("（全部声母）", "")
        for i in self.table.initials():
            self.cb_ini.addItem(i, i)
        self.cb_fin.addItem("（全部韵母）", "")
        for f in self.table.finals():
            self.cb_fin.addItem(f, f)
        for t, name in (("", "全部声调"), ("T", "T 高调 55"), ("X", "X 次高 34"),
                        ("P", "P 紧喉 21")):
            self.cb_tone.addItem(name, t)
        for cb in (self.cb_ini, self.cb_fin, self.cb_tone):
            cb.currentIndexChanged.connect(self._search)
        row = QHBoxLayout()
        row.addWidget(self.cb_ini, 1); row.addWidget(self.cb_fin, 1); row.addWidget(self.cb_tone, 1)
        fl.addRow(row)
        root.addWidget(fb)

        # ---- 结果 ----
        self.list = QListWidget()
        self.list.setViewMode(QListWidget.ListMode)
        self.list.setSpacing(1)
        self.list.itemDoubleClicked.connect(self._on_dbl)
        self.list.itemSelectionChanged.connect(self._update_preview)
        root.addWidget(self.list, 1)

        # ---- 预览 + 备注 ----
        prev = QHBoxLayout()
        self.preview = QLabel("—")
        self.preview.setObjectName("preview")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumSize(120, 76)
        self.preview.setStyleSheet(
            "background:#12131a;border:1px solid #3a3b45;border-radius:8px;"
            "font-family:'YiGlyph';font-size:44px;color:#00d3a7;")
        prev.addWidget(self.preview)
        col = QVBoxLayout()
        self.info = QLabel("选择一个字符，或双击直接填入")
        self.info.setWordWrap(True)
        self.info.setStyleSheet("color:#9ea0ad;font-size:12px;")
        col.addWidget(self.info)
        self.note = QLineEdit(note)
        self.note.setPlaceholderText("备注 / 释义（可选，随标注保存）")
        col.addWidget(self.note)
        prev.addLayout(col, 1)
        root.addLayout(prev)

        # ---- 按钮 ----
        btns = QHBoxLayout()
        self.btn_recent = QPushButton("最近使用")
        self.btn_page = QPushButton("本页已标")
        self.btn_clear = QPushButton("清空筛选")
        self.btn_ok = QPushButton("确定标注  (Enter)")
        self.btn_ok.setDefault(True)
        self.btn_cancel = QPushButton("取消  (Esc)")
        for b in (self.btn_recent, self.btn_page, self.btn_clear):
            b.setCursor(Qt.PointingHandCursor)
        self.btn_recent.clicked.connect(self._show_recent)
        self.btn_page.clicked.connect(self._show_page)
        self.btn_clear.clicked.connect(self._clear_filters)
        self.btn_ok.clicked.connect(self._accept)
        self.btn_cancel.clicked.connect(self.reject)
        btns.addWidget(self.btn_recent)
        btns.addWidget(self.btn_page)
        btns.addWidget(self.btn_clear)
        btns.addStretch(1)
        btns.addWidget(self.btn_cancel)
        btns.addWidget(self.btn_ok)
        root.addLayout(btns)

        # 快捷键
        # Alt+Enter 始终确认；单独 Enter 由 QPushButton(default) 处理，输入法的回车直接上屏
        QShortcut(Qt.AltModifier | Qt.Key_Return, self, self._accept)
        QShortcut(Qt.Key_Escape, self, self.reject)

        if current:
            self.edit.setText(current)
        else:
            self._show_recent() if self._recent else self._search()
        self.edit.setFocus()
        self.edit.selectAll()

    # ---------- 逻辑 ----------
    def _debounce(self):
        self._timer.start(120)

    def _clear_filters(self):
        self.edit.clear()
        self.cb_ini.setCurrentIndex(0)
        self.cb_fin.setCurrentIndex(0)
        self.cb_tone.setCurrentIndex(0)
        self._search()

    def _collect(self) -> List[YiChar]:
        q = self.edit.text().strip()
        ini = self.cb_ini.currentData()
        fin = self.cb_fin.currentData()
        tone = self.cb_tone.currentData()
        if q:
            hits = self.table.search(q, limit=1200)
            if ini or fin or tone:
                hits = [c for c in hits
                        if (not ini or c.initial == ini)
                        and (not fin or c.final == fin)
                        and (not tone or c.tone == tone)]
            return hits
        return self.table.filter(initial=ini or None, final=fin or None,
                                 tone=tone or None)

    def _search(self):
        items = self._collect()
        self.list.clear()
        for c in items[:1200]:
            extra = f"{c.tone_cn}"
            self.list.addItem(_CharItem(c, extra))
        self.info.setText(
            f"命中 {len(items)} 个字" + ("（仅显示前 1200）" if len(items) > 1200 else ""))
        if self.list.count():
            self.list.setCurrentRow(0)
        self._update_preview()

    def _show_recent(self):
        self.list.clear()
        for ch in dict.fromkeys(self._recent):
            c = self.table.by_char.get(ch)
            if c:
                self.list.addItem(_CharItem(c, "最近使用"))
        self.info.setText(f"最近使用 {self.list.count()} 字（可继续在上方搜索）")
        self._update_preview()

    def _show_page(self):
        self.list.clear()
        for ch in dict.fromkeys(self._page_chars):
            c = self.table.by_char.get(ch)
            if c:
                self.list.addItem(_CharItem(c, "本页已标"))
        self.info.setText(f"本页已标注 {self.list.count()} 个不同字符")
        self._update_preview()

    def _update_preview(self):
        it = self.list.currentItem()
        if not isinstance(it, _CharItem):
            self.preview.setText("—")
            self.result = None
            return
        c = it.yi
        self.result = c
        self.preview.setText(c.char)
        self.info.setText(
            f"<b style='color:#00d3a7'>{c.char}</b>　{c.code}　十进制 {c.dec}<br>"
            f"拼音 {c.syllable}　声母 {c.initial or '—'}　韵母 {c.final or '—'}　声调 {c.tone or '—'}（{c.tone_cn}）<br>"
            f"Unicode 名：YI SYLLABLE {c.uno}")

    def _on_dbl(self, _item):
        self._accept()

    def _accept(self):
        if self.result is None:
            self.info.setText("<span style='color:#ff8a8a'>请先选择一个彝文字符</span>")
            return
        note = self.note.text().strip()
        self.accepted_char.emit(self.result.char, note)
        super().accept()

    def keyPressEvent(self, e: QKeyEvent):
        # 输入拼音时正常处理字符；列表内上下键移动
        if e.key() == Qt.Key_Return and self.list.hasFocus() and self.list.currentItem():
            self._accept()
            return
        if e.key() in (Qt.Key_Up, Qt.Key_Down, Qt.Key_PageUp, Qt.Key_PageDown):
            self.list.keyPressEvent(e)
            e.accept()
            return
        super().keyPressEvent(e)

    # ---------- 静态便捷方法 ----------
    @staticmethod
    def ask(parent=None, current: str = "", note: str = "",
            recent: Optional[List[str]] = None,
            page_chars: Optional[List[str]] = None,
            rect_info: str = "") -> "tuple[Optional[str], str]":
        dlg = AnnotateDialog(parent, current, note, recent, page_chars, rect_info)
        got = {}

        def _on(ch, nt):
            got["char"] = ch
            got["note"] = nt
        dlg.accepted_char.connect(_on)
        if dlg._loop_guard:            # 防止重入（极端情况下的递归弹窗）
            return None, ""
        dlg._loop_guard = True
        try:
            dlg.exec()
        finally:
            dlg._loop_guard = False
        return got.get("char"), got.get("note", "")
