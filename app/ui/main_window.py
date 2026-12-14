# -*- coding: utf-8 -*-
"""主窗口：左缩略图 | 中大图 | 右 1165 彝文字表/字图
快捷键：
  Ctrl+O 导入　Ctrl+S 保存工程　Ctrl+Shift+S 另存　Ctrl+1/2/3 聚焦三栏
  Ctrl+0 适应页面　Ctrl++ / Ctrl+- 缩放　Delete 删除选中框
  F2 给选中框标注　Ctrl+F 定位到搜索框
"""
import os
import sys
import json
from typing import List, Optional

from PySide6.QtCore import Qt, QTimer, QSettings, Signal
from PySide6.QtGui import QAction, QKeySequence, QIcon, QFont, QShortcut, QPalette, QColor
from PySide6.QtWidgets import (QMainWindow, QWidget, QSplitter, QVBoxLayout,
                               QAbstractItemView,
                               QHBoxLayout, QLabel, QFileDialog, QMessageBox,
                               QStatusBar, QToolBar, QPushButton, QFrame, QLineEdit,
                               QSpinBox, QApplication, QProgressDialog, QAbstractSpinBox)

from .. import __appname__, __version__, __copyright__
from ..core.document import Document
from ..core.annotations import AnnotationStore, BBox
from ..core.yitable import get_table
from .image_view import ImageView
from .thumb_panel import ThumbPanel
from .char_grid import CharGridPanel
from .annotate_dialog import AnnotateDialog

