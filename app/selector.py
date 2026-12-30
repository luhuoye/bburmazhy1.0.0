from PySide6.QtCore import Qt, QRectF, Signal, QPointF
from PySide6.QtGui import QPen, QColor, QPixmap, QImage
from PySide6.QtWidgets import QGraphicsView, QGraphicsScene

def pixmap(image):
    im=image.convert('RGBA'); raw=im.tobytes('raw','RGBA')
    return QPixmap.fromImage(QImage(raw,im.width,im.height,im.width*4,QImage.Format_RGBA8888).copy())

class BoxSelector(QGraphicsView):
    selected=Signal(object)
    saved_double_clicked=Signal(object)
    saved_context=Signal(object)
    def __init__(self):
        super().__init__(); self.setScene(QGraphicsScene(self)); self.image=None
        self.start=None; self.rect_item=None; self.pan=None; self.zoomed=False
        self.setAlignment(Qt.AlignCenter); self.setFocusPolicy(Qt.StrongFocus)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorViewCenter)
    def show_image(self,image):
        self.scene().clear(); self.saved_items=[]; self.image=image; self.start=None; self.rect_item=None; self.pan=None
        self.scene().addPixmap(pixmap(image)); self.image_rect=QRectF(0,0,image.width,image.height)
        self.setSceneRect(self.image_rect.adjusted(-1000000,-1000000,1000000,1000000))
        self.zoomed=False; self.fit_page()
    def show_saved_boxes(self, boxes):
        for item in getattr(self, 'saved_items', []):
            self.scene().removeItem(item)
        self.saved_items = []
        if not self.image: return
        pen = QPen(QColor('#00b85a')); pen.setWidth(2); pen.setCosmetic(True)
        for char, box in boxes:
            x1,y1,x2,y2 = box
            r = QRectF(x1,y1,x2-x1,y2-y1).intersected(self.image_rect)
            if r.isEmpty(): continue
            item = self.scene().addRect(r, pen)
            item.setZValue(5); item.setToolTip(char + '（已框选）'); item.sample_box=tuple(box)
            item.setAcceptedMouseButtons(Qt.NoButton)
            self.saved_items.append(item)
    def fit_page(self):
        if self.image:
            self.resetTransform(); self.fitInView(self.image_rect,Qt.KeepAspectRatio)
    def resizeEvent(self,e):
        super().resizeEvent(e)
        if self.image and not self.zoomed: self.fit_page()
    def wheelEvent(self,e):
        if not self.image: return super().wheelEvent(e)
        delta=e.angleDelta().y()
        if delta:
            factor=1.2**(delta/120); scale=self.transform().m11()
            if 0.001<=scale*factor<=16:
                self.zoomed=True; self.scale(factor,factor)
        e.accept()
    def point(self,e):
        p=self.mapToScene(e.position().toPoint()); r=self.image_rect
        return QPointF(max(r.left(),min(r.right(),p.x())),max(r.top(),min(r.bottom(),p.y())))
    def _normal_press(self,e):
        if self.image and e.button()==Qt.MiddleButton:
            self.pan=e.position().toPoint(); self.setCursor(Qt.ClosedHandCursor); e.accept(); return
        if self.image and e.button()==Qt.LeftButton:
            if self.rect_item: self.scene().removeItem(self.rect_item)
            self.setFocus(); self.start=self.point(e)
            pen=QPen(QColor('red')); pen.setWidth(0); pen.setCosmetic(True)
            self.rect_item=self.scene().addRect(QRectF(self.start,self.start),pen)
            self.rect_item.setZValue(10); e.accept(); return
        super().mousePressEvent(e)
    def mouseMoveEvent(self,e):
        if self.pan is not None:
            p=e.position().toPoint(); d=p-self.pan; self.pan=p
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value()-d.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value()-d.y()); e.accept(); return
        if self.start is not None and self.rect_item:
            self.rect_item.setRect(QRectF(self.start,self.point(e)).normalized()); e.accept(); return
        super().mouseMoveEvent(e)
    def mouseReleaseEvent(self,e):
        if e.button()==Qt.MiddleButton and self.pan is not None:
            self.pan=None; self.unsetCursor(); e.accept(); return
        if e.button()==Qt.LeftButton and self.start is not None:
            self.rect_item.setRect(QRectF(self.start,self.point(e)).normalized()); self.start=None; e.accept(); return
        super().mouseReleaseEvent(e)
    def saved_box_at(self,e):
        pos=self.mapToScene(e.position().toPoint())
        for item in reversed(getattr(self,'saved_items',[])):
            if item.rect().contains(pos): return item.sample_box
        return None
    def mousePressEvent(self,e):
        if self.image and e.button()==Qt.RightButton:
            box=self.saved_box_at(e)
            if box is not None:
                self.saved_context.emit(box); e.accept(); return
        return self._normal_press(e)
    def mouseDoubleClickEvent(self,e):
        if self.image and e.button()==Qt.RightButton:
            box=self.saved_box_at(e)
            if box is not None: self.saved_double_clicked.emit(box)
            e.accept(); return
        if self.image and e.button()==Qt.LeftButton:
            if self.rect_item: self.scene().removeItem(self.rect_item); self.rect_item=None
            self.start=None; self.zoomed=False; self.fit_page(); e.accept(); return
        super().mouseDoubleClickEvent(e)
    def keyPressEvent(self,e):
        if e.key() in (Qt.Key_Return,Qt.Key_Enter) and self.rect_item:
            r=self.rect_item.rect().toAlignedRect().intersected(self.image_rect.toAlignedRect())
            if r.width()>0 and r.height()>0:
                self.selected.emit((r.x(),r.y(),r.x()+r.width(),r.y()+r.height()))
                if self.rect_item: self.scene().removeItem(self.rect_item); self.rect_item=None
            return
        if e.key()==Qt.Key_Escape and self.rect_item:
            self.scene().removeItem(self.rect_item); self.rect_item=None; self.start=None; return
        super().keyPressEvent(e)
