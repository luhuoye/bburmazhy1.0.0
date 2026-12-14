# -*- coding: utf-8 -*-
"""中间大图视图 GraphicsView
交互（严格按需求）：
  · 滚轮            —— 以光标为中心放大 / 缩小
  · 双击左键        —— 恢复"适应页面"大图
  · 按住滚轮拖动    —— 平移页面（磁吸滚轮按住 + 移动鼠标）
  · 左键拖拽        —— 框选文字（画出选区，松开弹出标注框）
  · 右键点击        —— 在点击处弹出标注菜单（快速标注 / 搜索标注）
  · Ctrl+滚轮       —— 同样缩放；空格+左键拖动也可平移
已存在的标注框以半透明矩形显示，选中可删除。
"""
from typing import Optional, List, Tuple

from PySide6.QtCore import Qt, QPointF, QRectF, Signal, QTimer
from PySide6.QtGui import (QImage, QPixmap, QPainter, QPen, QColor, QBrush,
                           QCursor, QWheelEvent, QMouseEvent, QFont, QKeyEvent)
from PySide6.QtWidgets import (QGraphicsView, QGraphicsScene, QGraphicsPixmapItem,
                               QGraphicsRectItem, QGraphicsTextItem, QMenu,
                               QApplication)
from PySide6.QtGui import QGuiApplication

from ..core.annotations import BBox

MIN_ZOOM, MAX_ZOOM = 0.05, 40.0

class BoxItem(QGraphicsRectItem):
    """标注框（可选中、可拖动、可改大小）"""

    def __init__(self, box: BBox, img_w: int, img_h: int, parent=None):
        x, y, w, h = box.rect_px(img_w, img_h)
        super().__init__(QRectF(x, y, w, h), parent)
        self.box = box
        self.img_w, self.img_h = img_w, img_h
        self.setPen(QPen(QColor("#e5484d"), 2, Qt.SolidLine))
        self.setBrush(QBrush(QColor(229, 72, 77, 40)))
        self.setFlags(QGraphicsRectItem.ItemIsSelectable |
                      QGraphicsRectItem.ItemIsMovable |
                      QGraphicsRectItem.ItemSendsGeometryChanges)
        self.setAcceptHoverEvents(True)
        self.setZValue(10)
        self.label = QGraphicsTextItem(self)
        self.label.setDefaultTextColor(QColor("#ffffff"))
        f = QFont(); f.setPointSizeF(9 / max(1.0, 1.0)); f.setBold(True)
        self.label.setFont(f)
        self.label.setZValue(11)
        self._dia = None  # 对角线拖拽手柄（统一缩放）
        self.update_label()

    # ---- 显示与同步 ----
    def update_label(self):
        t = self.box.char if self.box.char else "？"
        self.label.setPlainText(t)
        self.label.setVisible(True)
        self._place_label()

    def _place_label(self):
        r = self.rect()
        self.label.setPos(r.topLeft())
        # 让文字随框缩放保持可读
        s = max(0.6, min(6.0, self.scene().views()[0].transform().m11()
                       if self.scene() and self.scene().views() else 1.0))
        f = self.label.font(); f.setPointSizeF(16 / s * 0.35 + 5)
        self.label.setFont(f)
        # 背景
        doc = self.label.document()
        doc.setDefaultStyleSheet("body{background-color:rgba(229,72,77,200);}")

    def sync_box(self):
        r = self.rect()
        W, H = self.img_w, self.img_h
        self.box.x = min(1.0, max(0.0, r.x() / W))
        self.box.y = min(1.0, max(0.0, r.y() / H))
        self.box.w = min(1.0, max(0.002, r.width() / W))
        self.box.h = min(1.0, max(0.002, r.height() / H))
        self._place_label()

    def itemChange(self, change, value):
        if change == QGraphicsRectItem.ItemPositionChange:
            # 限制在图片内
            v = value
            r = self.rect().translated(v)
            W, H = self.img_w, self.img_h
            if r.left() < 0: v.setX(v.x() - r.left())
            if r.top() < 0: v.setY(v.y() - r.top())
            if r.right() > W: v.setX(v.x() - (r.right() - W))
            if r.bottom() > H: v.setY(v.y() - (r.bottom() - H))
            value = v
        if change in (QGraphicsRectItem.ItemPositionHasChanged,):
            self.sync_box()
            v = self.scene().views()[0] if self.scene() and self.scene().views() else None
            if v and hasattr(v, "box_moved"):
                v.box_moved(self.box)
        elif change == QGraphicsRectItem.ItemSelectedChange:
            if value:
                self.setPen(QPen(QColor("#ffb000"), 2.5, Qt.DashLine))
            else:
                self.setPen(QPen(QColor("#e5484d"), 2, Qt.SolidLine))
        return super().itemChange(change, value)

    def hoverEnterEvent(self, e):
        self.setBrush(QBrush(QColor(229, 72, 77, 70)))
        super().hoverEnterEvent(e)

    def hoverLeaveEvent(self, e):
        self.setBrush(QBrush(QColor(229, 72, 77, 40)))
        super().hoverLeaveEvent(e)

    def mouseDoubleClickEvent(self, e):
        v = self.scene().views()[0]
        if hasattr(v, "edit_box"):
            v.edit_box(self.box)
        e.accept()