PROJ_FILTER = "bburmazhy 工程 (*.bbmz);;JSON (*.json)"

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{__appname__} {__version__} — 《彝汉大词典》彝文识别软件")
        self.resize(1560, 940)
        self._apply_dark()

        self.doc = Document(self)
        self.store = AnnotationStore()
        self.table = get_table()
        self.proj_path: Optional[str] = None
        self.recent_chars: List[str] = []
        self._current_page = -1
        self._autosave = QTimer(self)
        self._autosave.setInterval(120_000)
        self._autosave.timeout.connect(self._autosave_tick)
        self._autosave.start()

        self._build_ui()
        self._build_menu()
        self._build_status()
        self._connect()
        self._load_settings()
        self._refresh_window_title()

    # ================= UI =================
    def _apply_dark(self):
        QApplication.instance().setStyle("Fusion")
        p = QPalette()
        p.setColor(QPalette.Window, QColor("#17181e"))
        p.setColor(QPalette.WindowText, QColor("#e6e6ea"))
        p.setColor(QPalette.Base, QColor("#12131a"))
        p.setColor(QPalette.AlternateBase, QColor("#1b1c23"))
        p.setColor(QPalette.Text, QColor("#e6e6ea"))
        p.setColor(QPalette.Button, QColor("#24262f"))
        p.setColor(QPalette.ButtonText, QColor("#e6e6ea"))
        p.setColor(QPalette.Highlight, QColor("#00d3a7"))
        p.setColor(QPalette.HighlightedText, QColor("#04120f"))
        QApplication.instance().setPalette(p)
        self.setStyleSheet(
            "QMainWindow{background:#17181e;}"
            "QMenuBar{background:#1c1d24;color:#d6d7df;}"
            "QMenuBar::item:selected{background:#00d3a7;color:#04120f;}"
            "QMenu{background:#1c1d24;color:#e6e6ea;border:1px solid #34363f;}"
            "QMenu::item:selected{background:#00d3a7;color:#04120f;}"
            "QToolBar{background:#1c1d24;border-bottom:1px solid #2b2d36;spacing:4px;}"
            "QToolButton{color:#d6d7df;padding:4px 8px;border-radius:4px;}"
            "QToolButton:hover{background:#2a2c37;}"
            "QPushButton{background:#24262f;color:#e6e6ea;border:1px solid #363843;"
            "border-radius:5px;padding:4px 10px;}"
            "QPushButton:hover{background:#2e303d;}"
            "QSplitter::handle{background:#0e0f13;}"
            "QStatusBar{background:#12131a;color:#9ea0ad;border-top:1px solid #2b2d36;}"
            "QScrollBar:vertical{background:#12131a;width:11px;margin:0;}"
            "QScrollBar::handle:vertical{background:#3a3c48;border-radius:5px;min-height:24px;}"
            "QScrollBar::handle:vertical:hover{background:#4a4d5c;}"
            "QScrollBar:horizontal{background:#12131a;height:11px;}"
            "QScrollBar::handle:horizontal{background:#3a3c48;border-radius:5px;min-width:24px;}"
            "QScrollBar::add-line,QScrollBar::sub-line{height:0;width:0;}")

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ---- 三栏（先建：工具条动作会引用 self.view）----
        self.split = QSplitter(Qt.Horizontal)
        self.split.setChildrenCollapsible(False)

        self.thumb_panel = ThumbPanel(self.doc)
        self.thumb_panel.list.setMinimumWidth(180)
        self.thumb_panel.list.setMaximumWidth(340)

        self.view = ImageView()
        self.view.setMinimumWidth(420)

        self.char_panel = CharGridPanel(self.doc, self.store)

        self.split.addWidget(self._wrap("左侧 · 缩略图（右键看该页文字与数量）", self.thumb_panel))
        self.split.addWidget(self.view)
        self.split.addWidget(self._wrap("右侧 · 1165 彝文字 / 字图", self.char_panel))
        self.split.setStretchFactor(0, 0)
        self.split.setStretchFactor(1, 1)
        self.split.setStretchFactor(2, 0)
        self.split.setSizes([250, 860, 420])
        root.addWidget(self.split, 1)

        # ---- 顶部工具条 ----
        self.toolbar = QToolBar("主工具条")
        self.toolbar.setMovable(False)
        self.toolbar.setStyleSheet("QToolBar{spacing:6px;padding:4px 8px;}")
        self.addToolBar(self.toolbar)
        self._finish_toolbar()

    def _finish_toolbar(self):
        bar = self.toolbar

        def tb(text, tip, slot, shortcut=None):
            a = QAction(text, self)
            a.setToolTip(tip + (f"　[{shortcut}]" if shortcut else ""))
            if shortcut:
                a.setShortcut(QKeySequence(shortcut))
            a.triggered.connect(slot)
            bar.addAction(a)
            return a

        tb("📂 导入", "导入 PDF / 图片（可多选）", self.import_files, "Ctrl+O")
        tb("💾 保存", "保存工程（含标注）", self.save_project, "Ctrl+S")
        tb("📁 另存", "工程另存为", self.save_project_as, "Ctrl+Shift+S")
        bar.addSeparator()
        tb("◀ 上一页", "上一页", self.prev_page, "PgUp")
        tb("下一页 ▶", "下一页", self.next_page, "PgDown")
        bar.addSeparator()
        tb("🔍 适应页面", "恢复大图（适应窗口）", self._fit_current, "Ctrl+0")
        tb("＋ 放大", "放大 25%", lambda: self.view.zoom_to(self.view.zoom_percent() * 1.25), "Ctrl+=")
        tb("－ 缩小", "缩小 20%", lambda: self.view.zoom_to(self.view.zoom_percent() * 0.8), "Ctrl+-")
        bar.addSeparator()
        tb("🏷 标注", "为选中的标注框填写彝文", self.annotate_selected, "F2")
        tb("🗑 删除框", "删除选中的标注框", self.view.remove_selected, "Del")
        bar.addSeparator()
        tb("📤 导出图集", "导出全部已标注字符的小图集", self.export_all_images)
        tb("📊 导出统计", "导出标注统计 CSV", self.export_csv)

        self.page_spin = QSpinBox()
        self.page_spin.setRange(0, 0)
        self.page_spin.setPrefix("第 ")
        self.page_spin.setSuffix(" 页")
        self.page_spin.setToolTip("跳转到页（直接输入页号）")
        self.page_spin.setKeyboardTracking(False)
        self.page_spin.valueChanged.connect(lambda v: self.goto_page(v - 1))
        bar.addWidget(self.page_spin)
        self.page_info = QLabel("　共 0 页")
        self.page_info.setStyleSheet("color:#9ea0ad;")
        bar.addWidget(self.page_info)
        bar.addSeparator()
        self.proj_label = QLabel("未保存工程")
        self.proj_label.setStyleSheet("color:#7f8291;")
        bar.addWidget(self.proj_label)

    @staticmethod
    def _wrap(title: str, w: QWidget) -> QFrame:
        f = QFrame()
        f.setFrameShape(QFrame.NoFrame)
        lay = QVBoxLayout(f)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lab = QLabel(title)
        lab.setStyleSheet("background:#1c1d24;color:#8f91a0;font-size:11px;"
                          "padding:4px 8px;border-bottom:1px solid #2b2d36;")
        lay.addWidget(lab)
        lay.addWidget(w, 1)
        return f

    def _build_menu(self):
        m = self.menuBar()
        f = m.addMenu("文件(&F)")
        f.addAction("导入 PDF / 图片…", self.import_files, QKeySequence("Ctrl+O"))
        f.addAction("导入图片文件夹…", self.import_folder)
        f.addSeparator()
        f.addAction("保存工程", self.save_project, QKeySequence("Ctrl+S"))
        f.addAction("工程另存为…", self.save_project_as, QKeySequence("Ctrl+Shift+S"))
        f.addAction("打开工程…", self.open_project, QKeySequence("Ctrl+Shift+O"))
        f.addSeparator()
        f.addAction("导出全部标注小图…", self.export_all_images)
        f.addAction("导出标注统计 CSV…", self.export_csv)
        f.addSeparator()
        f.addAction("退出", self.close)

        v = m.addMenu("视图(&V)")
        v.addAction("适应页面", self._fit_current, QKeySequence("Ctrl+0"))
        v.addAction("放大", lambda: self.view.zoom_to(self.view.zoom_percent() * 1.25))
        v.addAction("缩小", lambda: self.view.zoom_to(self.view.zoom_percent() * 0.8))
        v.addAction("100%", lambda: self.view.zoom_to(100))
        v.addSeparator()
        v.addAction("聚焦缩略图", lambda: self.thumb_panel.list.setFocus(), QKeySequence("Ctrl+1"))
        v.addAction("聚焦大图", lambda: self.view.setFocus(), QKeySequence("Ctrl+2"))
        v.addAction("聚焦字表", lambda: self.char_panel.search.setFocus(), QKeySequence("Ctrl+3"))

        a = m.addMenu("标注(&A)")
        a.addAction("为选中框标注…", self.annotate_selected, QKeySequence("F2"))
        a.addAction("删除选中框", self.view.remove_selected, QKeySequence("Del"))
        a.addSeparator()
        a.addAction("撤销上一次标注", self.undo_last)
        a.addAction("清除当前页全部标注", self.clear_page_boxes)
        a.addSeparator()
        self.act_lock = QAction("锁定已有标注框（不可拖动）", self, checkable=True)
        a.addAction(self.act_lock)
        self.act_lock.toggled.connect(self._toggle_lock)

        h = m.addMenu("帮助(&H)")
        h.addAction("操作说明", self.show_help, QKeySequence("F1"))
        h.addSeparator()
        h.addAction(f"关于 {__appname__}", self.show_about)

        QShortcut(QKeySequence("Ctrl+F"), self, lambda: self.char_panel.search.setFocus())
        QShortcut(QKeySequence("F1"), self, self.show_help)

    @property
    def status(self):
        # 状态栏别名：子模块统一调用 self.status.showMessage(...)
        return self.statusBar()

    def _build_status(self):
        sb = QStatusBar()
        self.setStatusBar(sb)
        self.lb_page = QLabel("页：—")
        self.lb_zoom = QLabel("缩放：100%")
        self.lb_box = QLabel("标注：0 框 / 0 已标 / 0 种字")
        self.lb_proj = QLabel("工程：未保存")
        self.lb_dict = QLabel(f"字表：{len(self.table.chars)} 字")
        for w in (self.lb_page, self.lb_zoom, self.lb_box, self.lb_dict):
            w.setStyleSheet("padding:0 10px;color:#a9abb8;")
            sb.addWidget(w)
        sb.addPermanentWidget(self.lb_proj)
        self.lb_proj.setStyleSheet("padding:0 10px;color:#7f8291;")

    # ================= 连接 =================
    def _connect(self):
        self.doc.loaded.connect(self._on_doc_loaded)
        self.doc.error.connect(lambda s: self.status.showMessage(s, 6000))
        self.thumb_panel.page_activated.connect(self.goto_page)
        self.thumb_panel.bind_store(self.store)

        self.view.request_annotate.connect(self._on_request_annotate)
        self.view.box_edited.connect(lambda b: self._after_box_change("移动/改框"))
        self.view.box_deleted.connect(self._on_box_deleted)
        self.view.box_selected.connect(self._on_box_selected)
        self.view.zoom_changed.connect(lambda p: self.lb_zoom.setText(f"缩放：{p:.0f}%"))

        self.char_panel.open_page.connect(self.goto_page_and_select)
        self.char_panel.status.connect(lambda s: self.status.showMessage(s, 4000))

    # ================= 导入 / 工程 =================
    def import_files(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "导入 PDF 或图片", "",
            "文档与图片 (*.pdf *.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp);;PDF (*.pdf);;图片 (*.png *.jpg *.jpeg *.bmp *.tif)")
        if paths:
            self._add_paths(paths)

    def import_folder(self):
        d = QFileDialog.getExistingDirectory(self, "选择图片文件夹")
        if not d:
            return
        paths = [os.path.join(d, f) for f in sorted(os.listdir(d))
                 if f.lower().endswith((".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"))]
        if not paths:
            self.status.showMessage("该文件夹没有找到图片", 4000)
            return
        self._add_paths(paths)

    def _add_paths(self, paths: List[str]):
        dlg = QProgressDialog("正在解析文档…", "取消", 0, 100, self)
        dlg.setWindowModality(Qt.WindowModal)
        dlg.setMinimumDuration(300)
        dlg.setValue(10)
        QApplication.processEvents()
        before = len(self.doc.pages)
        self.doc.add_paths(paths)
        dlg.setValue(100)
        dlg.close()
        if len(self.doc.pages) > before:
            self.thumb_panel.rebuild()
            self.goto_page(before)
            self.status.showMessage(f"已导入 {len(self.doc.pages) - before} 页", 4000)

    def _on_doc_loaded(self, added: int):
        n = len(self.doc.pages)
        self.page_spin.setRange(1, max(1, n))
        self.page_info.setText(f"　共 {n} 页")

    # ---- 工程文件 ----
    def _project_dict(self) -> dict:
        return {
            "app": __appname__, "version": __version__,
            "files": self._rel_paths(),
            "annotations": [{"id": b.id, "page": b.page, "x": b.x, "y": b.y,
                             "w": b.w, "h": b.h, "char": b.char, "note": b.note}
                            for b in self.store.boxes],
            "recent": self.recent_chars,
        }

    def _rel_paths(self) -> List[str]:
        base = os.path.dirname(self.proj_path) if self.proj_path else ""
        out = []
        for be in self.doc._backends.values():
            out.append(os.path.relpath(be.path, base) if base else be.path)
        for p in self.doc.pages:
            if p.file_index == -1 and p.source not in out:
                out.append(os.path.relpath(p.source, base) if base else p.source)
        return out

    def save_project(self) -> bool:
        if not self.proj_path:
            return self.save_project_as()
        return self._write_project(self.proj_path)

    def save_project_as(self) -> bool:
        path, _ = QFileDialog.getSaveFileName(self, "保存工程", "untitled.bbmz", PROJ_FILTER)
        if not path:
            return False
        return self._write_project(path)

    def _write_project(self, path: str) -> bool:
        try:
            base = os.path.dirname(path)
            data = self._project_dict()
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=1)
            # 同时写一份人类可读的标注表
            side = os.path.join(base, os.path.splitext(os.path.basename(path))[0] + "_标注.csv")
            with open(side, "w", encoding="utf-8-sig") as f:
                f.write("页,字符,Unicode,拼音,x,y,w,h,备注\n")
                for b in sorted(self.store.boxes, key=lambda x: (x.page, x.y, x.x)):
                    c = self.table.by_char.get(b.char)
                    f.write(f"{b.page+1},{b.char},{c.code if c else ''},"
                            f"{c.syllable if c else ''},{b.x:.4f},{b.y:.4f},"
                            f"{b.w:.4f},{b.h:.4f},{b.note}\n")
            self.proj_path = path
            self.store.path = path
            self.store.dirty = False
            self._refresh_window_title()
            self.lb_proj.setText(f"工程：{os.path.basename(path)}")
            self.proj_label.setText(os.path.basename(path))
            self.status.showMessage(f"已保存 {path}（同名 _标注.csv 同步导出）", 5000)
            return True
        except Exception as e:
            QMessageBox.critical(self, "保存失败", str(e))
            return False

    def open_project(self):
        path, _ = QFileDialog.getOpenFileName(self, "打开工程", "", PROJ_FILTER)
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            QMessageBox.critical(self, "打开失败", str(e))
            return
        base = os.path.dirname(path)
        files = []
        for rel in data.get("files", []):
            p = rel if os.path.isabs(rel) else os.path.normpath(os.path.join(base, rel))
            if os.path.exists(p):
                files.append(p)
            else:
                self.status.showMessage(f"找不到源文件：{rel}", 8000)
        self.doc.clear()
        self.store = AnnotationStore()
        self.char_panel.store = self.store
        self.thumb_panel.bind_store(self.store)
        if files:
            self.doc.add_paths(files)
        for d in data.get("annotations", []):
            b = BBox(id=d.get("id", self.store._next_id), page=d["page"],
                     x=d["x"], y=d["y"], w=d["w"], h=d["h"],
                     char=d.get("char", ""), note=d.get("note", ""),
                     ts=d.get("ts", 0))
            self.store.boxes.append(b)
            if b.id >= self.store._next_id:
                self.store._next_id = b.id + 1
        self.recent_chars = data.get("recent", [])
        self.proj_path = path
        self._refresh_window_title()
        self.thumb_panel.rebuild()
        self.char_panel.refresh_marks()
        self._refresh_stats()
        if self.doc.pages:
            self.goto_page(0)
        self.status.showMessage(f"已打开工程：{len(self.store.boxes)} 条标注", 5000)

    def _autosave_tick(self):
        if self.proj_path and self.store.dirty:
            self._write_project(self.proj_path)
            self.status.showMessage("自动保存完成", 3000)

    # ================= 页面导航 =================
    def goto_page(self, idx: int):
        if not (0 <= idx < len(self.doc.pages)):
            return
        self._current_page = idx
        img = self.doc.render(idx, 2.0)
        self.view.set_image(img)
        self.view.load_boxes(self.store.by_page(idx))
        self.page_spin.blockSignals(True)
        self.page_spin.setValue(idx + 1)
        self.page_spin.blockSignals(False)
        self.lb_page.setText(f"页：{idx + 1}/{len(self.doc.pages)}　{self.doc.pages[idx].label}")
        self._refresh_stats()
        self.thumb_panel.list.blockSignals(True)
        self.thumb_panel.list.setCurrentRow(idx)
        self.thumb_panel.list.blockSignals(False)
        self.thumb_panel.list.scrollToItem(self.thumb_panel.list.item(idx),
                                           QAbstractItemView.PositionAtCenter)

    def goto_page_and_select(self, page: int, box_id: int):
        if page != self._current_page:
            self.goto_page(page)
        self.view.select_box(box_id)
        self.view.setFocus()

    def prev_page(self):
        self.goto_page(max(0, self._current_page - 1))

    def next_page(self):
        self.goto_page(min(len(self.doc.pages) - 1, self._current_page + 1))

    def _fit_current(self):
        self.view.fit_page()

    # ================= 标注 =================
    def _on_request_annotate(self, box, gpos):
        page = self._current_page
        if box.id == -1:
            box.page = page
            box = self.store.add(page, box.x, box.y, box.w, box.h)
            self.view.load_boxes(self.store.by_page(page))
            self.view.select_box(box.id)
        W, H = self.view.image_size()
        x, y, w, h = box.rect_px(W, H)
        char, note = AnnotateDialog.ask(
            self, current=box.char, note=box.note, recent=self.recent_chars,
            page_chars=self.store.chars_on_page(page),
            rect_info=f"第 {page + 1} 页 · {x},{y} {w}×{h} px")
        if char:
            self._pending_select = None
            self.store.set_char(box.id, char, note)
            self.recent_chars = [char] + [c for c in self.recent_chars if c != char][:39]
            self.view.load_boxes(self.store.by_page(page))
            self.view.select_box(box.id)
            self._after_box_change(f"已标注 {char}　{note}")
            # 自动跳到下一个未标注框（延后执行：避免在嵌套事件循环中改动场景）
            nxt = self._first_unlabeled(page, box.id)
            if nxt:
                self._pending_select = nxt
                QTimer.singleShot(0, self._apply_pending_select)
        elif not box.char:
            # 未选择任何字且原框本就为空 -> 丢弃这个新框
            self.store.remove(box.id)
            self.view.load_boxes(self.store.by_page(page))
            self._refresh_stats()

    def _apply_pending_select(self):
        nxt = getattr(self, "_pending_select", None)
        if nxt and self.view._box_by_id.get(nxt):
            self.view.select_box(nxt)
        self._pending_select = None

    def _first_unlabeled(self, page: int, after_id: int):
        bs = self.store.by_page(page)
        for b in bs:
            if not b.char and b.id != after_id:
                return b.id
        return None

    def annotate_selected(self):
        sel = [it.box for it in self.view._boxes if it.isSelected()]
        if not sel:
            self.status.showMessage("请先在中间大图上左键框选一个文字区域", 4000)
            return
        self._on_request_annotate(sel[0], None)

    def _on_box_deleted(self, box_id: int):
        self.store.remove(box_id)
        self._after_box_change(f"已删除标注 #{box_id}")

    def _after_box_change(self, msg: str):
        self._refresh_stats()
        self.status.showMessage(msg, 3000)

    def _on_box_selected(self, box):
        if box is None:
            return
        c = self.table.by_char.get(box.char)
        extra = f"　{c.syllable} {c.code}" if c else ""
        self.lb_box.setText(f"选中：{box.char or '（未标注）'}{extra}　id={box.id}")

    def _toggle_lock(self, on: bool):
        for it in self.view._boxes:
            it.setFlag(it.ItemIsMovable, not on)
            it.setSelected(False)
        self.status.showMessage("已锁定标注框，避免误拖动" if on else "已解锁标注框", 3000)

    def undo_last(self):
        if not self.store.boxes:
            return
        b = self.store.boxes[-1]
        self.store.remove(b.id)
        if b.page == self._current_page:
            self.view.load_boxes(self.store.by_page(b.page))
        self._after_box_change(f"已撤销最后一个标注框（#{b.id}）")

    def clear_page_boxes(self):
        page = self._current_page
        bs = self.store.by_page(page)
        if not bs:
            return
        if QMessageBox.question(self, "确认", f"删除第 {page + 1} 页的 {len(bs)} 个标注框？") \
                != QMessageBox.Yes:
            return
        for b in list(bs):
            self.store.remove(b.id)
        self.view.load_boxes([])
        self._after_box_change(f"已清空第 {page + 1} 页标注")

    # ================= 统计 =================
    def _refresh_stats(self):
        page = self._current_page
        st = self.store.stats()
        ps = self.store.page_stat(page) if page >= 0 else None
        if ps:
            self.lb_box.setText(
                f"标注：本页 {ps.labeled}/{ps.total} 框　|　全书 {st['labeled']} 框 / {st['chars']} 种字")
        else:
            self.lb_box.setText(f"标注：{st['labeled']} 框 / {st['chars']} 种字")
        if page >= 0:
            self.thumb_panel.set_counts(page, self.store.char_count_on_page(page))
        self.char_panel.refresh_marks()

    # ================= 导出 =================
    def export_all_images(self):
        chars = self.store.labeled_chars()
        if not chars:
            self.status.showMessage("还没有任何标注，无法导出", 4000)
            return
        d = QFileDialog.getExistingDirectory(self, "选择导出目录")
        if not d:
            return
        total = sum(len(self.store.by_char(c)) for c in chars)
        dlg = QProgressDialog("正在导出小图…", "取消", 0, total, self)
        dlg.setWindowModality(Qt.WindowModal)
        dlg.show()
        n = 0
        manifest = []
        for c in chars:
            yc = self.table.by_char.get(c)
            sub = os.path.join(d, f"{c}_{yc.syllable}" if yc else c)
            os.makedirs(sub, exist_ok=True)
            for i, b in enumerate(sorted(self.store.by_char(c), key=lambda x: (x.page, x.y)), 1):
                if dlg.wasCanceled():
                    dlg.close()
                    self.status.showMessage(f"已取消，导出 {n} 张", 5000)
                    return
                img = self.doc.render(b.page, 3.0)
                if img is None:
                    continue
                W, H = img.width(), img.height()
                x, y, w, h = b.rect_px(W, H)
                pad = int(min(w, h) * 0.15)
                cx, cy = max(0, x - pad), max(0, y - pad)
                cw, ch = min(W - cx, w + 2 * pad), min(H - cy, h + 2 * pad)
                fn = f"{c}_{b.page+1:04d}_{i:03d}.png"
                img.copy(cx, cy, cw, ch).save(os.path.join(sub, fn), "PNG")
                manifest.append(f"{c},{yc.code if yc else ''},{yc.syllable if yc else ''},"
                                f"{b.page+1},{fn}")
                n += 1
                dlg.setValue(n)
        with open(os.path.join(d, "manifest.csv"), "w", encoding="utf-8-sig") as f:
            f.write("char,code,syllable,page,file\n")
            f.write("\n".join(manifest))
        dlg.close()
        self.status.showMessage(f"已导出 {n} 张小图（按字分目录）到 {d}", 8000)

    def export_csv(self):
        if not self.store.boxes:
            self.status.showMessage("暂无标注数据", 4000)
            return
        path, _ = QFileDialog.getSaveFileName(self, "导出标注统计", "bburmazhy_annotations.csv",
                                              "CSV (*.csv)")
        if not path:
            return
        with open(path, "w", encoding="utf-8-sig") as f:
            f.write("页,字符,Unicode,拼音,声母,韵母,声调,x,y,w,h,备注\n")
            for b in sorted(self.store.boxes, key=lambda x: (x.page, x.y, x.x)):
                c = self.table.by_char.get(b.char)
                f.write(f"{b.page+1},{b.char},{c.code if c else ''},"
                        f"{c.syllable if c else ''},{c.initial if c else ''},"
                        f"{c.final if c else ''},{c.tone if c else ''},"
                        f"{b.x:.4f},{b.y:.4f},{b.w:.4f},{b.h:.4f},{b.note}\n")
        self.status.showMessage(f"已导出 {path}", 5000)

    # ================= 帮助 =================
    def show_help(self):
        QMessageBox.information(self, "操作说明", """
<b>bburmazhy 1.0.0 操作说明</b>
<b>① 导入</b>　Ctrl+O 选 PDF / 图片（可多选），左侧自动生成缩略图。
<b>② 看大图</b>　单击左侧缩略图 → 中间显示大图。
　· 滚轮：以光标为中心放大 / 缩小
　· 双击左键：恢复"适应页面"的大图
　· 按住滚轮拖动（或空格+左键拖动）：平移页面
<b>③ 框选与标注</b>
　· 左键拖拽：框选一个文字 → 弹出标注框
　· 右键点击：在点击处快速新建 / 编辑标注
　· 标注框内可用 彝文 / Unicode(U+A188、A188、41352) /
　　拼音(nuo、nyip) / 声母+韵母+声调 多种方式检索，回车确认
　· 已有标注框可拖动、缩放，Delete 删除，F2 重新标注
<b>④ 右栏 1165 彝文字</b>
　· 单击某字 → 显示该字在全书的全部图片（行列网格）
　· 滚轮：缩放网格；<b>左键+滚轮</b>：改变行 / 列数（最少 1 行 1 列，Shift+滚轮改行）
　· 单击图片 → 跳到该页并选中标注框
　· 右键图片 → 显示所在页序号、该字总数、本页出现次数
<b>⑤ 右键统计</b>
　· 左缩略图右键：该页出现的文字清单与数量
　· 右栏文字右键：该字的图片总数量；图片右键：页序号与本页数量
<b>⑥ 工程</b>　Ctrl+S 保存 .bbmz（同时输出同名 _标注.csv），Ctrl+Shift+O 打开。
        """.strip())

    def show_about(self):
        QMessageBox.about(self, f"关于 {__appname__}", f"""
<h3>bburmazhy {__version__}</h3>
<p>《彝汉大词典》彝文识别软件</p>
<p>字表：1165 个规范彝文字符（U+A000–U+A48C）<br>
声母 / 韵母 / 声调：凉山规范彝文方案<br>
支持 PDF 与常见图片格式，标注坐标归一化存储，缩放不失真。</p>
<p>版权所有：{__copyright__}<br>
Python · PySide6 · PyMuPDF · PyInstaller</p>
<p style="color:#888">工程文件 *.bbmz 与 *.csv 均为纯文本，便于长期保存与二次处理。</p>
        """.strip())

    # ================= 杂项 =================
    def _refresh_window_title(self):
        name = os.path.basename(self.proj_path) if self.proj_path else "未保存工程"
        self.setWindowTitle(f"{__appname__} {__version__} — 《彝汉大词典》彝文识别软件　[{name}]")

    def _load_settings(self):
        s = QSettings("泸沽实验三班", __appname__)
        geo = s.value("geometry")
        if geo:
            self.restoreGeometry(geo)
        st = s.value("splitter")
        if st:
            self.split.restoreState(st)

    def _save_settings(self):
        s = QSettings("泸沽实验三班", __appname__)
        s.setValue("geometry", self.saveGeometry())
        s.setValue("splitter", self.split.saveState())

    def closeEvent(self, e):
        if self.store.dirty:
            r = QMessageBox.question(
                self, "保存工程",
                "标注尚未保存，是否保存？",
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel)
            if r == QMessageBox.Cancel:
                e.ignore()
                return
            if r == QMessageBox.Yes and not self.save_project():
                e.ignore()
                return
        self._save_settings()
        e.accept()
