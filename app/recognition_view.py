"""Page-linked OCR review. Coordinates use the rendered PDF image pixel space."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QSplitter,QListWidget,QListWidgetItem,QTextEdit,QLineEdit,QLabel,QProgressBar,QPushButton,QMenu,QInputDialog,QMessageBox)
from .selector import BoxSelector
from .document import Document
import sqlite3
from .paths import data_dir

class ReviewImage(BoxSelector):
    page_clicked=Signal(object)
    def mouseDoubleClickEvent(self,e):
        if e.button()==Qt.LeftButton:
            self.page_clicked.emit(self.saved_box_at(e)); e.accept(); return
        super().mouseDoubleClickEvent(e)
    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton:
            e.accept(); return
        super().mousePressEvent(e)

class ReviewText(QTextEdit):
    right_double=Signal(str)
    def mouseDoubleClickEvent(self,e):
        if e.button()==Qt.RightButton:
            cursor=self.cursorForPosition(e.position().toPoint()); cursor.select(cursor.SelectionType.WordUnderCursor)
            self.right_double.emit(cursor.selectedText()); e.accept(); return
        super().mouseDoubleClickEvent(e)
    def contextMenuEvent(self,e):
        menu=self.createStandardContextMenu()
        act=menu.addAction('选择相似字…')
        chosen=menu.exec(e.globalPos())
        if chosen==act:
            cursor=self.textCursor(); word=cursor.selectedText()
            if not word:
                cursor.select(cursor.SelectionType.WordUnderCursor); word=cursor.selectedText()
            if not word: return
            choices=self.candidates(word)
            if not choices:
                QMessageBox.information(self,'相似字','没有可用候选。'); return
            value,ok=QInputDialog.getItem(self,'选择相似字','候选文字：',choices,0,False)
            if ok:
                cursor.insertText(value); self.setTextCursor(cursor)
        menu.deleteLater()
    def candidates(self,word):
        import json
        from difflib import SequenceMatcher
        from .paths import get_resource_path
        mapping=json.loads(get_resource_path('data/yi_pinyin.json').read_text(encoding='utf8'))
        if len(word)!=1: return []
        if word in mapping:
            p=mapping[word]
            return sorted((c for c in mapping if c!=word),key=lambda c:(mapping[c]!=p,-SequenceMatcher(None,p,mapping[c]).ratio(),c))[:20]
        return []

class Review(QDialog):
    def __init__(self,parent,path,count,store):
        super().__init__(parent); self.setWindowTitle('识别与校对'); self.resize(1250,800)
        self.path=path; self.count=count; self.store=store; self.page=None; self.texts={}; self.loading=False
        self.doc=Document(path)
        lay=QVBoxLayout(self); self.progress=QProgressBar(); self.progress.setRange(0,count); lay.addWidget(self.progress)
        self.status=QLabel('等待识别'); lay.addWidget(self.status)
        row=QHBoxLayout(); lay.addLayout(row); self.query=QLineEdit(); self.query.setPlaceholderText('搜索识别结果'); row.addWidget(self.query)
        find=QPushButton('查找下一个'); row.addWidget(find); find.clicked.connect(self.find); self.query.returnPressed.connect(self.find)
        split=QSplitter(); lay.addWidget(split,1); self.image=ReviewImage(); split.addWidget(self.image)
        right=__import__('PySide6.QtWidgets',fromlist=['QWidget']).QWidget(); r=QVBoxLayout(right); self.pages=QListWidget(); r.addWidget(self.pages,1)
        self.editor=ReviewText(); self.editor.setPlaceholderText('识别完成的页面会在此显示，可直接编辑'); r.addWidget(self.editor,4); split.addWidget(right)
        self.pages.currentRowChanged.connect(self.select_page); self.editor.textChanged.connect(self.save_edit)
        self.image.page_clicked.connect(self.to_text); self.editor.right_double.connect(self.to_image)
        self.db=sqlite3.connect(data_dir()/'recognition.sqlite3'); self.db.execute('CREATE TABLE IF NOT EXISTS pages (source TEXT, page INTEGER, text TEXT, PRIMARY KEY(source,page))')
        for p,t in self.db.execute('SELECT page,text FROM pages WHERE source=? ORDER BY page',(str(path),)):
            if 0<=p<count: self.add_page(p,t,False)
        self.progress.setValue(len(self.texts))
    def add_page(self,p,t,select=True):
        if p not in self.texts:
            item=QListWidgetItem(f'第 {p+1} 页'); item.setData(Qt.UserRole,p); self.pages.addItem(item)
        self.texts[p]=t
        with self.db: self.db.execute('INSERT OR REPLACE INTO pages VALUES(?,?,?)',(str(self.path),p,t))
        self.progress.setValue(len(self.texts)); self.status.setText(f'已识别 {len(self.texts)} / {self.count} 页')
        if select and self.page is None: self.pages.setCurrentRow(0)
        elif self.page==p: self.show_text(p)
    def select_page(self,row):
        item=self.pages.item(row)
        if not item: return
        p=item.data(Qt.UserRole); self.page=p
        try:
            im=self.doc.render(p,300); self.image.show_image(im); self.image.show_saved_boxes(self.store.page_boxes(self.path,p+1))
        except Exception as e: self.status.setText(str(e))
        self.show_text(p)
    def show_text(self,p):
        self.loading=True; self.editor.setPlainText(self.texts.get(p,'')); self.loading=False
    def save_edit(self):
        if self.loading or self.page is None: return
        t=self.editor.toPlainText(); self.texts[self.page]=t
        with self.db: self.db.execute('INSERT OR REPLACE INTO pages VALUES(?,?,?)',(str(self.path),self.page,t))
    def to_text(self,box):
        self.editor.setFocus()
        if box:
            for char,b in self.store.page_boxes(self.path,self.page+1):
                if tuple(b)==tuple(box) and self.editor.find(char): return
        self.editor.moveCursor(self.editor.textCursor().MoveOperation.Start)
    def to_image(self,word):
        if self.page is None: return
        self.select_page(self.pages.currentRow())
        for char,box in self.store.page_boxes(self.path,self.page+1):
            if char==word:
                from PySide6.QtCore import QRectF
                x,y,r,b=box; self.image.fitInView(QRectF(x,y,r-x,b-y),Qt.KeepAspectRatio); self.image.zoomed=True
                return
    def find(self):
        q=self.query.text().strip()
        if not q: return
        if self.editor.find(q): return
        start=self.pages.currentRow()
        for offset in range(1,self.pages.count()+1):
            row=(start+offset)%self.pages.count(); p=self.pages.item(row).data(Qt.UserRole)
            if q.casefold() in self.texts[p].casefold():
                self.pages.setCurrentRow(row); self.editor.moveCursor(self.editor.textCursor().MoveOperation.Start); self.editor.find(q); return
        self.status.setText('未找到匹配内容')
    def closeEvent(self,e):
        # Hide rather than destroy: worker can continue sending results.
        e.ignore(); self.hide()
    def dispose(self):
        self.doc.close(); self.db.close()
