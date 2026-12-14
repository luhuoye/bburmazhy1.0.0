from __future__ import annotations

import uuid
from typing import Tuple

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QMouseEvent,
    QPainter,
    QPen,
    QPixmap,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from core.project_manager import CharAnnotation, ProjectManager
from core.yi_dict import YiDictionary
from ui.dialogs import AnnotationSearchDialog
from utils.image_cropper import crop_pixmap_rect


class SinglePageCanvas(QWidget):
    annotation_changed = Signal(int)

    def __init__(self, yi_dict: YiDictionary, project_mgr: ProjectManager, parent=None) -> None:
        super().__init__(parent)
        self.yi_dict = yi_dict
        self.project_mgr = project_mgr

        self.page_index: int = -1
        self.pixmap: QPixmap = QPixmap()
        self.zoom: float = 1.0
        self.pan_offset: QPointF = QPointF(0.0, 0.0)

        self._panning: bool = False
        self._last_pan_pos: QPointF = QPointF()

        self._selecting: bool = False
        self._sel_start_img: QPointF = QPointF()
        self._sel_cur_img: QPointF = QPointF()
        self._draft_rect_norm: Tuple[float, float, float, float] | None = None
        self._selected_ann_id: str | None = None

        self.setMouseTracking(True)

    def load_page(self, page_index: int) -> None:
        self.page_index = page_index
        self.pixmap = self.project_mgr.get_page_pixmap(page_index)
        self._draft_rect_norm = None
        self._selected_ann_id = None
        self.reset_view()

    def reset_view(self) -> None:
        if self.pixmap.isNull() or self.width() <= 0 or self.height() <= 0:
            self.zoom = 1.0
            self.pan_offset = QPointF(0.0, 0.0)
            self.update()
            return
        sx = (self.width() - 24) / max(self.pixmap.width(), 1)
        sy = (self.height() - 24) / max(self.pixmap.height(), 1)
        self.zoom = max(0.1, min(sx, sy))
        disp_w = self.pixmap.width() * self.zoom
        disp_h = self.pixmap.height() * self.zoom
        self.pan_offset = QPointF((self.width() - disp_w) / 2.0, (self.height() - disp_h) / 2.0)
        self.update()

    def highlight_annotation(self, ann_id: str) -> None:
        self._selected_ann_id = ann_id
        self.update()

    def _widget_to_image(self, pt: QPointF) -> QPointF:
        if self.zoom <= 0:
            return QPointF(0.0, 0.0)
        return QPointF((pt.x() - self.pan_offset.x()) / self.zoom, (pt.y() - self.pan_offset.y()) / self.zoom)

    def _image_to_widget(self, pt: QPointF) -> QPointF:
        return QPointF(pt.x() * self.zoom + self.pan_offset.x(), pt.y() * self.zoom + self.pan_offset.y())

    def _hit_test_annotation(self, img_pt: QPointF) -> CharAnnotation | None:
        if self.pixmap.isNull():
            return None
        w = self.pixmap.width()
        h = self.pixmap.height()
        for ann in reversed(self.project_mgr.get_annotations_for_page(self.page_index)):
            rx = ann.x * w
            ry = ann.y * h
            rw = ann.w * w
            rh = ann.h * h
            if rx <= img_pt.x() <= rx + rw and ry <= img_pt.y() <= ry + rh:
                return ann
        return None

    def wheelEvent(self, event: QWheelEvent) -> None:
        if self.pixmap.isNull():
            return
        delta = event.angleDelta().y()
        if delta == 0:
            return
        factor = 1.15 if delta > 0 else 1.0 / 1.15
        new_zoom = max(0.08, min(15.0, self.zoom * factor))
        cursor_pos = event.position()
        img_before = self._widget_to_image(cursor_pos)
        self.zoom = new_zoom
        self.pan_offset = QPointF(
            cursor_pos.x() - img_before.x() * self.zoom,
            cursor_pos.y() - img_before.y() * self.zoom,
        )
        self.update()
        event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.reset_view()
            event.accept()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if self.pixmap.isNull():
            return

        if event.button() == Qt.MouseButton.MiddleButton:
            self._panning = True
            self._last_pan_pos = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return

        img_pt = self._widget_to_image(event.position())

        if event.button() == Qt.MouseButton.LeftButton:
            hit = self._hit_test_annotation(img_pt)
            if hit:
                self._selected_ann_id = hit.ann_id
            self._selecting = True
            self._sel_start_img = img_pt
            self._sel_cur_img = img_pt
            self._draft_rect_norm = None
            self.update()
            event.accept()
            return

        if event.button() == Qt.MouseButton.RightButton:
            hit = self._hit_test_annotation(img_pt)
            if hit is not None:
                self._selected_ann_id = hit.ann_id
                self._open_annotation_dialog(existing_ann=hit)
            elif self._draft_rect_norm is not None:
                nx, ny, nw, nh = self._draft_rect_norm
                self._open_annotation_dialog(rect_norm=(nx, ny, nw, nh))
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._panning:
            diff = event.position() - self._last_pan_pos
            self.pan_offset += diff
            self._last_pan_pos = event.position()
            self.update()
            event.accept()
            return

        if self._selecting:
            self._sel_cur_img = self._widget_to_image(event.position())
            self.update()
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.MiddleButton and self._panning:
            self._panning = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            event.accept()
            return

        if event.button() == Qt.MouseButton.LeftButton and self._selecting:
            self._selecting = False
            rect = QRectF(self._sel_start_img, self._sel_cur_img).normalized()
            w = max(self.pixmap.width(), 1)
            h = max(self.pixmap.height(), 1)
            if rect.width() >= 4 and rect.height() >= 4:
                nx = max(0.0, min(1.0, rect.left() / w))
                ny = max(0.0, min(1.0, rect.top() / h))
                nw = max(0.002, min(1.0 - nx, rect.width() / w))
                nh = max(0.002, min(1.0 - ny, rect.height() / h))
                self._draft_rect_norm = (nx, ny, nw, nh)
            self.update()
            event.accept()

    def _open_annotation_dialog(
        self,
        rect_norm: Tuple[float, float, float, float] | None = None,
        existing_ann: CharAnnotation | None = None,
    ) -> None:
        if existing_ann is not None:
            nx, ny, nw, nh = existing_ann.x, existing_ann.y, existing_ann.w, existing_ann.h
            init_ch = existing_ann.char
            ann_id = existing_ann.ann_id
        elif rect_norm is not None:
            nx, ny, nw, nh = rect_norm
            init_ch = ""
            ann_id = str(uuid.uuid4())[:8]
        else:
            return

        crop_pm = crop_pixmap_rect(self.pixmap, nx, ny, nw, nh)
        dlg = AnnotationSearchDialog(self.yi_dict, crop_pm, initial_char=init_ch, parent=self)
        if dlg.exec() and dlg.selected_entry is not None:
            entry = dlg.selected_entry
            ann = CharAnnotation(
                ann_id=ann_id,
                page_index=self.page_index,
                x=nx,
                y=ny,
                w=nw,
                h=nh,
                char=entry.char,
                pinyin=entry.pinyin,
                hex_code=entry.hex_code,
            )
            self.project_mgr.add_or_update_annotation(ann)
            self._draft_rect_norm = None
            self._selected_ann_id = ann.ann_id
            self.update()
            self.annotation_changed.emit(self.page_index)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#22252A"))

        if self.pixmap.isNull():
            painter.setPen(QColor("#CCCCCC"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "请在左侧导入 PDF 或图片后点击缩略图查看")
            return

        target_rect = QRectF(
            self.pan_offset.x(),
            self.pan_offset.y(),
            self.pixmap.width() * self.zoom,
            self.pixmap.height() * self.zoom,
        )
        painter.drawPixmap(target_rect, self.pixmap, QRectF(self.pixmap.rect()))

        yi_font = QFont("Microsoft Yi Baiti", 11)
        for ann in self.project_mgr.get_annotations_for_page(self.page_index):
            tl = self._image_to_widget(QPointF(ann.x * self.pixmap.width(), ann.y * self.pixmap.height()))
            br = self._image_to_widget(
                QPointF((ann.x + ann.w) * self.pixmap.width(), (ann.y + ann.h) * self.pixmap.height())
            )
            r = QRectF(tl, br)
            is_sel = ann.ann_id == self._selected_ann_id
            painter.setPen(QPen(QColor("#00E5FF" if is_sel else "#00C853"), 2.2 if is_sel else 1.6))
            painter.drawRect(r)

            label_text = f"{ann.char} ({ann.pinyin})"
            painter.setFont(yi_font)
            tag_rect = QRectF(r.left(), max(0.0, r.top() - 20.0), max(64.0, r.width()), 20.0)
            painter.fillRect(tag_rect, QColor(0, 150, 136, 210))
            painter.setPen(QColor("#FFFFFF"))
            painter.drawText(
                tag_rect.adjusted(3, 0, -3, 0),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                label_text,
            )

        draft_rect: QRectF | None = None
        if self._selecting:
            draft_rect = QRectF(
                self._image_to_widget(self._sel_start_img), self._image_to_widget(self._sel_cur_img)
            ).normalized()
        elif self._draft_rect_norm is not None:
            nx, ny, nw, nh = self._draft_rect_norm
            tl = self._image_to_widget(QPointF(nx * self.pixmap.width(), ny * self.pixmap.height()))
            br = self._image_to_widget(QPointF((nx + nw) * self.pixmap.width(), (ny + nh) * self.pixmap.height()))
            draft_rect = QRectF(tl, br)

        if draft_rect is not None:
            painter.setPen(QPen(QColor("#FFB300"), 2.0, Qt.PenStyle.DashLine))
            painter.drawRect(draft_rect)


class CharGridViewer(QWidget):
    jump_to_page_and_ann = Signal(int, str)

    def __init__(self, project_mgr: ProjectManager, parent=None) -> None:
        super().__init__(parent)
        self.project_mgr = project_mgr
        self.current_char: str = ""
        self._left_held: bool = False
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)

        ctrl_bar = QHBoxLayout()
        self.info_label = QLabel("请选择右侧彝文字")
        self.info_label.setStyleSheet("font-weight: bold;")
        ctrl_bar.addWidget(self.info_label, 1)

        ctrl_bar.addWidget(QLabel("行数:"))
        self.rows_spin = QSpinBox()
        self.rows_spin.setRange(1, 50)
        self.rows_spin.setValue(self.project_mgr.state.grid_rows)
        self.rows_spin.valueChanged.connect(self._on_spin_changed)
        ctrl_bar.addWidget(self.rows_spin)

        ctrl_bar.addWidget(QLabel("列数:"))
        self.cols_spin = QSpinBox()
        self.cols_spin.setRange(1, 50)
        self.cols_spin.setValue(self.project_mgr.state.grid_cols)
        self.cols_spin.valueChanged.connect(self._on_spin_changed)
        ctrl_bar.addWidget(self.cols_spin)

        tip_lbl = QLabel("（提示：按住左键 + 滑轮动态调行列，最少 1×1）")
        tip_lbl.setStyleSheet("color: #666;")
        ctrl_bar.addWidget(tip_lbl)

        layout.addLayout(ctrl_bar)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.grid_container = QWidget()
        self.grid_layout = QGridLayout(self.grid_container)
        self.grid_layout.setSpacing(6)
        self.scroll.setWidget(self.grid_container)
        layout.addWidget(self.scroll, 1)

    def show_char(self, ch: str) -> None:
        self.current_char = ch
        self.rebuild_grid()

    def _on_spin_changed(self) -> None:
        self.project_mgr.state.grid_rows = max(1, self.rows_spin.value())
        self.project_mgr.state.grid_cols = max(1, self.cols_spin.value())
        if self.current_char:
            self.rebuild_grid()

    def rebuild_grid(self) -> None:
        while self.grid_layout.count():
            child = self.grid_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        if not self.current_char:
            return

        samples = self.project_mgr.get_cropped_samples_for_char(self.current_char)
        rows = max(1, self.rows_spin.value())
        cols = max(1, self.cols_spin.value())
        self.info_label.setText(
            f"字「{self.current_char}」共 {len(samples)} 张图片  |  当前网格：{rows} 行 × {cols} 列"
        )

        if not samples:
            empty_lbl = QLabel(f"暂无「{self.current_char}」的标注图片，可在单页大图模式中框选并右键标注。")
            empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.grid_layout.addWidget(empty_lbl, 0, 0)
            return

        cell_w = max(70, (self.scroll.width() - 24 - cols * 6) // cols)
        cell_h = max(70, (self.scroll.height() - 24 - rows * 6) // rows)

        for idx, (ann, pm) in enumerate(samples):
            r = idx // cols
            c = idx % cols
            card = QLabel()
            card.setFixedSize(cell_w, cell_h)
            card.setAlignment(Qt.AlignmentFlag.AlignCenter)
            card.setStyleSheet("border: 1px solid #999; background: #FFF;")
            if not pm.isNull():
                card.setPixmap(
                    pm.scaled(
                        max(20, cell_w - 10),
                        max(20, cell_h - 10),
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
            card.setToolTip(f"第 {ann.page_index + 1} 图 | {ann.char} ({ann.pinyin})")
            self.grid_layout.addWidget(card, r, c)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._left_held = True
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._left_held = False
        super().mouseReleaseEvent(event)

    def wheelEvent(self, event: QWheelEvent) -> None:
        if self._left_held or (event.buttons() & Qt.MouseButton.LeftButton):
            delta = event.angleDelta().y()
            step = -1 if delta > 0 else 1
            new_r = max(1, self.rows_spin.value() + step)
            new_c = max(1, self.cols_spin.value() + step)
            self.rows_spin.blockSignals(True)
            self.cols_spin.blockSignals(True)
            self.rows_spin.setValue(new_r)
            self.cols_spin.setValue(new_c)
            self.rows_spin.blockSignals(False)
            self.cols_spin.blockSignals(False)
            self.project_mgr.state.grid_rows = new_r
            self.project_mgr.state.grid_cols = new_c
            self.rebuild_grid()
            event.accept()
            return
        super().wheelEvent(event)


class CenterWorkspace(QWidget):
    def __init__(self, yi_dict: YiDictionary, project_mgr: ProjectManager, parent=None) -> None:
        super().__init__(parent)
        self.yi_dict = yi_dict
        self.project_mgr = project_mgr
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.stack = QStackedWidget()
        self.single_canvas = SinglePageCanvas(self.yi_dict, self.project_mgr)
        self.grid_viewer = CharGridViewer(self.project_mgr)
        self.stack.addWidget(self.single_canvas)
        self.stack.addWidget(self.grid_viewer)
        layout.addWidget(self.stack)

    def show_page(self, page_index: int) -> None:
        self.stack.setCurrentIndex(0)
        self.single_canvas.load_page(page_index)

    def show_char_grid(self, ch: str) -> None:
        self.stack.setCurrentIndex(1)
        self.grid_viewer.show_char(ch)
