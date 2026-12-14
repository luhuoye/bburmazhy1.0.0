from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QVBoxLayout,
    QWidget,
)

from core.pdf_loader import PageSource, render_thumbnail_pixmap
from core.project_manager import ProjectManager


class LeftThumbnailPanel(QWidget):
    page_selected = Signal(int)
    jump_to_annotation = Signal(int, str)

    def __init__(self, project_mgr: ProjectManager, parent=None) -> None:
        super().__init__(parent)
        self.project_mgr = project_mgr
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)

        title = QLabel("页面 / 图片缩略图（右键查看文字统计）")
        title.setStyleSheet("font-weight: bold;")
        layout.addWidget(title)

        self.list_widget = QListWidget()
        self.list_widget.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list_widget.currentRowChanged.connect(self._on_row_changed)
        self.list_widget.customContextMenuRequested.connect(self._on_context_menu)
        layout.addWidget(self.list_widget, 1)

    def refresh_thumbnails(self) -> None:
        cur_row = self.list_widget.currentRow()
        self.list_widget.blockSignals(True)
        self.list_widget.clear()

        for page in self.project_mgr.state.pages:
            count, _ = self.project_mgr.page_stats(page.page_index)
            thumb = render_thumbnail_pixmap(page, max_w=150, max_h=195)
            item = QListWidgetItem(
                thumb,
                f"#{page.page_index + 1}  {page.display_name}\n已标文字：{count} 个",
            )
            item.setData(Qt.ItemDataRole.UserRole, page.page_index)
            self.list_widget.addItem(item)

        self.list_widget.blockSignals(False)
        if 0 <= cur_row < self.list_widget.count():
            self.list_widget.setCurrentRow(cur_row)
        elif self.list_widget.count() > 0:
            self.list_widget.setCurrentRow(0)

    def refresh_page_badge(self, page_index: int) -> None:
        if 0 <= page_index < self.list_widget.count():
            page: PageSource = self.project_mgr.state.pages[page_index]
            count, _ = self.project_mgr.page_stats(page_index)
            item = self.list_widget.item(page_index)
            item.setText(f"#{page.page_index + 1}  {page.display_name}\n已标文字：{count} 个")

    def _on_row_changed(self, row: int) -> None:
        if row >= 0:
            self.page_selected.emit(row)

    def _on_context_menu(self, pos) -> None:
        item = self.list_widget.itemAt(pos)
        if item is None:
            return
        page_index: int = item.data(Qt.ItemDataRole.UserRole)
        total_count, anns = self.project_mgr.page_stats(page_index)

        menu = QMenu(self)
        header = menu.addAction(f"第 {page_index + 1} 图文字统计：共 {total_count} 个")
        header.setEnabled(False)
        menu.addSeparator()

        if not anns:
            empty_act = menu.addAction("（当前页面暂无标注文字）")
            empty_act.setEnabled(False)
        else:
            yi_font = QFont("Microsoft Yi Baiti", 12)
            for idx, ann in enumerate(anns, start=1):
                act = menu.addAction(f"{idx}. {ann.char}  [{ann.pinyin} | {ann.hex_code}]")
                act.setFont(yi_font)
                act.triggered.connect(
                    lambda checked=False, p=page_index, aid=ann.ann_id: self.jump_to_annotation.emit(p, aid)
                )

        menu.exec(self.list_widget.mapToGlobal(pos))
