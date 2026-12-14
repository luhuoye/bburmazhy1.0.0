# -*- coding: utf-8 -*-
"""右侧 1165 彝文字列表 / 某字的图片网格
模式 A「字表」：全部 1165 字，支持搜索、按声母/韵母/声调筛选，标注过的字高亮。
模式 B「字图」：点击某个字后，显示该字在所有页面被标注的图片，可设置行列数。
  · 滚轮            —— 缩放页面（网格整体缩放）
  · 左键 + 滚轮     —— 改变行列数（最少 1 行 1 列）
  · 左键单击图片    —— 跳到该页并定位标注框
  · 右键图片        —— 查看该图所属页序号、该字在本页数量
  · 右键空白处      —— 设置行列 / 导出该字全部图片
"""
import os
from typing import List, Optional, Dict, Tuple

from PySide6.QtCore import Qt, QSize, QTimer, QRectF, QPointF, Signal, QEvent
from PySide6.QtGui import (QPixmap, QImage, QPainter, QColor, QFont, QBrush,
                           QCursor, QWheelEvent, QMouseEvent, QPen, QAction)
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
                               QLabel, QLineEdit, QPushButton, QComboBox,
                               QScrollArea, QFrame, QMenu, QSpinBox, QSizePolicy,
                               QFileDialog, QToolButton, QApplication, QInputDialog)

from ..core.yitable import get_table, YiChar
from ..core.annotations import AnnotationStore, BBox
from ..core.document import Document

MIN_ROWS, MIN_COLS = 1, 1
MAX_ROWS, MAX_COLS = 20, 20