class ImageView(QGraphicsView):
    # 信号
    box_created = Signal(object)      # BBox（尚未标注）
    box_edited = Signal(object)       # BBox
    box_deleted = Signal(int)         # box id
    box_selected = Signal(object)     # BBox or None
    request_annotate = Signal(object, QPointF)   # (BBox|None, 场景坐标)
    zoom_changed = Signal(float)
    page_panned = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self.setRenderHints(QPainter.Antialiasing |
                            QPainter.SmoothPixmapTransform |
                            QPainter.TextAntialiasing)
        self.setDragMode(QGraphicsView.NoDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorUnderMouse)
        self.setViewportUpdateMode(QGraphicsView.FullViewportUpdate)
        self.setBackgroundBrush(QBrush(QColor("#202127")))
        self.setFrameShape(QGraphicsView.NoFrame)
        self.setMouseTracking(True)
        self.setContextMenuPolicy(Qt.DefaultContextMenu)

        self._pix_item: Optional[QGraphicsPixmapItem] = None
        self._img: Optional[QImage] = None
        self._zoom = 1.0
        self._fit_scale = 1.0
        self._boxes: List[BoxItem] = []
        self._box_by_id = {}

        # 交互状态
        self._panning = False           # 滚轮按住平移
        self._space_pan = False         # 空格+左键平移
        self._rubber = False
        self._last = QPointF()
        self._rubber_item: Optional[QGraphicsRectItem] = None
        self._rubber_start = QPointF()

    # ================= 页面 =================
    def set_image(self, image: Optional[QImage]):
        self._scene.clear()
        self._boxes.clear()
        self._box_by_id.clear()
        self._pix_item = None
        self._img = image
        if image is None:
            return
        pm = QPixmap.fromImage(image)
        self._pix_item = self._scene.addPixmap(pm)
        self._pix_item.setZValue(0)
        self._pix_item.setTransformationMode(Qt.SmoothTransformation)
        self._scene.setSceneRect(QRectF(pm.rect()))
        self.fit_page()

    def image(self) -> Optional[QImage]:
        return self._img

    def image_size(self):
        return (self._img.width(), self._img.height()) if self._img else (1, 1)

    def fit_page(self):
        if self._pix_item is None:
            return
        r = self._pix_item.boundingRect()
        vr = self.viewport().rect().adjusted(8, 8, -8, -8)
        s = min(vr.width() / r.width(), vr.height() / r.height())
        if s <= 0:
            return
        self._fit_scale = s
        self._zoom = s
        self.resetTransform()
        self.scale(s, s)
        self.centerOn(self._pix_item)
        self.zoom_changed.emit(self.zoom_percent())

    def zoom_percent(self) -> float:
        return self._zoom / self._fit_scale * 100.0 if self._fit_scale else 100.0

    def set_zoom_rel(self, factor: float, center: QPointF):
        """以 center(视口坐标) 为中心缩放"""
        if self._pix_item is None:
            return
        new = min(MAX_ZOOM, max(MIN_ZOOM, self._zoom * factor))
        if abs(new - self._zoom) < 1e-6:
            return
        old_s = self._zoom
        self._zoom = new
        # 保持 center 处的场景点不动
        sp = self.mapToScene(center.toPoint())
        self.resetTransform()
        self.scale(new, new)
        vp_center = self.mapFromScene(sp)
        delta = vp_center - center
        self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() + delta.x())
        self.verticalScrollBar().setValue(self.verticalScrollBar().value() + delta.y())
        for b in self._boxes:
            b._place_label()
        self.zoom_changed.emit(self.zoom_percent())

    def zoom_to(self, percent: float, center: Optional[QPointF] = None):
        if not self._fit_scale:
            return
        target = self._fit_scale * percent / 100.0
        c = center or self.viewport().rect().center()
        self.set_zoom_rel(target / self._zoom, c)

    # ================= 标注框 =================
    def load_boxes(self, boxes: List[BBox]):
        W, H = self.image_size()
        keep = {}
        for b in boxes:
            it = self._box_by_id.get(b.id)
            if it:
                it.box = b
                it.update_label()
            else:
                it = BoxItem(b, W, H)
                self._scene.addItem(it)
                self._box_by_id[b.id] = it
            keep[b.id] = it
        for bid, it in list(self._box_by_id.items()):
            if bid not in keep:
                self._scene.removeItem(it)
                del self._box_by_id[bid]
        self._boxes = list(keep.values())

    def clear_selection(self):
        for it in self._boxes:
            it.setSelected(False)
        self.box_selected.emit(None)

    def box_moved(self, box: BBox):
        self.box_edited.emit(box)

    def edit_box(self, box: BBox):
        self.request_annotate.emit(box, QPointF())

    def remove_selected(self):
        ids = [it.box.id for it in self._boxes if it.isSelected()]
        for i in ids:
            it = self._box_by_id.pop(i, None)
            if it:
                self._scene.removeItem(it)
        self._boxes = [b for b in self._boxes if b.box.id not in ids]
        for i in ids:
            self.box_deleted.emit(i)

    def select_box(self, box_id: int):
        it = self._box_by_id.get(box_id)
        if it:
            self.clear_selection()
            it.setSelected(True)
            self.centerOn(it)

    # ================= 事件 =================
    def wheelEvent(self, e: QWheelEvent):
        if self._panning or (e.buttons() & Qt.MiddleButton):
            # 按住滚轮 -> 平移页面（上下 + 左右）
            deg = e.angleDelta()
            self.horizontalScrollBar().setValue(
                self.horizontalScrollBar().value() - deg.x() - deg.y() * 0.6)
            self.verticalScrollBar().setValue(
                self.verticalScrollBar().value() - deg.y() + deg.x() * 0.6)
            self.page_panned.emit()
            e.accept()
            return
        if e.modifiers() & Qt.ControlModifier:
            f = 1.25 if e.angleDelta().y() > 0 else 0.8
        else:
            steps = e.angleDelta().y() / 120.0
            f = 1.12 ** steps if steps else (1.12 if e.angleDelta().x() > 0 else 0.89)
        self.set_zoom_rel(f, e.position())
        e.accept()

    def mousePressEvent(self, e: QMouseEvent):
        if e.button() == Qt.MiddleButton:
            self._panning = True
            self._last = e.position()
            self.setCursor(QCursor(Qt.ClosedHandCursor))
            e.accept()
            return
        if e.button() == Qt.LeftButton and (self._space_pan or e.modifiers() & Qt.ControlModifier):
            self._space_pan = True
            self._panning = True
            self._last = e.position()
            self.setCursor(QCursor(Qt.ClosedHandCursor))
            e.accept()
            return
        if e.button() == Qt.LeftButton and self._img is not None:
            sp = self.mapToScene(e.position().toPoint())
            hit = self._scene.itemAt(sp, self.transform())
            if isinstance(hit, BoxItem):
                super().mousePressEvent(e)
                self.box_selected.emit(hit.box)
                return
            # 开始框选
            self._rubber = True
            self._rubber_start = sp
            if self._rubber_item:
                self._scene.removeItem(self._rubber_item)
            self._rubber_item = QGraphicsRectItem(QRectF(sp, sp))
            self._rubber_item.setPen(QPen(QColor("#00d3a7"), 2, Qt.DashLine))
            self._rubber_item.setBrush(QBrush(QColor(0, 211, 167, 45)))
            self._rubber_item.setZValue(20)
            self._scene.addItem(self._rubber_item)
            self.clear_selection()
            e.accept()
            return
        if e.button() == Qt.RightButton:
            sp = self.mapToScene(e.position().toPoint())
            it = self._scene.itemAt(sp, self.transform())
            self._show_context_menu(e.globalPosition().toPoint(), sp,
                                    it if isinstance(it, BoxItem) else None)
            e.accept()
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e: QMouseEvent):
        if self._panning:
            d = e.position() - self._last
            self._last = e.position()
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - d.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - d.y())
            self.page_panned.emit()
            e.accept()
            return
        if self._rubber and self._rubber_item:
            sp = self.mapToScene(e.position().toPoint())
            r = QRectF(self._rubber_start, sp).normalized()
            W, H = self.image_size()
            r = r.intersected(QRectF(0, 0, W, H))
            self._rubber_item.setRect(r)
            e.accept()
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e: QMouseEvent):
        if e.button() == Qt.MiddleButton and self._panning:
            self._panning = False
            self.setCursor(QCursor(Qt.ArrowCursor))
            e.accept()
            return
        if e.button() == Qt.LeftButton and self._space_pan:
            self._space_pan = False
            self._panning = False
            self.setCursor(QCursor(Qt.ArrowCursor))
            e.accept()
            return
        if e.button() == Qt.LeftButton and self._rubber:
            self._rubber = False
            r = self._rubber_item.rect() if self._rubber_item else QRectF()
            if self._rubber_item:
                self._scene.removeItem(self._rubber_item)
                self._rubber_item = None
            W, H = self.image_size()
            if r.width() >= 2 and r.height() >= 2 and W > 1:
                box = BBox(id=-1, page=-1,
                           x=max(0.0, r.x() / W), y=max(0.0, r.y() / H),
                           w=min(1.0, r.width() / W), h=min(1.0, r.height() / H))
                self.request_annotate.emit(box, e.position())
            e.accept()
            return
        super().mouseReleaseEvent(e)

    def mouseDoubleClickEvent(self, e: QMouseEvent):
        if e.button() == Qt.LeftButton:
            self.fit_page()
            e.accept()
            return
        super().mouseDoubleClickEvent(e)

    def keyPressEvent(self, e: QKeyEvent):
        if e.key() == Qt.Key_Space and not e.isAutoRepeat():
            self._space_pan = True
            self.setCursor(QCursor(Qt.OpenHandCursor))
            e.accept()
            return
        if e.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            self.remove_selected()
            e.accept()
            return
        if e.key() == Qt.Key_0 and e.modifiers() & Qt.ControlModifier:
            self.fit_page()
            e.accept()
            return
        super().keyPressEvent(e)

    def keyReleaseEvent(self, e: QKeyEvent):
        if e.key() == Qt.Key_Space and not e.isAutoRepeat():
            self._space_pan = False
            if not self._panning:
                self.setCursor(QCursor(Qt.ArrowCursor))
            e.accept()
            return
        super().keyReleaseEvent(e)

    # ================= 右键菜单 =================
    def _show_context_menu(self, gpos, sp: QPointF, item: Optional[BoxItem]):
        menu = QMenu(self)
        W, H = self.image_size()
        if item is not None:
            b = item.box
            menu.addAction(f"编辑标注：{b.char or '（未标注）'}",
                           lambda: self.request_annotate.emit(b, QPointF()))
            menu.addAction("复制 Unicode：%s" % (b.char and hex(ord(b.char)) or "-"),
                           lambda: self._copy(b.char))
            menu.addSeparator()
            menu.addAction("删除该标注框", lambda: (self.box_deleted.emit(b.id),
                                               self._drop(b.id)))
            menu.addSeparator()
        else:
            menu.addAction("在此处新建标注框…",
                           lambda: self._new_at(sp))
            menu.addAction("标注这一整页为单字…",
                           lambda: self._new_full_page())
            menu.addSeparator()
        menu.addAction("恢复大图（适应页面）  Ctrl+0", self.fit_page)
        menu.addAction("放大 25%", lambda: self.zoom_to(self.zoom_percent() * 1.25))
        menu.addAction("缩小 20%", lambda: self.zoom_to(self.zoom_percent() * 0.8))
        menu.addSeparator()
        menu.addAction("清除本页选择", self.clear_selection)
        menu.exec(gpos)

    def _new_at(self, sp: QPointF):
        W, H = self.image_size()
        box = BBox(id=-1, page=-1,
                   x=max(0.0, (sp.x() - 60) / W), y=max(0.0, (sp.y() - 60) / H),
                   w=min(1.0, 120 / W), h=min(1.0, 120 / H))
        self.request_annotate.emit(box, QPointF())

    def _new_full_page(self):
        box = BBox(id=-1, page=-1, x=0.02, y=0.02, w=0.96, h=0.96)
        self.request_annotate.emit(box, QPointF())

    def _drop(self, box_id: int):
        it = self._box_by_id.pop(box_id, None)
        if it:
            self._scene.removeItem(it)
        self._boxes = [b for b in self._boxes if b.box.id != box_id]

    @staticmethod
    def _copy(txt: str):
        if txt:
            QApplication.clipboard().setText(txt)
