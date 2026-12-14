from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import (
    QFileDialog,
    QMainWindow,
    QMessageBox,
    QSplitter,
    QToolBar,
)

from core.pdf_loader import collect_pages_from_paths
from core.project_manager import ProjectManager
from core.yi_dict import YiDictionary
from ui.center_canvas import CenterWorkspace
from ui.dialogs import AboutDialog
from ui.left_panel import LeftThumbnailPanel
from ui.right_panel import RightYiListPanel


class MainWindow(QMainWindow):
    def __init__(self, icon_path: Path | None = None) -> None:
        super().__init__()
        self.setWindowTitle("bburmazhy v1.0.0 - 《彝汉大词典》彝文识别软件")
        self.resize(1380, 860)
        if icon_path and icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

        self.yi_dict = YiDictionary()
        self.project_mgr = ProjectManager()

        self._init_toolbar()
        self._init_layout()
        self._connect_signals()

    def _init_toolbar(self) -> None:
        tb = QToolBar("主工具栏")
        self.addToolBar(tb)

        act_import_pdf = QAction("导入 PDF", self)
        act_import_pdf.triggered.connect(self._on_import_pdf)
        tb.addAction(act_import_pdf)

        act_import_img = QAction("导入图片", self)
        act_import_img.triggered.connect(self._on_import_images)
        tb.addAction(act_import_img)

        tb.addSeparator()

        act_save = QAction("保存工程", self)
        act_save.triggered.connect(self._on_save_project)
        tb.addAction(act_save)

        act_load = QAction("打开工程", self)
        act_load.triggered.connect(self._on_load_project)
        tb.addAction(act_load)

        tb.addSeparator()

        act_about = QAction("关于", self)
        act_about.triggered.connect(lambda: AboutDialog(self).exec())
        tb.addAction(act_about)

    def _init_layout(self) -> None:
        splitter = QSplitter(Qt.Orientation.Horizontal, self)

        self.left_panel = LeftThumbnailPanel(self.project_mgr)
        self.center_workspace = CenterWorkspace(self.yi_dict, self.project_mgr)
        self.right_panel = RightYiListPanel(self.yi_dict, self.project_mgr)

        splitter.addWidget(self.left_panel)
        splitter.addWidget(self.center_workspace)
        splitter.addWidget(self.right_panel)

        splitter.setSizes([220, 840, 320])
        self.setCentralWidget(splitter)

    def _connect_signals(self) -> None:
        self.left_panel.page_selected.connect(self.center_workspace.show_page)
        self.left_panel.jump_to_annotation.connect(self._on_jump_to_annotation)

        self.right_panel.char_selected.connect(self.center_workspace.show_char_grid)
        self.right_panel.jump_to_page.connect(self._on_jump_to_page)

        self.center_workspace.single_canvas.annotation_changed.connect(self._on_annotation_changed)

    def _on_import_pdf(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self, "选择《彝汉大词典》PDF 文件", "", "PDF 文件 (*.pdf)"
        )
        if not files:
            return
        pages = collect_pages_from_paths(files, start_index=len(self.project_mgr.state.pages))
        self.project_mgr.add_pages(pages)
        self.left_panel.refresh_thumbnails()

    def _on_import_images(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "选择图片文件",
            "",
            "图片文件 (*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp)",
        )
        if not files:
            return
        pages = collect_pages_from_paths(files, start_index=len(self.project_mgr.state.pages))
        self.project_mgr.add_pages(pages)
        self.left_panel.refresh_thumbnails()

    def _on_annotation_changed(self, page_index: int) -> None:
        self.left_panel.refresh_page_badge(page_index)
        self.right_panel.refresh_list()
        if self.center_workspace.stack.currentIndex() == 1:
            self.center_workspace.grid_viewer.rebuild_grid()

    def _on_jump_to_page(self, page_index: int) -> None:
        self.left_panel.list_widget.setCurrentRow(page_index)
        self.center_workspace.show_page(page_index)

    def _on_jump_to_annotation(self, page_index: int, ann_id: str) -> None:
        self._on_jump_to_page(page_index)
        self.center_workspace.single_canvas.highlight_annotation(ann_id)

    def _on_save_project(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "保存标注工程", "bburmazhy_project.json", "JSON 工程 (*.json)")
        if not path:
            return
        self.project_mgr.save_project(path)
        QMessageBox.information(self, "提示", "工程已保存。")

    def _on_load_project(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "打开标注工程", "", "JSON 工程 (*.json)")
        if not path:
            return
        self.project_mgr.load_project(path)
        self.left_panel.refresh_thumbnails()
        self.right_panel.refresh_list()
        self.center_workspace.grid_viewer.rows_spin.setValue(self.project_mgr.state.grid_rows)
        self.center_workspace.grid_viewer.cols_spin.setValue(self.project_mgr.state.grid_cols)
