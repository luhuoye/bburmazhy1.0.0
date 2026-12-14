from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Dict, List, Tuple

from PySide6.QtGui import QPixmap

from core.pdf_loader import PageSource, render_page_qimage, qimage_to_pixmap
from utils.image_cropper import crop_pixmap_rect


@dataclass
class CharAnnotation:
    ann_id: str
    page_index: int
    x: float
    y: float
    w: float
    h: float
    char: str
    pinyin: str
    hex_code: str


@dataclass
class ProjectState:
    pages: List[PageSource] = field(default_factory=list)
    annotations: List[CharAnnotation] = field(default_factory=list)
    grid_rows: int = 3
    grid_cols: int = 5


class ProjectManager:
    def __init__(self) -> None:
        self.state = ProjectState()
        self._page_pixmap_cache: Dict[int, QPixmap] = {}

    def add_pages(self, new_pages: List[PageSource]) -> None:
        self.state.pages.extend(new_pages)
        for i, p in enumerate(self.state.pages):
            p.page_index = i

    def get_page_pixmap(self, page_index: int, dpi: int = 180) -> QPixmap:
        if page_index in self._page_pixmap_cache:
            return self._page_pixmap_cache[page_index]
        if page_index < 0 or page_index >= len(self.state.pages):
            return QPixmap()
        qimg = render_page_qimage(self.state.pages[page_index], dpi=dpi)
        pm = qimage_to_pixmap(qimg)
        self._page_pixmap_cache[page_index] = pm
        return pm

    def get_annotations_for_page(self, page_index: int) -> List[CharAnnotation]:
        return [a for a in self.state.annotations if a.page_index == page_index]

    def get_annotations_for_char(self, ch: str) -> List[CharAnnotation]:
        return [a for a in self.state.annotations if a.char == ch]

    def add_or_update_annotation(self, ann: CharAnnotation) -> None:
        for idx, existing in enumerate(self.state.annotations):
            if existing.ann_id == ann.ann_id:
                self.state.annotations[idx] = ann
                return
        self.state.annotations.append(ann)

    def remove_annotation(self, ann_id: str) -> None:
        self.state.annotations = [a for a in self.state.annotations if a.ann_id != ann_id]

    def page_stats(self, page_index: int) -> Tuple[int, List[CharAnnotation]]:
        anns = self.get_annotations_for_page(page_index)
        return len(anns), anns

    def char_stats(self, ch: str) -> Tuple[int, List[Tuple[int, int]]]:
        anns = self.get_annotations_for_char(ch)
        per_page: Dict[int, int] = {}
        for a in anns:
            page_num_1based = a.page_index + 1
            per_page[page_num_1based] = per_page.get(page_num_1based, 0) + 1
        ordered = sorted(per_page.items(), key=lambda item: item[0])
        return len(anns), ordered

    def get_cropped_samples_for_char(self, ch: str) -> List[Tuple[CharAnnotation, QPixmap]]:
        samples: List[Tuple[CharAnnotation, QPixmap]] = []
        for ann in self.get_annotations_for_char(ch):
            page_pm = self.get_page_pixmap(ann.page_index)
            if not page_pm.isNull():
                crop_pm = crop_pixmap_rect(page_pm, ann.x, ann.y, ann.w, ann.h)
                samples.append((ann, crop_pm))
        return samples

    def save_project(self, json_path: str) -> None:
        payload = {
            "version": "1.0.0",
            "grid_rows": self.state.grid_rows,
            "grid_cols": self.state.grid_cols,
            "pages": [asdict(p) for p in self.state.pages],
            "annotations": [asdict(a) for a in self.state.annotations],
        }
        Path(json_path).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def load_project(self, json_path: str) -> None:
        data = json.loads(Path(json_path).read_text(encoding="utf-8"))
        self._page_pixmap_cache.clear()
        pages = [PageSource(**p) for p in data.get("pages", [])]
        anns = [CharAnnotation(**a) for a in data.get("annotations", [])]
        self.state = ProjectState(
            pages=pages,
            annotations=anns,
            grid_rows=max(1, int(data.get("grid_rows", 3))),
            grid_cols=max(1, int(data.get("grid_cols", 5))),
        )
