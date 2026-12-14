# -*- coding: utf-8 -*-
"""文档模型：PDF / 图片目录 -> 页（Page）
页渲染带缓存；PDF 使用 PyMuPDF(fitz)，若缺失则退回 pypdf+pdf2image 提示。
"""
import os
from dataclasses import dataclass, field
from typing import List, Optional, Dict

from PySide6.QtCore import QObject, Signal, QThread, QSize, Qt
from PySide6.QtGui import QImage, QPixmap

IMG_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp", ".gif"}

@dataclass
class Page:
    index: int                 # 全局页序号（0 起）
    label: str                 # 显示名
    source: str                # 来源文件绝对路径
    file_index: int = 0        # 第几个导入文件
    local_index: int = 0       # 文件内页序
    size: QSize = field(default_factory=lambda: QSize(1, 1))
    thumb: Optional[QPixmap] = None
    _img: Optional[QImage] = field(default=None, repr=False)

    def image(self) -> Optional[QImage]:
        return self._img

    def pixmap(self) -> Optional[QPixmap]:
        if self._img is None:
            return None
        return QPixmap.fromImage(self._img)

class _PdfBackend:
    def __init__(self, path: str):
        global fitz
        try:
            import pymupdf as _m
        except ImportError:                 # pragma: no cover
            import fitz as _m
        globals()["fitz"] = _m
        self.doc = fitz.open(path)
        self.path = path

    def count(self) -> int:
        return self.doc.page_count

    def render(self, i: int, zoom: float) -> QImage:
        page = self.doc.load_page(i)
        mat = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat, alpha=False)
        fmt = QImage.Format_RGB888
        img = QImage(pix.samples, pix.width, pix.height, pix.stride, fmt)
        return img.copy()   # 脱离 pix 生命周期

    def page_size(self, i: int):
        r = self.doc.load_page(i).rect
        return QSize(int(r.width), int(r.height))

class Document(QObject):
    loaded = Signal(int)          # 页数
    progress = Signal(int, int)   # 当前, 总数
    error = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.pages: List[Page] = []
        self._backends: Dict[int, _PdfBackend] = {}
        self._cache: Dict[int, QImage] = {}
        self._cache_order: List[int] = []
        self.cache_limit = 6

    # ---------- 载入 ----------
    def clear(self):
        self._backends.clear()
        self._cache.clear()
        self._cache_order.clear()
        self.pages.clear()

    def add_paths(self, paths: List[str]) -> int:
        base = len(self.pages)
        for fi, p in enumerate(paths):
            fi = len(self._backends) + fi
            ext = os.path.splitext(p)[1].lower()
            try:
                if ext == ".pdf":
                    be = _PdfBackend(p)
                    self._backends[len(self.pages)] = be
                    n = be.count()
                    for k in range(n):
                        self.pages.append(Page(
                            index=len(self.pages),
                            label=f"{os.path.basename(p)} · 第{k+1}页",
                            source=p, file_index=len(self._backends) - 1,
                            local_index=k, size=be.page_size(k)))
                elif ext in IMG_EXTS:
                    img = QImage(p)
                    if img.isNull():
                        raise RuntimeError("无法解码图片")
                    self.pages.append(Page(
                        index=len(self.pages), label=os.path.basename(p),
                        source=p, file_index=-1, local_index=0,
                        size=img.size(), _img=img))
                else:
                    self.error.emit(f"不支持的文件类型：{os.path.basename(p)}")
            except Exception as e:
                self.error.emit(f"载入失败 {os.path.basename(p)}：{e}")
        self.loaded.emit(len(self.pages) - base)
        return len(self.pages)

    # ---------- 渲染 ----------
    def _backend_for(self, page: Page) -> Optional[_PdfBackend]:
        # file_index -> backend（key 为该文件首页的全局序号）
        for key, be in self._backends.items():
            if be.path == page.source:
                return be
        return None

    def render(self, idx: int, zoom: float = 2.0) -> Optional[QImage]:
        if not (0 <= idx < len(self.pages)):
            return None
        page = self.pages[idx]
        if page._img is not None and page.source.lower().endswith(tuple(IMG_EXTS)):
            return page._img
        key = (idx, round(zoom, 2))
        if key in self._cache:
            self._touch(key)
            return self._cache[key]
        be = self._backend_for(page)
        if be is None:
            return page._img
        try:
            img = be.render(page.local_index, zoom)
        except Exception as e:
            self.error.emit(f"渲染第 {idx+1} 页失败：{e}")
            return None
        self._cache[key] = img
        self._touch(key)
        if len(self._cache) > self.cache_limit:
            oldest = self._cache_order.pop(0)
            self._cache.pop(oldest, None)
        page.size = QSize(img.width(), img.height())
        return img

    def _touch(self, key):
        if key in self._cache_order:
            self._cache_order.remove(key)
        self._cache_order.append(key)

    def thumb_of(self, idx: int, width: int = 150) -> Optional[QPixmap]:
        page = self.pages[idx]
        if page.thumb is not None and page.thumb.width() >= width - 2:
            return page.thumb
        src = self.render(idx, 1.0) if page._img is None else page._img
        if src is None:
            return None
        pm = QPixmap.fromImage(src).scaledToWidth(
            width, Qt.SmoothTransformation)
        page.thumb = pm
        return pm

class ThumbLoader(QThread):
    """后台生成缩略图，避免大 PDF 卡界面"""
    one = Signal(int, object)

    def __init__(self, doc: Document, indices: List[int], width: int, parent=None):
        super().__init__(parent)
        self.doc, self.indices, self.width = doc, list(indices), width
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        for i in self.indices:
            if self._stop:
                break
            pm = self.doc.thumb_of(i, self.width)
            self.one.emit(i, pm)
            self.msleep(1)
