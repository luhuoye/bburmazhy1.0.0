from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import List

import fitz
from PySide6.QtGui import QImage, QPixmap


@dataclass
class PageSource:
    page_index: int
    display_name: str
    source_type: str
    file_path: str
    pdf_page_num: int | None = None
    width: int = 0
    height: int = 0


def qimage_to_pixmap(qimg: QImage) -> QPixmap:
    return QPixmap.fromImage(qimg)


def render_page_qimage(page_src: PageSource, dpi: int = 180) -> QImage:
    if page_src.source_type == "pdf" and page_src.pdf_page_num is not None:
        doc = fitz.open(page_src.file_path)
        try:
            page = doc[page_src.pdf_page_num]
            zoom = dpi / 72.0
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
            fmt = QImage.Format.Format_RGB888
            img = QImage(pix.samples, pix.width, pix.height, pix.stride, fmt)
            return img.copy()
        finally:
            doc.close()

    return QImage(page_src.file_path)


def render_thumbnail_pixmap(page_src: PageSource, max_w: int = 160, max_h: int = 210) -> QPixmap:
    if page_src.source_type == "pdf" and page_src.pdf_page_num is not None:
        doc = fitz.open(page_src.file_path)
        try:
            page = doc[page_src.pdf_page_num]
            rect = page.rect
            scale = min(max_w / max(rect.width, 1), max_h / max(rect.height, 1), 1.0)
            pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
            img = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888)
            return QPixmap.fromImage(img.copy())
        finally:
            doc.close()

    pm = QPixmap(page_src.file_path)
    if pm.isNull():
        return QPixmap(max_w, max_h)
    return pm.scaled(max_w, max_h)


def collect_pages_from_paths(paths: List[str], start_index: int = 0) -> List[PageSource]:
    result: List[PageSource] = []
    idx = start_index
    image_exts = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}

    for p in paths:
        path_obj = Path(p)
        if not path_obj.exists():
            continue
        ext = path_obj.suffix.lower()
        if ext == ".pdf":
            doc = fitz.open(str(path_obj))
            try:
                for pno in range(len(doc)):
                    page = doc[pno]
                    result.append(
                        PageSource(
                            page_index=idx,
                            display_name=f"{path_obj.stem} [P{pno + 1}]",
                            source_type="pdf",
                            file_path=str(path_obj),
                            pdf_page_num=pno,
                            width=int(page.rect.width),
                            height=int(page.rect.height),
                        )
                    )
                    idx += 1
            finally:
                doc.close()
        elif ext in image_exts:
            qimg = QImage(str(path_obj))
            result.append(
                PageSource(
                    page_index=idx,
                    display_name=path_obj.name,
                    source_type="image",
                    file_path=str(path_obj),
                    pdf_page_num=None,
                    width=qimg.width(),
                    height=qimg.height(),
                )
            )
            idx += 1

    return result
