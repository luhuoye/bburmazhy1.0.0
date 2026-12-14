from __future__ import annotations

from typing import List

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

from core.yi_dict import YiCharEntry, YiDictionary


class AnnotationSearchDialog(QDialog):
    def __init__(
        self,
        yi_dict: YiDictionary,
        crop_preview: QPixmap,
        initial_char: str = "",
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.yi_dict = yi_dict
        self.selected_entry: YiCharEntry | None = None
        self._results: List[YiCharEntry] = []

        self.setWindowTitle("彝文标注 - 多维检索（拼音 / Unicode / 字形 / 序号）")
        self.resize(480, 440)
        self._init_ui(crop_preview, initial_char)
        self._refresh_list(self.search_input.text())

    def _init_ui(self, crop_preview: QPixmap, initial_char: str) -> None:
        layout = QVBoxLayout(self)

        top_row = QHBoxLayout()
        preview_lbl = QLabel()
        preview_lbl.setFixedSize(96, 96)
        preview_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview_lbl.setStyleSheet("border: 1px solid #666; background: #181818;")
        if not crop_preview.isNull():
            preview_lbl.setPixmap(
                crop_preview.scaled(
                    90, 90, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
                )
            )
        top_row.addWidget(preview_lbl)

        hint_col = QVBoxLayout()
        hint_lbl = QLabel(
            "<b>输入方式：</b><br>"
            "• 拼音：如 <code>bur</code>、<code>ma</code>、<code>hxie</code><br>"
            "• Unicode：如 <code>A000</code>、<code>U+A000</code>、<code>0xA000</code><br>"
            "• 彝文直输或序号：如 <code>ꀀ</code> 或 <code>#1</code>"
        )
        hint_lbl.setWordWrap(True)
        hint_col.addWidget(hint_lbl)
        top_row.addLayout(hint_col, 1)
        layout.addLayout(top_row)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("输入拼音、Unicode 码、彝文字符或序号...")
        if initial_char:
            entry = self.yi_dict.get_by_char(initial_char)
            self.search_input.setText(entry.pinyin if entry else initial_char)
        self.search_input.textChanged.connect(self._refresh_list)
        layout.addWidget(self.search_input)

        self.result_list = QListWidget()
        yi_font = QFont("Microsoft Yi Baiti", 16)
        self.result_list.setFont(yi_font)
        self.result_list.itemDoubleClicked.connect(self._on_confirm)
        layout.addWidget(self.result_list, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        ok_btn = QPushButton("确认标注")
        ok_btn.setDefault(True)
        ok_btn.clicked.connect(self._on_confirm)
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(ok_btn)
        btn_row.addWidget(cancel_btn)
        layout.addLayout(btn_row)

    def _refresh_list(self, text: str) -> None:
        self.result_list.clear()
        self._results = self.yi_dict.search(text)[:200]
        for entry in self._results:
            item = QListWidgetItem(
                f"{entry.char}   |   拼音: {entry.pinyin}   |   {entry.hex_code}   |   #{entry.index} ({entry.tone_desc})"
            )
            item.setData(Qt.ItemDataRole.UserRole, entry)
            self.result_list.addItem(item)
        if self.result_list.count() > 0:
            self.result_list.setCurrentRow(0)

    def _on_confirm(self) -> None:
        cur = self.result_list.currentItem()
        if cur is not None:
            self.selected_entry = cur.data(Qt.ItemDataRole.UserRole)
            self.accept()


class AboutDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("关于 bburmazhy")
        self.resize(420, 260)
        layout = QVBoxLayout(self)
        info = QLabel(
            "<h2>bburmazhy v1.0.0</h2>"
            "<p><b>文件说明：</b>《彝汉大词典》彝文识别软件</p>"
            "<p><b>产品版本：</b>1.0.0</p>"
            "<p><b>版权所有：</b>泸沽实验三班</p>"
            "<p><b>语言：</b>简体中文</p>"
            "<p style='color:#b85d00;'><b>声明：</b>本软件仅供学术与非商业用途。</p>"
        )
        info.setTextFormat(Qt.TextFormat.RichText)
        info.setWordWrap(True)
        layout.addWidget(info)

        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignRight)
