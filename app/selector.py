from PySide6.QtCore import Qt, QRectF, Signal
from PySide6.QtGui import QPen, QColor, QPixmap, QImage
from PySide6.QtWidgets import QGraphicsView, QGraphicsScene

def pixmap(image):
    im = image.convert('RGBA'); raw = im.tobytes('raw','RGBA')
    return QPixmap.fromImage(QImage(raw, im.width, im.height, im.width*4, QImage.Format_RGBA8888).copy())

class BoxSelector(QGraphicsView):
    selected = Signal(object)
    def __init__(self):
        super().__init__(); self.setScene(QGraphicsScene(self)); self.image = None; self.enabled = False; self.start = None; self.rect_item = None
        self.setAlignment(Qt.AlignCenter)
        self.zoomed = False
        self.setFocusPolicy(Qt.StrongFocus)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorViewCenter)
        self.setMouseTracking(True)
    def show_image(self, image):
        self.scene().clear(); self.image = image; self.start = None; self.rect_item = None
        self.scene().addPixmap(pixmap(image)); self.scene().setSceneRect(0,0,image.width,image.height)
        self.zoomed = False
        self.fit_page()
    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.image and not self.zoomed: self.fit_page()
    def fit_page(self):
        if self.image:
            self.resetTransform()
            self.fitInView(self.sceneRect(), Qt.KeepAspectRatio)

    def wheelEvent(self, e):
        if not self.image:
            return super().wheelEvent(e)
        delta = e.angleDelta().y()
        if delta:
            factor = 1.2 ** (delta / 120.0)
            scale = self.transform().m11()
            if 0.01 <= scale * factor <= 16:
                self.zoomed = True
                self.scale(factor, factor)
        e.accept()

    def point(self, e):
        p = self.mapToScene(e.position().toPoint()); r = self.sceneRect()
        return type(p)(max(r.left(),min(r.right(),p.x())), max(r.top(),min(r.bottom(),p.y())))
    def mousePressEvent(self,e):
        if self.enabled and self.image and e.button()==Qt.LeftButton:
            if self.rect_item: self.scene().removeItem(self.rect_item)
            self.setFocus()
            self.start = self.point(e); self.rect_item = self.scene().addRect(QRectF(self.start,self.start),QPen(QColor('red'),2)); return
        super().mousePressEvent(e)
    def mouseMoveEvent(self,e):
        if self.start is not None and self.rect_item:
            self.rect_item.setRect(QRectF(self.start,self.point(e)).normalized()); return
        super().mouseMoveEvent(e)
    def mouseReleaseEvent(self,e):
        if self.start is not None:
            self.rect_item.setRect(QRectF(self.start,self.point(e)).normalized()); self.start = None; return
        super().mouseReleaseEvent(e)
    def keyPressEvent(self,e):
        if self.enabled and e.key() in (Qt.Key_Return,Qt.Key_Enter) and self.rect_item:
            r=self.rect_item.rect().toAlignedRect().intersected(self.sceneRect().toAlignedRect())
            if r.width()>0 and r.height()>0: self.selected.emit((r.x(),r.y(),r.x()+r.width(),r.y()+r.height()))
            return
        super().keyPressEvent(e)
