from PySide6.QtGui import QPixmap


def crop_pixmap_rect(pixmap: QPixmap, nx: float, ny: float, nw: float, nh: float) -> QPixmap:
    w = pixmap.width()
    h = pixmap.height()
    if w <= 0 or h <= 0:
        return QPixmap()

    x = max(0, min(w - 1, int(nx * w)))
    y = max(0, min(h - 1, int(ny * h)))
    cw = max(1, min(w - x, int(nw * w)))
    ch = max(1, min(h - y, int(nh * h)))
    return pixmap.copy(x, y, cw, ch)
