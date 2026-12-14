from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QVBoxLayout,
    QWidget,
)

from core.project_manager import ProjectManager
from core.yi_dict import YiCharEntry, YiDictionary


class RightYiListPanel(QWidget):
    char_selected = Signal(str)
    jump_to_page = Signal(int)

    def __init__(self, yi_dict: YiDictionary, project_mgr: ProjectManager, parent=None) -> None:
        super().__init__(parent)
        self.yi_dict = yi_dict
        self.project_mgr = project_mgr
        self._init_ui()
        self.refresh_list()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)

        header_row = QHBoxLayout()
        title = QLabel(f"彝文字库（共 {len(self.yi_dict.entries)} 字）")
        title.setStyleSheet("font-weight: bold;")
        header_row.addWidget(title)
        layout.addLayout(header_row)

        self.filter_input = QLineEdit()
        self.filter_input.setPlaceholderText("筛选拼音 / Unicode / 彝文...")
        self.filter_input.textChanged.connect(self.refresh_list)
        layout.addWidget(self.filter_input)

        self.list_widget = QListWidget()
        self.list_widget.setFont(QFont("Microsoft Yi Baiti", 14))
        self.list_widget.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list_widget.itemClicked.connect(self._on_item_clicked)
        self.list_widget.customContextMenuRequested.connect(self._on_context_menu)
        layout.addWidget(self.list_widget, 1)

    def refresh_list(self) -> None:
        query = self.filter_input.text()
        entries = self.yi_dict.search(query)
        self.list_widget.clear()

        for entry in entries:
            total_cnt, _ = self.project_mgr.char_stats(entry.char)
            item = QListWidgetItem(
                f"{entry.char}  {entry.pinyin}  ({entry.hex_code})  ×{total_cnt}"
            )
            item.setData(Qt.ItemDataRole.UserRole, entry)
            self.list_widget.addItem(item)

    def _on_item_clicked(self, item: QListWidgetItem) -> None:
        entry: YiCharEntry = item.data(Qt.ItemDataRole.UserRole)
        if entry:
            self.char_selected.emit(entry.char)

    def _on_context_menu(self, pos) -> None:
        item = self.list_widget.itemAt(pos)
        if item is None:
            return
        entry: YiCharEntry = item.data(Qt.ItemDataRole.UserRole)
        total_cnt, page_counts = self.project_mgr.char_stats(entry.char)

        menu = QMenu(self)
        title_act = menu.addAction(
            f"字「{entry.char}」({entry.pinyin}) 累计数量：{total_cnt} 个"
        )
        title_act.setEnabled(False)

        if not page_counts:
            none_act = menu.addAction("所在图片序号：暂无标注记录")
            none_act.setEnabled(False)
        else:
            seq_str = "、".join(f"第{p_num}图({cnt}个)" for p_num, cnt in page_counts)
            summary_act = menu.addAction(f"所在图片（共{len(page_counts)}张）：{seq_str}")
            summary_act.setEnabled(False)
            menu.addSeparator()
            for p_num, cnt in page_counts:
                go_act = menu.addAction(f"跳转到第 {p_num} 张图片（该字 {cnt} 个）")
                go_act.triggered.connect(
                    lambda checked=False, idx=p_num - 1: self.jump_to_page.emit(idx)
                )

        menu.exec(self.list_widget.mapToGlobal(pos))
