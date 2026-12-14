# -*- coding: utf-8 -*-
"""标注数据模型
一个标注框(BBox) = 某页上的一次框选 -> 认定为一个彝文字符。
坐标统一用「归一化相对坐标」(0~1) 存储，换 DPI / 缩放比例不会错位。
持久化：工程目录 annotations.json
"""
import os
import json
import time
from dataclasses import dataclass, field, asdict
from typing import List, Optional, Dict, Any

@dataclass
class BBox:
    id: int
    page: int                 # 页序号（0 起）
    x: float                  # 归一化左上
    y: float
    w: float
    h: float
    char: str = ""            # 标注的彝文（空=未标注）
    note: str = ""            # 备注/释义
    ts: float = field(default_factory=time.time)

    def rect_px(self, img_w: int, img_h: int):
        return (int(self.x * img_w), int(self.y * img_h),
                int(self.w * img_w), int(self.h * img_h))

@dataclass
class PageStat:
    page: int
    total: int = 0            # 框总数
    labeled: int = 0          # 已标注数

class AnnotationStore:
    VERSION = 1

    def __init__(self):
        self.boxes: List[BBox] = []
        self._next_id = 1
        self.path: Optional[str] = None
        self.dirty = False

    # ---------- 增删改 ----------
    def add(self, page: int, x: float, y: float, w: float, h: float,
            char: str = "", note: str = "") -> BBox:
        b = BBox(id=self._next_id, page=page, x=x, y=y, w=w, h=h,
                 char=char, note=note)
        self._next_id += 1
        self.boxes.append(b)
        self.dirty = True
        return b

    def remove(self, box_id: int) -> bool:
        for i, b in enumerate(self.boxes):
            if b.id == box_id:
                self.boxes.pop(i)
                self.dirty = True
                return True
        return False

    def set_char(self, box_id: int, char: str, note: str = None):
        for b in self.boxes:
            if b.id == box_id:
                b.char = char
                if note is not None:
                    b.note = note
                b.ts = time.time()
                self.dirty = True
                return b
        return None

    # ---------- 查询 ----------
    def by_page(self, page: int) -> List[BBox]:
        return [b for b in self.boxes if b.page == page]

    def by_char(self, char: str) -> List[BBox]:
        return [b for b in self.boxes if b.char == char]

    def page_stat(self, page: int) -> PageStat:
        bs = self.by_page(page)
        return PageStat(page=page, total=len(bs),
                        labeled=sum(1 for b in bs if b.char))

    def char_count_on_page(self, page: int) -> Dict[str, int]:
        d: Dict[str, int] = {}
        for b in self.by_page(page):
            if b.char:
                d[b.char] = d.get(b.char, 0) + 1
        return d

    def chars_on_page(self, page: int) -> List[str]:
        """按阅读顺序（先上后下、先左后右）返回该页已标注文字"""
        bs = [b for b in self.by_page(page) if b.char]
        bs.sort(key=lambda b: (round(b.y, 3), b.x))
        return [b.char for b in bs]

    def labeled_chars(self) -> List[str]:
        return sorted({b.char for b in self.boxes if b.char})

    def stats(self) -> Dict[str, Any]:
        return {
            "boxes": len(self.boxes),
            "labeled": sum(1 for b in self.boxes if b.char),
            "chars": len(self.labeled_chars()),
        }

    # ---------- 持久化 ----------
    def save(self, path: Optional[str] = None):
        p = path or self.path
        if not p:
            return False
        os.makedirs(os.path.dirname(p), exist_ok=True)
        data = {"version": self.VERSION, "next_id": self._next_id,
                "boxes": [{**asdict(b), "id": b.id} for b in self.boxes]}
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, p)
        self.path = p
        self.dirty = False
        return True

    def load(self, path: str) -> int:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        self.boxes = [BBox(**d) for d in data.get("boxes", [])]
        self._next_id = data.get("next_id", max([b.id for b in self.boxes], default=0) + 1)
        self.path = path
        self.dirty = False
        return len(self.boxes)
