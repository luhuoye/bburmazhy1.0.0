import json, sys, html, traceback
from pathlib import Path
from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QHBoxLayout,QVBoxLayout,QListWidget,QLabel,QPushButton,QFileDialog,QInputDialog,QMessageBox,QTextEdit,QSplitter,QSlider,QDialog)
from .paths import get_resource_path
from .mapping_store import MappingStore
from .document import Document
from .selector import BoxSelector,pixmap
from .ocr import NuosuOCR
from .pinyin_check import PinyinChecker

class Worker(QThread):
    page_done=Signal(int,str)
    error=Signal(str)
    def __init__(self,path,count):
        super().__init__(); self.path=path; self.count=count; self.auto_correct=False
    def run(self):
        doc=None
        try:
            doc=Document(self.path); engine=NuosuOCR(); checker=PinyinChecker()
            for i in range(self.count):
                if self.isInterruptionRequested(): break
                image=doc.render(i,200)
                raw=engine.recognize(image)
                checked, notes=checker.check(raw, self.auto_correct)
                self.page_done.emit(i, checked + ("\n\n【校验记录】\n" + "\n".join(notes) if notes else ""))
        except Exception: self.error.emit(traceback.format_exc())
        finally:
            if doc: doc.close()

class SamplePreview(QLabel):
    double_clicked = Signal()
    triple_clicked = Signal()
    def __init__(self):
        super().__init__('未绑定')
        self.clicks = 0
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.finish_clicks)
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicks = 1
            self.timer.stop()
        else: super().mousePressEvent(event)
    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicks = 2
            self.timer.start(QApplication.doubleClickInterval())
        else: super().mouseDoubleClickEvent(event)
    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.clicks == 2 and self.timer.isActive():
            pass
        elif event.button() == Qt.LeftButton and self.clicks == 1:
            # A third press following a double click is handled in event().
            pass
        super().mouseReleaseEvent(event)
    def event(self, event):
        from PySide6.QtCore import QEvent
        if event.type() == QEvent.MouseButtonPress and event.button() == Qt.LeftButton and getattr(self, 'clicks', 0) == 2 and self.timer.isActive():
            self.timer.stop(); self.clicks = 0; self.triple_clicked.emit(); return True
        return super().event(event)
    def finish_clicks(self):
        n = self.clicks; self.clicks = 0
        if n == 2: self.double_clicked.emit()

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle('bburmazhy 1.0.1'); self.resize(1250,800)
        self.store=MappingStore(); self.doc=None; self.page=0; self.image=None; self.worker=None; self.results=[]
        self.chars=json.loads(get_resource_path('data/yi_chars_1165.json').read_text(encoding='utf8'))
        root=QWidget(); self.setCentralWidget(root); layout=QVBoxLayout(root); bar=QHBoxLayout(); layout.addLayout(bar)
        def button(text,fn,lay):
            b=QPushButton(text); b.clicked.connect(fn); lay.addWidget(b); return b
        button('框选',self.select_mode,bar); button('识别',self.recognize,bar); button('导入 PDF/图片',self.open_file,bar)
        button('导出 TXT',lambda:self.export(False),bar); button('导出 HTML',lambda:self.export(True),bar)
        split=QSplitter(); layout.addWidget(split,3)
        self.list=QListWidget(); self.list.addItems(self.chars); split.addWidget(self.list)
        middle=QWidget(); ml=QVBoxLayout(middle); self.view=BoxSelector(); ml.addWidget(self.view)
        nav=QHBoxLayout(); ml.addLayout(nav); button('上一页',lambda:self.turn(-1),nav); button('下一页',lambda:self.turn(1),nav); self.page_label=QLabel(); nav.addWidget(self.page_label)
        self.slider=QSlider(Qt.Horizontal); self.slider.setRange(0,0); self.slider.setTracking(False)
        nav.addWidget(self.slider,1); self.slider.valueChanged.connect(self.go_page); split.addWidget(middle)
        self.preview=SamplePreview(); self.sample=None; self.preview.double_clicked.connect(self.enlarge_sample); self.preview.triple_clicked.connect(self.jump_sample); self.preview.setAlignment(Qt.AlignCenter); self.preview.setMinimumWidth(140); self.preview.setScaledContents(False); split.addWidget(self.preview); split.setSizes([140,850,220])
        from PySide6.QtWidgets import QCheckBox
        self.auto_correct=QCheckBox('自动修正（仅唯一近似候选）'); self.auto_correct.setChecked(False)
        layout.addWidget(self.auto_correct)
        self.output=QTextEdit(); self.output.setPlaceholderText('识别结果'); layout.addWidget(self.output,1)
        self.list.currentTextChanged.connect(self.preview_char); self.view.selected.connect(self.bind)
        default = get_resource_path('data/dictionary/彝汉大词典.pdf')
        if default.is_file():
            self.open_doc(default)
        else:
            self.statusBar().showMessage('未内置词典，请点击“导入 PDF/图片”')
    def open_doc(self,path):
        try:
            doc=Document(path); image=doc.render(0,300)
            if self.doc: self.doc.close()
            self.doc=doc; self.page=0; self.image=image; self.view.show_image(image); self.update_nav()
        except Exception as e: self.statusBar().showMessage(str(e)); QMessageBox.warning(self,'打开失败',str(e))
    def open_file(self):
        path,_=QFileDialog.getOpenFileName(self,'导入','', 'PDF/图片 (*.pdf *.png *.jpg *.jpeg *.bmp *.tif *.tiff)')
        if path: self.open_doc(path)
    def update_nav(self):
        if not self.doc: return
        self.slider.blockSignals(True)
        self.slider.setRange(0, max(0,self.doc.count-1)); self.slider.setValue(self.page)
        self.slider.setEnabled(self.doc.count > 1); self.slider.blockSignals(False)
        self.page_label.setText(f'{self.page+1} / {self.doc.count}')
    def turn(self,delta):
        self.go_page(self.page+delta)
    def go_page(self,p):
        if not self.doc or not 0<=p<self.doc.count or p==self.page: return
        try:
            im=self.doc.render(p,300); self.page=p; self.image=im; self.view.show_image(im); self.update_nav()
        except Exception as e:
            self.update_nav(); QMessageBox.warning(self,'渲染失败',str(e))
    def select_mode(self):
        self.view.enabled=not self.view.enabled; self.view.setFocus(); self.statusBar().showMessage('框选：拖动后按 Enter 绑定' if self.view.enabled else '已退出框选')
    def bind(self,box):
        if not self.doc: return
        c,ok=QInputDialog.getText(self,'绑定彝文','输入一个规范彝文字：')
        if not ok: return
        if c not in self.chars: QMessageBox.warning(self,'无效字符','请输入列表中的一个彝文字'); return
        self.store.add(c,self.image.crop(box),self.page+1,box,str(self.doc.path)); self.preview_char(c); self.statusBar().showMessage('绑定成功')
    def preview_char(self,c):
        self.sample=self.store.latest_sample(c)
        if self.sample is None: self.preview.clear(); self.preview.setText('未绑定'); return
        pm=pixmap(self.sample[0]); self.preview.setPixmap(pm.scaled(200,350,Qt.KeepAspectRatio,Qt.SmoothTransformation))
    def enlarge_sample(self):
        if not self.sample: return
        dlg=QDialog(self); dlg.setWindowTitle('框选图片'); lay=QVBoxLayout(dlg)
        label=QLabel(); label.setAlignment(Qt.AlignCenter)
        pm=pixmap(self.sample[0]); label.setPixmap(pm.scaled(800,650,Qt.KeepAspectRatio,Qt.SmoothTransformation)); lay.addWidget(label); dlg.exec()
    def jump_sample(self):
        if not self.sample: return
        _,page,bbox,source=self.sample
        if not source or not Path(source).is_file():
            QMessageBox.warning(self,'无法跳转','原始文件不存在，请重新导入。'); return
        if not self.doc or self.doc.path != Path(source).resolve():
            self.open_doc(source)
        if not self.doc or self.doc.path != Path(source).resolve(): return
        self.go_page(page-1)
        self.statusBar().showMessage(f'已跳转到第 {page} 页，框选坐标：{bbox}')
    def recognize(self):
        if self.worker and self.worker.isRunning(): return
        missing=self.store.missing(self.chars)
        if missing: QMessageBox.warning(self,'缺少映射',f'缺少 {len(missing)} 字：\n'+ ' '.join(missing)); return
        if not self.doc: return
        self.results=[]; self.output.clear(); self.worker=Worker(str(self.doc.path),self.doc.count)
        self.worker.auto_correct=self.auto_correct.isChecked(); self.worker.page_done.connect(self.on_page); self.worker.error.connect(lambda s: QMessageBox.warning(self,'识别失败',s)); self.worker.start()
    def on_page(self,i,text):
        self.results.append((i,text)); self.output.append(f'第 {i+1} 页'); self.output.insertPlainText(text+'\n'); self.statusBar().showMessage(f'已识别第 {i+1} 页')
    def export(self,as_html):
        ext='html' if as_html else 'txt'; path,_=QFileDialog.getSaveFileName(self,'导出','result.'+ext,ext.upper()+' (*.'+ext+')')
        if not path: return
        if as_html:
            content='<!doctype html><meta charset="utf-8"><title>OCR</title>'+''.join(f'<h2>第 {i+1} 页</h2><pre style="white-space:pre-wrap">{html.escape(t)}</pre>' for i,t in self.results)
        else: content='\n\n'.join(f'第 {i+1} 页\n{t}' for i,t in self.results)
        Path(path).write_text(content,encoding='utf8')
    def closeEvent(self,e):
        if self.worker and self.worker.isRunning():
            self.worker.requestInterruption(); QMessageBox.information(self,'请稍候','当前页识别结束后再关闭软件。'); e.ignore(); return
        if self.doc: self.doc.close()
        self.store.db.close(); e.accept()

def main():
    app=QApplication(sys.argv); w=MainWindow(); w.show(); sys.exit(app.exec())