class _Cell(QFrame):
    """单个字 / 单张图片"""

    def __init__(self, kind: str, parent=None):
        super().__init__(parent)
        self.kind = kind            # 'char' | 'image'
        self.index = -1
        self.payload = None
        self.setFrameShape(QFrame.Box)
        self.setLineWidth(1)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setMinimumSize(40, 40)
        self._hover = False
        self.setAttribute(Qt.WA_Hover, True)
        self._pix: Optional[QPixmap] = None
        self._label = ""

    # ---- 内容 ----
    def set_char(self, c: YiChar, marked: int):
        self.payload = c
        self.index = c.dec
        self._label = c.char
        self._sub = (f"{c.syllable} · {marked}" if marked else c.syllable)
        self._pix = None
        self._marked = marked
        self._update_style()

    def set_image(self, pix: QPixmap, box: BBox, sub: str):
        self.payload = box
        self._pix = pix
        self._label = ""
        self._sub = sub
        self._update_style()

    def _update_style(self):
        if self.kind == "char":
            n = getattr(self, "_marked", 0)
            if n:
                self.setStyleSheet(
                    "_Cell{background:#12332e;border:1px solid #00d3a7;border-radius:5px;}"
                    f"QLabel{{color:{'#00d3a7' if n else '#c9c9d1'};}}")
            else:
                self.setStyleSheet(
                    "_Cell{background:#16171d;border:1px solid #2b2d36;border-radius:5px;}"
                    "QLabel{color:#c9c9d1;}")
        else:
            self.setStyleSheet(
                "_Cell{background:#101116;border:1px solid #2b2d36;border-radius:4px;}"
                "QLabel{color:#9ea0ad;}")

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self.kind == "char" and self.payload is not None:
            p.setPen(QColor("#00d3a7") if getattr(self, "_marked", 0) else QColor("#d7d8e0"))
            f = QFont("YiGlyph")
            f.setPointSize(max(12, int(min(self.width(), self.height()) * 0.46)))
            p.setFont(f)
            p.drawText(self.rect(), Qt.AlignCenter, self.payload.char)
            # 底部拼音 + 计数
            f2 = QFont(); f2.setPointSize(max(6, int(min(self.width(), self.height()) * 0.13)))
            p.setFont(f2)
            p.setPen(QColor("#7f8291"))
            p.drawText(QRectF(0, self.height() - self.height() * 0.24,
                              self.width(), self.height() * 0.22),
                       Qt.AlignCenter, self._sub)
        elif self.kind == "image" and self._pix is not None:
            r = self.rect().adjusted(3, 3, -3, -3)
            pm = self._pix.scaled(r.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            p.drawPixmap(int(r.x() + (r.width() - pm.width()) / 2),
                         int(r.y() + (r.height() - pm.height()) / 2), pm)
            p.setPen(QPen(QColor("#00d3a7"), 1))
            p.setBrush(QColor(0, 211, 167, 60))
            f2 = QFont(); f2.setPointSize(7)
            p.setFont(f2)
            label = self._sub
            w = p.fontMetrics().horizontalAdvance(label) + 8
            p.drawRect(QRectF(r.right() - w, r.top(), w, 14))
            p.setPen(QColor("#04120f"))
            p.drawText(QRectF(r.right() - w, r.top(), w, 14), Qt.AlignCenter, label)
        if self._hover:
            p.setPen(QPen(QColor("#00d3a7"), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRect(self.rect().adjusted(1, 1, -1, -1))

    def enterEvent(self, e):
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self.update()
        super().leaveEvent(e)

class CharGridPanel(QWidget):
    # 外部交互
    open_page = Signal(int, int)          # (page_index, box_id) 跳页定位
    status = Signal(str)
    request_export = Signal(str, list)    # (char, [ (page, box) ... ])

    def __init__(self, doc: Document, store: AnnotationStore, parent=None):
        super().__init__(parent)
        self.doc = doc
        self.store = store
        self.table = get_table()
        self.mode = "char"                # 'char' | 'images'
        self.current_char: Optional[str] = None
        self.rows, self.cols = 8, 6
        self.cell_w, self.cell_h = 74, 92
        self.zoom = 1.0
        self._boxes: List[_Cell] = []
        self._clip: Optional[Tuple[int, int]] = None   # 图片模式：(page, box_id)
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.timeout.connect(self._rebuild)

        root = QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        # ---- 顶部：返回 + 搜索 ----
        top = QHBoxLayout()
        self.btn_back = QToolButton()
        self.btn_back.setText("← 字表")
        self.btn_back.setToolTip("返回 1165 彝文字总表")
        self.btn_back.setCursor(Qt.PointingHandCursor)
        self.btn_back.clicked.connect(self.show_char_table)
        self.btn_back.setVisible(False)
        top.addWidget(self.btn_back)

        self.search = QLineEdit()
        self.search.setPlaceholderText("搜索：ꆈ / U+A188 / A188 / 41352 / nuo / nyip …")
        self.search.textChanged.connect(lambda _: self._debounce.start(140))
        top.addWidget(self.search, 1)

        self.cb_ini = QComboBox()
        self.cb_ini.addItem("声母", "")
        for i in self.table.initials():
            self.cb_ini.addItem(i, i)
        self.cb_ini.setToolTip("按声母筛选")
        self.cb_ini.currentIndexChanged.connect(self._rebuild)
        top.addWidget(self.cb_ini)

        self.cb_tone = QComboBox()
        self.cb_tone.addItem("声调", "")
        for t, n in (("T", "T 高"), ("X", "X 次高"), ("P", "P 紧喉"), ("", "中平")):
            self.cb_tone.addItem(n, t)
        self.cb_tone.currentIndexChanged.connect(self._rebuild)
        top.addWidget(self.cb_tone)
        root.addLayout(top)

        # ---- 图片模式：行列设置 ----
        self.rc_bar = QWidget()
        rcl = QHBoxLayout(self.rc_bar)
        rcl.setContentsMargins(0, 0, 0, 0)
        rcl.addWidget(QLabel("行"))
        self.sp_row = QSpinBox(); self.sp_row.setRange(MIN_ROWS, MAX_ROWS); self.sp_row.setValue(self.rows)
        rcl.addWidget(self.sp_row)
        rcl.addWidget(QLabel("列"))
        self.sp_col = QSpinBox(); self.sp_col.setRange(MIN_COLS, MAX_COLS); self.sp_col.setValue(self.cols)
        rcl.addWidget(self.sp_col)
        self.btn_fit = QPushButton("适应宽度")
        self.btn_fit.setToolTip("按面板宽度自动计算列数")
        self.btn_fit.clicked.connect(self._fit_cols)
        rcl.addWidget(self.btn_fit)
        self.btn_export = QPushButton("导出本字图片")
        self.btn_export.clicked.connect(self._export_current)
        rcl.addWidget(self.btn_export)
        rcl.addStretch(1)
        self.lbl_zoom = QLabel("100%")
        self.lbl_zoom.setStyleSheet("color:#7f8291;")
        rcl.addWidget(self.lbl_zoom)
        self.rc_bar.setVisible(False)
        self.sp_row.valueChanged.connect(self._rc_changed)
        self.sp_col.valueChanged.connect(self._rc_changed)
        root.addWidget(self.rc_bar)

        self.head = QLabel("1165 彝文字")
        self.head.setStyleSheet("color:#9ea0ad;font-size:11px;")
        root.addWidget(self.head)

        # ---- 滚动区 + 网格 ----
        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.area.setFrameShape(QFrame.NoFrame)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.area.viewport().installEventFilter(self)
        self.host = QWidget()
        self.host.setStyleSheet("background:#12131a;")
        self.grid = QGridLayout(self.host)
        self.grid.setContentsMargins(8, 8, 8, 8)
        self.grid.setSpacing(6)
        self.area.setWidget(self.host)
        root.addWidget(self.area, 1)

        self.foot = QLabel("左键单击=选中/跳转　右键=详情　左键+滚轮=改行列　滚轮=缩放")
        self.foot.setStyleSheet("color:#6d6f7c;font-size:11px;")
        root.addWidget(self.foot)

        self.area.installEventFilter(self)
        self.area.viewport().setMouseTracking(True)
        self._pan = False
        self._last = QPointF()
        self.show_char_table()

    # ================= 模式切换 =================
    def show_char_table(self):
        self.mode = "char"
        self.current_char = None
        self.btn_back.setVisible(False)
        self.rc_bar.setVisible(False)
        self.search.setPlaceholderText("搜索：ꆈ / U+A188 / A188 / 41352 / nuo / nyip …")
        self.head.setText("1165 彝文字（点击看该字全部图片）")
        self._rebuild()

    def show_char_images(self, ch: str):
        self.mode = "images"
        self.current_char = ch
        self.btn_back.setVisible(True)
        self.rc_bar.setVisible(True)
        c = self.table.by_char.get(ch)
        title = f"{ch}　{c.syllable if c else ''}　{c.code if c else ''}"
        boxes = self.store.by_char(ch)
        self.head.setText(f"{title}　—　共 {len(boxes)} 张图片（{len(set(b.page for b in boxes))} 页）")
        self.search.setText(ch)
        self.search.setPlaceholderText("输入其它彝文 / 拼音 / Unicode 换字…")
        self.zoom = 1.0
        self._rebuild()
        self._fit_cols()

    # ================= 构建 =================
    def refresh_marks(self):
        """标注变化后刷新（保持当前模式）"""
        if self.mode == "char":
            self._rebuild()
        else:
            if self.current_char:
                self.show_char_images(self.current_char)

    def _collect_chars(self) -> List[Tuple[YiChar, int]]:
        q = self.search.text().strip() if self.mode == "char" else ""
        ini = self.cb_ini.currentData() if self.mode == "char" else None
        tone = self.cb_tone.currentData() if self.mode == "char" else None
        if q:
            chars = self.table.search(q, limit=2000)
        else:
            chars = self.table.filter(initial=ini or None, tone=tone or None)
        counts = {}
        for b in self.store.boxes:
            if b.char:
                counts[b.char] = counts.get(b.char, 0) + 1
        return [(c, counts.get(c.char, 0)) for c in chars]

    def _rebuild(self):
        # 清空
        while self.grid.count():
            it = self.grid.takeAt(0)
            w = it.widget()
            if w:
                w.deleteLater()
        self._boxes.clear()

        if self.mode == "char":
            data = self._collect_chars()
            self.head.setText(f"共 {len(data)} 字　（已标注 {len(self.store.labeled_chars())} 种）")
            per = max(1, (self.area.viewport().width() - 24) // int(self.cell_w * self.zoom))
            for i, (c, n) in enumerate(data):
                cell = _Cell("char")
                cell.set_char(c, n)
                cell.index = i
                self.grid.addWidget(cell, i // per, i % per)
                self._boxes.append(cell)
        else:
            ch = self.current_char
            if ch:
                boxes = sorted(self.store.by_char(ch), key=lambda b: (b.page, b.y, b.x))
                for i, b in enumerate(boxes):
                    cell = _Cell("image")
                    pm = self._thumb_for(b)
                    same_page = sum(1 for x in boxes if x.page == b.page)
                    sub = f"P{b.page + 1}·{same_page}"
                    cell.set_image(pm, b, sub)
                    self.grid.addWidget(cell, i // self.cols, i % self.cols)
                    self._boxes.append(cell)
                self.lbl_zoom.setText(f"{int(self.zoom * 100)}%　{len(boxes)} 张")
        # 搜索框里直接输入了字/拼音 -> 若命中单个字则自动切到图片模式
        if self.mode == "char":
            q = self.search.text().strip()
            if len(q) >= 1 and self.table.by_char.get(q):
                # 仅当输入的就是一个彝文字符时自动跳转
                self.show_char_images(q)

    def _thumb_for(self, box: BBox) -> QPixmap:
        page = self.doc.pages[box.page] if box.page < len(self.doc.pages) else None
        if page is None:
            return QPixmap()
        img = None
        if page.image() is not None:
            img = page.image()
        else:
            img = self.doc.render(box.page, 1.5)
        if img is None:
            return QPixmap()
        W, H = img.width(), img.height()
        x, y, w, h = box.rect_px(W, H)
        pad_x, pad_y = int(w * 0.18), int(h * 0.18)
        x = max(0, x - pad_x); y = max(0, y - pad_y)
        w = min(W - x, w + 2 * pad_x); h = min(H - y, h + 2 * pad_y)
        crop = img.copy(x, y, w, h)
        size = int(max(self.cell_w, self.cell_h) * self.zoom * 2)
        return QPixmap.fromImage(crop).scaled(
            QSize(size, size), Qt.KeepAspectRatio, Qt.SmoothTransformation)

    def _fit_cols(self):
        w = max(200, self.area.viewport().width() - 28)
        c = max(MIN_COLS, min(MAX_COLS, w // max(30, int(self.cell_w * self.zoom))))
        self.sp_col.blockSignals(True)
        self.sp_col.setValue(c)
        self.sp_col.blockSignals(False)
        self.cols = c
        self._rebuild()

    def _rc_changed(self):
        self.rows = self.sp_row.value()
        self.cols = self.sp_col.value()
        self._rebuild()

    # ================= 事件 =================
    def eventFilter(self, obj, e):
        if obj is self.area.viewport():
            if e.type() == QWheelEvent.Wheel:
                return self._on_wheel(e)
            if e.type() == QMouseEvent.MouseButtonPress:
                if e.button() == Qt.RightButton:
                    self._menu_viewport(e.globalPosition().toPoint())
                    return True
                if e.button() == Qt.LeftButton:
                    self._pan = True
                    self._last = e.position()
                    self.setCursor(QCursor(Qt.ClosedHandCursor))
                    return True
            if e.type() == QMouseEvent.MouseMove and self._pan:
                d = e.position() - self._last
                self._last = e.position()
                self.area.horizontalScrollBar().setValue(
                    self.area.horizontalScrollBar().value() - d.x())
                self.area.verticalScrollBar().setValue(
                    self.area.verticalScrollBar().value() - d.y())
                return True
            if e.type() == QMouseEvent.MouseButtonRelease and e.button() == Qt.LeftButton:
                self._pan = False
                self.setCursor(QCursor(Qt.ArrowCursor))
                return True
        return super().eventFilter(obj, e)

    def _on_wheel(self, e: QWheelEvent) -> bool:
        if e.buttons() & Qt.LeftButton:
            # 左键 + 滚轮 -> 改行列
            steps = e.angleDelta().y() / 120.0
            if e.modifiers() & Qt.ShiftModifier:
                self.sp_row.setValue(max(MIN_ROWS, min(MAX_ROWS, self.rows + (1 if steps > 0 else -1))))
            else:
                self.sp_col.setValue(max(MIN_COLS, min(MAX_COLS, self.cols + (1 if steps > 0 else -1))))
            self.status.emit(f"网格 {self.sp_row.value()} 行 × {self.sp_col.value()} 列")
            return True
        # 滚轮 -> 缩放
        steps = e.angleDelta().y() / 120.0
        f = 1.12 ** steps if steps else 1.0
        new = max(0.25, min(6.0, self.zoom * f))
        if abs(new - self.zoom) < 1e-4:
            return True
        self.zoom = new
        self.cell_w = int(74 * self.zoom)
        self.cell_h = int(92 * self.zoom)
        if self.mode == "images":
            # 图片模式：仅改变单元格尺寸并重新排布，不重新解码图片
            for c in self._boxes:
                c.setMinimumSize(self.cell_w, self.cell_h)
                c.updateGeometry()
            self.grid.invalidate()
            self.grid.activate()
        else:
            per = max(1, (self.area.viewport().width() - 24) // self.cell_w)
            for i, c in enumerate(self._boxes):
                self.grid.addWidget(c, i // per, i % per)
        self.lbl_zoom.setText(f"{int(self.zoom * 100)}%")
        return True

    def _menu_viewport(self, gpos):
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu{background:#1b1c23;color:#e6e6ea;border:1px solid #34363f;}"
            "QMenu::item:selected{background:#00d3a7;color:#0b0c10;}")
        if self.mode == "images":
            sub = menu.addMenu("设置行列…")
            r = QSpinBox(); r.setRange(MIN_ROWS, MAX_ROWS); r.setValue(self.rows)
            c = QSpinBox(); c.setRange(MIN_COLS, MAX_COLS); c.setValue(self.cols)
            for w, name in ((r, "行数"), (c, "列数")):
                holder = QWidgetAction(sub)
                box = _Labelled(w, name)
                holder.setDefaultWidget(box)
                sub.addAction(holder)
            def apply():
                self.rows, self.cols = r.value(), c.value()
                self.sp_row.setValue(self.rows); self.sp_col.setValue(self.cols)
            ok = sub.addAction("应用")
            ok.triggered.connect(apply)
            menu.addAction("1 行 1 列", lambda: (self.sp_row.setValue(1), self.sp_col.setValue(1)))
            menu.addAction("适应宽度", self._fit_cols)
            menu.addSeparator()
            menu.addAction("导出该字全部图片…", self._export_current)
        else:
            menu.addAction("适应宽度", self._fit_cols)
            menu.addSeparator()
            menu.addAction("导出标注统计 CSV…", self._export_csv)
        menu.exec(gpos)

    # ================= 单元格点击 =================
    def mousePressEvent(self, e):
        w = self.childAt(e.position().toPoint())
        while w is not None and not isinstance(w, _Cell):
            w = w.parentWidget()
        if isinstance(w, _Cell):
            if e.button() == Qt.LeftButton:
                self._cell_activated(w)
            elif e.button() == Qt.RightButton:
                self._cell_menu(w, e.globalPosition().toPoint())
            e.accept()
            return
        super().mousePressEvent(e)

    def _cell_activated(self, cell: _Cell):
        if cell.kind == "char" and cell.payload is not None:
            self.show_char_images(cell.payload.char)
        elif cell.kind == "image" and cell.payload is not None:
            b: BBox = cell.payload
            self.open_page.emit(b.page, b.id)

    def _cell_menu(self, cell: _Cell, gpos):
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu{background:#1b1c23;color:#e6e6ea;border:1px solid #34363f;}"
            "QMenu::item:selected{background:#00d3a7;color:#0b0c10;}"
            "QMenu::separator{background:#34363f;height:1px;}")
        if cell.kind == "char":
            c: YiChar = cell.payload
            hd = menu.addAction(f"{c.char}　{c.code}　{c.syllable}")
            hd.setEnabled(False)
            menu.addAction(f"查看该字的全部图片（{len(self.store.by_char(c.char))}）",
                           lambda: self.show_char_images(c.char))
            menu.addAction("复制字符", lambda: QApplication.clipboard().setText(c.char))
            menu.addAction("复制 Unicode", lambda: QApplication.clipboard().setText(c.code))
        else:
            b: BBox = cell.payload
            page = b.page
            total = len(self.store.by_char(b.char)) if b.char else 0
            on_page = len([x for x in self.store.by_char(b.char) if x.page == page]) if b.char else 0
            hd = menu.addAction(f"图片所在页：第 {page + 1} 页")
            hd.setEnabled(False)
            for line in (f"该字「{b.char}」共 {total} 张", f"本页出现 {on_page} 次",
                         f"坐标 {b.x:.3f}, {b.y:.3f}　尺寸 {b.w:.3f}×{b.h:.3f}"):
                a = menu.addAction(line)
                a.setEnabled(False)
            menu.addSeparator()
            menu.addAction("跳到这一页并定位", lambda: self.open_page.emit(page, b.id))
            menu.addAction("复制页序号", lambda: QApplication.clipboard().setText(str(page + 1)))
            menu.addAction("修改该标注…", lambda: self.open_page.emit(page, b.id))
            menu.addSeparator()
            menu.addAction("删除该标注", lambda: self._delete_box(b))
            menu.addAction("单独导出这张图片…", lambda: self._export_one(b))
        menu.exec(gpos)

    def _delete_box(self, b: BBox):
        self.store.remove(b.id)
        self.refresh_marks()
        self.status.emit(f"已删除标注 #{b.id}")

    def _export_one(self, b: BBox):
        path, _ = QFileDialog.getSaveFileName(
            self, "导出图片", f"{b.char}_p{b.page+1}_{b.id}.png", "PNG 图片 (*.png)")
        if not path:
            return
        img = self.doc.render(b.page, 3.0)
        if img is None:
            return
        W, H = img.width(), img.height()
        x, y, w, h = b.rect_px(W, H)
        img.copy(max(0, x), max(0, y), min(w, W - x), min(h, H - y)).save(path, "PNG")
        self.status.emit(f"已导出 {os.path.basename(path)}")

    def _export_current(self):
        if not self.current_char:
            return
        boxes = sorted(self.store.by_char(self.current_char), key=lambda b: (b.page, b.y))
        if not boxes:
            self.status.emit("该字还没有任何标注")
            return
        d = QFileDialog.getExistingDirectory(self, "选择导出目录")
        if not d:
            return
        ok = 0
        for i, b in enumerate(boxes, 1):
            img = self.doc.render(b.page, 3.0)
            if img is None:
                continue
            W, H = img.width(), img.height()
            x, y, w, h = b.rect_px(W, H)
            pad = int(min(w, h) * 0.15)
            cx = max(0, x - pad); cy = max(0, y - pad)
            cw, ch = min(W - cx, w + 2 * pad), min(H - cy, h + 2 * pad)
            img.copy(cx, cy, cw, ch).save(
                os.path.join(d, f"{self.current_char}_{b.page+1:04d}_{i:03d}.png"), "PNG")
            ok += 1
        self.status.emit(f"已导出 {ok} 张图片到 {d}")

    def _export_csv(self):
        path, _ = QFileDialog.getSaveFileName(self, "导出标注统计", "annotations.csv",
                                              "CSV (*.csv)")
        if not path:
            return
        lines = ["char,code,syllable,page,count,x,y,w,h,note"]
        for c in sorted(self.store.labeled_chars()):
            yc = self.table.by_char.get(c)
            for b in sorted(self.store.by_char(c), key=lambda x: x.page):
                lines.append(f"{c},{yc.code if yc else ''},{yc.syllable if yc else ''},"
                             f"{b.page+1},,{b.x:.4f},{b.y:.4f},{b.w:.4f},{b.h:.4f},{b.note}")
        with open(path, "w", encoding="utf-8-sig") as f:
            f.write("\n".join(lines))
        self.status.emit(f"已导出 {path}")

class _Labelled(QWidget):
    """菜单里的「标题 + 微调框」一行"""
    def __init__(self, w, title):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 2, 6, 2)
        lay.addWidget(QLabel(title))
        lay.addWidget(w, 1)

