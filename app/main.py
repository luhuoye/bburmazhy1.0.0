import json, sys, html, traceback
from pathlib import Path
from PySide6.QtCore import Qt, QThread, Signal, QTimer, QSize
from PySide6.QtGui import QIcon, QColor, QBrush
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QHBoxLayout,QVBoxLayout,QListWidget,QLabel,QPushButton,QFileDialog,QInputDialog,QMessageBox,QTextEdit,QSplitter,QSlider,QDialog,QLineEdit,QListWidgetItem,QToolTip,QComboBox,QSpinBox)
from .paths import get_resource_path
from .mapping_store import MappingStore
from .document import Document
from .selector import BoxSelector,pixmap
from .ocr import NuosuOCR
from .pinyin_check import PinyinChecker
from .word_export import export_word

class Worker(QThread):
    page_done=Signal(int,str)
    error=Signal(str)
    def __init__(self,path,count):
        super().__init__(); self.path=path; self.count=count; self.auto_correct=False; self.references=[]
    def run(self):
        doc=None
        try:
            doc=Document(self.path); engine=NuosuOCR(); engine.set_references(self.references); checker=PinyinChecker()
            for i in range(self.count):
                if self.isInterruptionRequested(): break
                image=doc.render(i,200)
                raw=engine.recognize(image)
                checked, notes=checker.check(raw, self.auto_correct)
                self.page_done.emit(i, checked + ("\n\n【校验记录】\n" + "\n".join(notes) if notes else ""))
        except Exception: self.error.emit(traceback.format_exc())
        finally:
            if doc: doc.close()

class SearchWorker(QThread):
    found = Signal(int, str)
    error = Signal(str)
    def __init__(self, path, pages, query):
        super().__init__(); self.path=path; self.pages=pages; self.query=query.casefold()
    def run(self):
        doc=None
        try:
            doc=Document(self.path); engine=NuosuOCR()
            for page in self.pages:
                if self.isInterruptionRequested(): break
                text=engine.recognize(doc.render(page,200))
                if self.query in text.casefold(): self.found.emit(page,text)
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

class PageSlider(QSlider):
    def __init__(self):
        super().__init__(Qt.Horizontal)
        self.sliderMoved.connect(self.show_page)
    def show_page(self,value):
        QToolTip.showText(self.mapToGlobal(self.rect().center()), f'第 {value+1} / {self.maximum()+1} 页', self)

class SampleList(QListWidget):
    double_clicked=Signal()
    triple_clicked=Signal()
    right_double_clicked=Signal(int)
    right_clicked=Signal(int)
    def __init__(self):
        super().__init__(); self.click_count=0; self.last_id=None
        self.timer=QTimer(self); self.timer.setSingleShot(True); self.timer.timeout.connect(self.finish)
        self.setIconSize(QSize(96,72))
        # Defer the context menu until Qt can distinguish a right double click.
        self.right_timer=QTimer(self); self.right_timer.setSingleShot(True)
        self.right_pending=None
        self.right_timer.timeout.connect(self.finish_right)
    def finish_right(self):
        sid=self.right_pending; self.right_pending=None
        if sid is not None: self.right_clicked.emit(sid)
    def mousePressEvent(self,e):
        if e.button()==Qt.RightButton:
            item=self.itemAt(e.position().toPoint())
            if item:
                self.setCurrentItem(item); self.right_pending=int(item.data(Qt.UserRole)); self.right_timer.start(QApplication.doubleClickInterval())
            e.accept(); return
        if e.button()==Qt.LeftButton:
            item=self.itemAt(e.position().toPoint())
            sid=item.data(Qt.UserRole) if item else None
            if sid is not None and sid==self.last_id and self.timer.isActive():
                self.click_count+=1
            else:
                self.click_count=1; self.last_id=sid
            self.timer.start(QApplication.doubleClickInterval())
            if self.click_count==3:
                self.timer.stop(); self.click_count=0; self.triple_clicked.emit()
        super().mousePressEvent(e)
    def mouseDoubleClickEvent(self,e):
        if e.button()==Qt.RightButton:
            self.right_timer.stop(); self.right_pending=None
            item=self.itemAt(e.position().toPoint())
            if item:
                self.setCurrentItem(item)
                self.right_double_clicked.emit(int(item.data(Qt.UserRole)))
            e.accept(); return
        if e.button()==Qt.LeftButton:
            # Qt delivers the second press as a double-click event.
            self.click_count=2; self.timer.start(QApplication.doubleClickInterval())
        super().mouseDoubleClickEvent(e)
    def finish(self):
        if self.click_count==2: self.double_clicked.emit()
        self.click_count=0

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle('bburmazhy 1.0.9'); self.resize(1250,800)
        self.review=None; self.search_worker=None; self.search_hits=[]; self.store=MappingStore(); self.doc=None; self.page=0; self.image=None; self.worker=None; self.results=[]
        self.chars=json.loads(get_resource_path('data/yi_chars_1165.json').read_text(encoding='utf8'))
        root=QWidget(); self.setCentralWidget(root); layout=QVBoxLayout(root); bar=QHBoxLayout(); layout.addLayout(bar)
        def button(text,fn,lay):
            b=QPushButton(text); b.clicked.connect(fn); lay.addWidget(b); return b
        button('识别',self.recognize,bar); button('识别与校对',self.open_review,bar); button('导入 PDF/图片',self.open_file,bar)
        button('导出 Word',self.export_word,bar); button('搜索',self.search,bar)
        button('导出 TXT',lambda:self.export(False),bar); button('导出 HTML',lambda:self.export(True),bar)
        split=QSplitter(); layout.addWidget(split,3)
        left=QWidget(); ll=QVBoxLayout(left)
        self.char_search=QLineEdit(); self.char_search.setPlaceholderText('搜索彝文'); ll.addWidget(self.char_search)
        self.pinyin=json.loads(get_resource_path('data/yi_pinyin.json').read_text(encoding='utf8'))
        self.sort_mode=QComboBox(); self.sort_mode.addItems(['默认顺序','数量排序','拼音排序']); ll.addWidget(self.sort_mode)
        self.sort_order=QComboBox(); self.sort_order.addItems(['正序','倒序']); ll.addWidget(self.sort_order)
        self.color_filter=QComboBox(); self.color_filter.addItems(['全部颜色','黑色','白色','绿色','蓝色','紫色','红色','粉色']); ll.addWidget(self.color_filter)
        self.color_counts=QLabel(); self.color_counts.setWordWrap(True); ll.addWidget(self.color_counts)
        self.list=QListWidget(); ll.addWidget(self.list)
        self.sort_mode.currentIndexChanged.connect(self.refresh_counts)
        self.sort_order.currentIndexChanged.connect(self.refresh_counts)
        self.color_filter.currentIndexChanged.connect(self.filter_chars); split.addWidget(left)
        button("刷新",self.refresh_counts,ll)
        self.char_search.textChanged.connect(self.filter_chars)
        middle=QWidget(); ml=QVBoxLayout(middle); self.view=BoxSelector(); ml.addWidget(self.view)
        nav=QHBoxLayout(); ml.addLayout(nav); button('上一页',lambda:self.turn(-1),nav); button('下一页',lambda:self.turn(1),nav); self.page_label=QLabel(); nav.addWidget(self.page_label)
        offset_row=QHBoxLayout(); ml.addLayout(offset_row)
        offset_row.addWidget(QLabel('前置页 A'))
        self.offset=QSpinBox(); self.offset.setRange(0,1000000); self.offset.setValue(0); offset_row.addWidget(self.offset)
        offset_row.addWidget(QLabel('+ 正文页 B'))
        self.body_page=QSpinBox(); self.body_page.setRange(1,1000000); offset_row.addWidget(self.body_page)
        self.pdf_page_label=QLabel('= PDF 页 C'); offset_row.addWidget(self.pdf_page_label)
        button('跳转',self.jump_body,offset_row)
        button('设为默认',self.save_offset,offset_row)
        from PySide6.QtCore import QSettings
        self.settings=QSettings('bburmazhy','bburmazhy')
        self.offset.setValue(int(self.settings.value('page_offset',0)))
        self.offset.valueChanged.connect(self.update_page_calc)
        self.body_page.valueChanged.connect(self.update_page_calc)
        self.body_page.editingFinished.connect(self.jump_body)
        self.offset.lineEdit().returnPressed.connect(self.jump_body)
        self.body_page.lineEdit().returnPressed.connect(self.jump_body)
        self.slider=PageSlider(); self.slider.setRange(0,0); self.slider.setTracking(False)
        nav.addWidget(self.slider,1); self.slider.valueChanged.connect(self.go_page); split.addWidget(middle)
        right=QWidget(); rl=QVBoxLayout(right)
        self.sample_search=QLineEdit(); self.sample_search.setPlaceholderText('搜索全部已框选图片'); rl.addWidget(self.sample_search)
        self.all_samples=QPushButton('显示全部图片'); rl.addWidget(self.all_samples); self.all_samples.clicked.connect(self.show_all_samples)
        self.show_all=False
        self.samples=SampleList(); self.samples.setIconSize(QSize(120,110)); rl.addWidget(self.samples)
        self.sample=None; self.samples.currentItemChanged.connect(self.choose_sample)
        self.samples.double_clicked.connect(self.enlarge_sample)
        self.return_location=None; self.jump_sample_id=None
        self.samples.right_double_clicked.connect(self.toggle_sample_jump)
        self.samples.right_clicked.connect(self.sample_menu)
        from PySide6.QtWidgets import QStackedWidget
        self.sample_stack=QStackedWidget(); rl.removeWidget(self.samples)
        self.sample_stack.addWidget(self.samples)
        self.box_preview=QLabel(); self.box_preview.setAlignment(Qt.AlignCenter)
        self.sample_stack.addWidget(self.box_preview); rl.addWidget(self.sample_stack)
        self.preview_key=None
        self.view.saved_double_clicked.connect(self.preview_box)
        self.view.saved_context.connect(self.box_menu)
        self.sample_search.textChanged.connect(self.refresh_samples)
        split.addWidget(right); split.setSizes([170,850,250])
        from PySide6.QtWidgets import QCheckBox
        self.auto_correct=QCheckBox('自动修正（仅唯一近似候选）'); self.auto_correct.setChecked(False)
        layout.addWidget(self.auto_correct)
        self.output=QTextEdit(); self.output.setPlaceholderText('识别结果'); layout.addWidget(self.output,1)
        self.list.currentItemChanged.connect(self.preview_char); self.view.selected.connect(self.bind); self.refresh_counts()
        default = get_resource_path('data/dictionary/彝汉大词典.pdf')
        if default.is_file():
            self.open_doc(default)
        else:
            self.statusBar().showMessage('未内置词典，请点击“导入 PDF/图片”')
    def open_doc(self,path):
        try:
            doc=Document(path); image=doc.render(0,300)
            if self.doc: self.doc.close()
            self.doc=doc; self.page=0; self.image=image; self.view.show_image(image); self.show_saved_boxes(); self.update_nav()
        except Exception as e: self.statusBar().showMessage(str(e)); QMessageBox.warning(self,'打开失败',str(e))
    def show_saved_boxes(self):
        if self.doc:
            self.view.show_saved_boxes(self.store.page_boxes(str(self.doc.path), self.page+1))
    def open_file(self):
        path,_=QFileDialog.getOpenFileName(self,'导入','', 'PDF/图片 (*.pdf *.png *.jpg *.jpeg *.bmp *.tif *.tiff)')
        if path: self.open_doc(path)
    def update_nav(self):
        if not self.doc: return
        self.slider.blockSignals(True)
        self.slider.setRange(0, max(0,self.doc.count-1)); self.slider.setValue(self.page)
        self.slider.setEnabled(self.doc.count > 1); self.slider.blockSignals(False)
        self.page_label.setText(f'{self.page+1} / {self.doc.count}')
        self.body_page.blockSignals(True)
        self.body_page.setValue(max(1,self.page+1-self.offset.value()))
        self.body_page.blockSignals(False); self.update_page_calc()
    def update_page_calc(self,*args):
        self.pdf_page_label.setText('= '+str(self.offset.value()+self.body_page.value())+' (PDF)')
    def save_offset(self):
        self.settings.setValue('page_offset',self.offset.value())
        self.statusBar().showMessage('前置页数默认值已保存')
    def jump_body(self):
        if not self.doc: return
        p=self.offset.value()+self.body_page.value()
        if not 1<=p<=self.doc.count:
            QMessageBox.warning(self,'页码无效',f'PDF 页码 {p} 超出 1–{self.doc.count}。'); return
        self.go_page(p-1)
    def turn(self,delta):
        self.go_page(self.page+delta)
    def go_page(self,p):
        if not self.doc or not 0<=p<self.doc.count or p==self.page: return
        try:
            im=self.doc.render(p,300); self.page=p; self.image=im; self.view.show_image(im); self.show_saved_boxes(); self.update_nav()
        except Exception as e:
            self.update_nav(); QMessageBox.warning(self,'渲染失败',str(e))
    def select_mode(self):
        self.view.setFocus(); self.statusBar().showMessage('左键拖动框选，Enter 确认')
    def bind(self,box):
        if not self.doc: return
        c,ok=QInputDialog.getText(self,'绑定文字','输入彝文或其他语言文字：')
        c=c.strip()
        if not ok or not c: return
        self.store.add(c,self.image.crop(box),self.page+1,box,str(self.doc.path))
        self.show_saved_boxes(); self.update_bound_count(c)
        self.statusBar().showMessage('绑定成功')
    def update_bound_count(self,c):
        # Update in place: do not re-sort or scroll while collecting samples.
        counts=self.store.counts(); n=counts.get(c,0)
        name,color=self.count_color(n)
        for i in range(self.list.count()):
            item=self.list.item(i)
            if item.data(Qt.UserRole)==c:
                self.paint_char_item(item,c,n,name,color)
                self.apply_item_filter(item)
                break
        else:
            item=QListWidgetItem(); item.setData(Qt.UserRole,c)
            self.paint_char_item(item,c,n,name,color)
            self.list.addItem(item); self.apply_item_filter(item)
        self.update_color_summary()
        self.refresh_samples()
    def paint_char_item(self,item,c,n,name,color):
        item.setText(f'{c}  ({n})  {self.pinyin.get(c,"")}')
        item.setData(Qt.UserRole+1,name)
        # Fill the entire row; keep text readable on every background.
        bg={'黑色':'#000000','白色':'#FFFFFF','绿色':'#62E887','蓝色':'#67B5FF','紫色':'#D69AFF','红色':'#FF7777','粉色':'#FFC0CB'}[name]
        item.setBackground(QBrush(QColor(bg)))
        item.setForeground(QBrush(QColor('#FFFFFF' if name=='黑色' else '#000000')))
        item.setToolTip(f'{self.pinyin.get(c,"")} | {name} | {n} 个')
    @staticmethod
    def count_color(n):
        if n==0: return '黑色','#000000'
        if n<=10: return '白色','#FFFFFF'
        if n<=50: return '绿色','#008000'
        if n<=200: return '蓝色','#0000FF'
        if n<=500: return '紫色','#800080'
        if n<=1000: return '红色','#FF0000'
        return '粉色','#FFC0CB'
    def pinyin_key(self,c):
        initials="b p bb nb hm m f v d t dd nd hn n hl l g k gg mg hx ng h w z c zz nz s ss zh ch rr nr sh r j q jj nj ny x y".split()
        vowels="i ie a uo o e u ur y yr".split()
        s=self.pinyin.get(c,'').lower()
        tone=3
        if s and s[-1] in 'txp':
            tone={'t':1,'x':2,'p':4}[s[-1]]; s=s[:-1]
        for i,initial in sorted(enumerate(initials),key=lambda x:-len(x[1])):
            if s.startswith(initial) and s[len(initial):] in vowels:
                return (i+1,vowels.index(s[len(initial):]),tone,ord(c))
        if s in vowels: return (0,vowels.index(s),tone,ord(c))
        return (999,999,tone,ord(c))
    def update_color_summary(self):
        totals={name:0 for name in ['黑色','白色','绿色','蓝色','紫色','红色','粉色']}
        counts=self.store.counts()
        for c in self.chars:
            name,_=self.count_color(counts.get(c,0)); totals[name]+=1
        self.color_counts.setText('\n'.join(f'{name}：{n} 字' for name,n in totals.items()))
    def refresh_counts(self,*args):
        self.update_color_summary()
        counts=self.store.counts()
        current=self.list.currentItem()
        selected=current.data(Qt.UserRole) if current else None
        scroll=self.list.verticalScrollBar().value()
        mode=self.sort_mode.currentIndex()
        if mode==1: key=lambda c:(counts.get(c,0),ord(c))
        elif mode==2: key=self.pinyin_key
        else: key=lambda c:ord(c)
        ordered=sorted(self.chars,key=key,reverse=self.sort_order.currentIndex()==1)
        # Non-standard entries always follow all 1165 Yi characters.
        others=sorted((c for c in counts if c not in set(self.chars)),key=str.casefold,
                      reverse=self.sort_order.currentIndex()==1)
        self.list.blockSignals(True); self.list.clear()
        for c in ordered+others:
            n=counts.get(c,0); name,color=self.count_color(n)
            item=QListWidgetItem(); item.setData(Qt.UserRole,c)
            self.paint_char_item(item,c,n,name,color); self.list.addItem(item)
            if c==selected: self.list.setCurrentItem(item)
        self.list.blockSignals(False)
        self.filter_chars(); self.list.verticalScrollBar().setValue(scroll)
        self.refresh_samples()
    def apply_item_filter(self,item):
        q=self.char_search.text().strip().casefold(); color=self.color_filter.currentText()
        c=item.data(Qt.UserRole)
        item.setHidden((q not in c.casefold() and q not in self.pinyin.get(c,'').casefold()) or
                       (color!='全部颜色' and item.data(Qt.UserRole+1)!=color))
    def filter_chars(self,*args):
        for i in range(self.list.count()): self.apply_item_filter(self.list.item(i))
    def show_all_samples(self):
        self.show_all=True; self.sample_search.clear(); self.refresh_samples()
    def preview_char(self,c,previous=None):
        self.show_all=False; self.refresh_samples()
    def refresh_samples(self,*args):
        q=self.sample_search.text().strip().casefold()
        char=self.list.currentItem().data(Qt.UserRole) if self.list.currentItem() else None
        self.samples.clear(); self.sample=None
        for sid,c,page in self.store.samples(None if q or self.show_all else char):
            label=f'{c}  第 {page} 页  #{sid}'
            if q and q not in label.casefold(): continue
            item=QListWidgetItem(label); item.setData(Qt.UserRole,sid)
            sample=self.store.sample_by_id(sid)
            if sample:
                from PySide6.QtGui import QPixmap, QPainter, QPen, QColor, QFont
                pm=pixmap(sample[0]).scaled(100,80,Qt.KeepAspectRatio,Qt.SmoothTransformation)
                canvas=QPixmap(120,110); canvas.fill(Qt.white)
                painter=QPainter(canvas); painter.drawPixmap((120-pm.width())//2,4,pm)
                painter.setPen(QPen(QColor("#d03030"),1)); painter.drawRect(1,1,117,84)
                painter.setPen(QColor("black")); painter.drawText(0,87,120,22,Qt.AlignCenter,c); painter.end()
                item.setIcon(QIcon(canvas)); item.setSizeHint(QSize(150,120))
            self.samples.addItem(item)
        if self.samples.count(): self.samples.setCurrentRow(0)
    def choose_sample(self,item,previous=None):
        self.sample=self.store.sample_by_id(item.data(Qt.UserRole)) if item else None
    def enlarge_sample(self):
        if not self.sample: return
        dlg=QDialog(self); dlg.setWindowTitle('框选图片'); lay=QVBoxLayout(dlg)
        label=QLabel(); label.setAlignment(Qt.AlignCenter)
        pm=pixmap(self.sample[0]); label.setPixmap(pm.scaled(800,650,Qt.KeepAspectRatio,Qt.SmoothTransformation)); lay.addWidget(label); dlg.exec()
    def toggle_sample_jump(self,sid):
        if self.jump_sample_id==sid and self.return_location:
            source,page=self.return_location
            self.return_location=None; self.jump_sample_id=None
            if source and Path(source).is_file():
                if not self.doc or str(self.doc.path)!=source: self.open_doc(source)
                if self.doc and str(self.doc.path)==source: self.go_page(page)
            return
        sample=self.store.sample_by_id(sid)
        if not sample: return
        old=(str(self.doc.path),self.page) if self.doc else None
        _,page,bbox,source=sample
        if not source or not Path(source).is_file():
            QMessageBox.warning(self,'无法跳转','原始文件不存在，请重新导入。'); return
        if not self.doc or str(self.doc.path)!=source: self.open_doc(source)
        if not self.doc or str(self.doc.path)!=source or not 1<=page<=self.doc.count: return
        self.go_page(page-1)
        self.return_location=old; self.jump_sample_id=sid
        self.statusBar().showMessage(f'已跳转 PDF 第 {page} 页；再次右键双击同一图片返回。')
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
    def sample_menu(self,sid):
        from PySide6.QtWidgets import QMenu
        sample=self.store.sample_by_id(sid)
        if not sample: return
        row=next((r for r in self.store.samples() if r[0]==sid),None)
        if not row: return
        menu=QMenu(self); edit=menu.addAction('修改对应文字'); delete=menu.addAction('删除图片'); export=menu.addAction('导出 PNG')
        action=menu.exec(self.samples.cursor().pos())
        if action==edit:
            c,ok=QInputDialog.getText(self,'修改对应文字','输入彝文或其他语言文字：',text=row[1])
            if ok and c.strip(): self.store.update_char(sid,c.strip()); self.refresh_counts()
        elif action==delete:
            if QMessageBox.question(self,'删除图片','确定删除这张已框选图片？')==QMessageBox.Yes:
                self.store.delete_sample(sid); self.show_saved_boxes(); self.refresh_counts()
        elif action==export: self.export_sample(sid,row[1])
    def export_sample(self,sid,char):
        sample=self.store.sample_by_id(sid)
        if sample: self.save_crop(sample[0],char)
    def save_crop(self,image,char):
        import re
        safe=re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', char).strip(' .') or '文字'
        folder=QFileDialog.getExistingDirectory(self,'选择 PNG 导出文件夹')
        if not folder: return
        n=1
        while (Path(folder)/f'{safe}{n}.png').exists(): n+=1
        path=Path(folder)/f'{safe}{n}.png'
        try: image.save(path,'PNG'); self.statusBar().showMessage(f'已导出：{path}')
        except Exception as e: QMessageBox.warning(self,'导出失败',str(e))
    def preview_box(self,box):
        key=(str(self.doc.path),self.page+1,tuple(box)) if self.doc else None
        if key==self.preview_key:
            self.sample_stack.setCurrentWidget(self.samples); self.preview_key=None; return
        if not self.doc: return
        pm=pixmap(self.image.crop(box))
        self.box_preview.setPixmap(pm.scaled(max(120,self.sample_stack.width()),max(120,self.sample_stack.height()),Qt.KeepAspectRatio,Qt.SmoothTransformation))
        self.sample_stack.setCurrentWidget(self.box_preview); self.preview_key=key
    def box_menu(self,box):
        from PySide6.QtWidgets import QMenu
        if not self.doc: return
        sid=self.store.sample_at_box(str(self.doc.path),self.page+1,box)
        if sid is None: return
        row=next((r for r in self.store.samples() if r[0]==sid),None)
        if not row: return
        menu=QMenu(self); action=menu.addAction('导出框选区域为 PNG')
        if menu.exec(self.view.cursor().pos())==action: self.export_sample(sid,row[1])
    def open_review(self):
        if not self.doc: return
        if self.review and str(self.review.path)==str(self.doc.path):
            self.review.show(); self.review.raise_(); self.review.activateWindow(); return
        if self.worker and self.worker.isRunning(): return
        if self.review: self.review.dispose(); self.review.deleteLater()
        from .recognition_view import Review
        self.review=Review(self,str(self.doc.path),self.doc.count,self.store)
        self.review.show()
    def recognize(self):
        if self.worker and self.worker.isRunning(): return
        if not self.doc: return
        self.open_review()
        self.results=[]; self.output.clear(); self.worker=Worker(str(self.doc.path),self.doc.count)
        # Snapshot labels on the GUI thread; SQLite connections are thread-bound.
        self.worker.references=[]
        for sid,c,page in self.store.samples():
            row=self.store.sample_by_id(sid)
            if row: self.worker.references.append((c,row[0]))
        self.worker.auto_correct=self.auto_correct.isChecked(); self.worker.page_done.connect(self.on_page); self.worker.error.connect(lambda s: QMessageBox.warning(self,'识别失败',s)); self.worker.start()
    def on_page(self,i,text):
        
        if self.review and self.doc and self.review.path==str(self.doc.path): self.review.add_page(i,text)
        self.results.append((i,text)); self.output.append(f'第 {i+1} 页'); self.output.insertPlainText(text+'\n'); self.statusBar().showMessage(f'已识别第 {i+1} 页')
    def export_word(self):
        if not self.results:
            QMessageBox.information(self,'Word','请先识别 PDF。'); return
        if self.worker and self.worker.isRunning():
            QMessageBox.information(self,'Word','请等待识别结束后导出。'); return
        path,_=QFileDialog.getSaveFileName(self,'导出 Word','彝汉大词典.docx','Word (*.docx)')
        if not path: return
        try:
            export_word(path, sorted(self.review.texts.items()) if self.review and self.review.path==str(self.doc.path) else self.results, self.doc)
            self.statusBar().showMessage('Word 已导出：'+path)
        except Exception as e: QMessageBox.warning(self,'导出失败',str(e))
    def search(self):
        if self.search_worker and self.search_worker.isRunning(): return
        if self.worker and self.worker.isRunning():
            QMessageBox.information(self,'搜索','请等待当前识别完成。'); return
        query,ok=QInputDialog.getText(self,'搜索','输入彝文、拼音或中文：')
        if not ok or not query.strip(): return
        query=query.strip(); q=query.casefold()
        mode,ok=QInputDialog.getItem(self,'搜索范围','选择搜索范围：',['当前 OCR 结果','已框选的 PDF 页面'],0,False)
        if not ok: return
        if mode=='已框选的 PDF 页面':
            if not self.doc: return
            pages=[p-1 for p in self.store.source_pages(str(self.doc.path)) if 1<=p<=self.doc.count]
            if not pages:
                QMessageBox.information(self,'搜索','当前文档没有已框选的页面。'); return
            self.search_hits=[]
            self.search_worker=SearchWorker(str(self.doc.path),pages,query)
            self.search_worker.found.connect(lambda p,t:self.search_hits.append((p,t)))
            self.search_worker.error.connect(lambda e: QMessageBox.warning(self,'搜索失败',e))
            self.search_worker.finished.connect(lambda:self.show_hits(self.search_hits,query))
            self.statusBar().showMessage('正在识别已框选页面以搜索…'); self.search_worker.start(); return
        self.show_hits([(p,t) for p,t in self.results if q in t.casefold()],query)
    def show_hits(self,hits,query):
        if not hits:
            QMessageBox.information(self,'搜索','未找到匹配内容。'); return
        q=query.casefold(); labels=[]
        for p,t in hits:
            at=t.casefold().find(q)
            labels.append(f'第 {p+1} 页：'+t[max(0,at-25):at+len(q)+45].replace('\n',' '))
        label,ok=QInputDialog.getItem(self,'搜索结果','选择页面：',labels,0,False)
        if ok:
            page,text=hits[labels.index(label)]
            self.go_page(page)
            self.statusBar().showMessage(f'第 {page+1} 页：'+text[:120].replace('\n',' '))
            QMessageBox.information(self,'页面识别文本',text)
    def export(self,as_html):
        ext='html' if as_html else 'txt'; path,_=QFileDialog.getSaveFileName(self,'导出','result.'+ext,ext.upper()+' (*.'+ext+')')
        if not path: return
        pages=sorted(self.review.texts.items()) if self.review and self.doc and self.review.path==str(self.doc.path) else self.results
        if as_html:
            content='<!doctype html><meta charset="utf-8"><title>OCR</title>'+''.join(f'<h2>第 {i+1} 页</h2><pre style="white-space:pre-wrap">{html.escape(t)}</pre>' for i,t in pages)
        else: content='\n\n'.join(f'第 {i+1} 页\n{t}' for i,t in pages)
        Path(path).write_text(content,encoding='utf8')
    def closeEvent(self,e):
        if self.search_worker and self.search_worker.isRunning():
            self.search_worker.requestInterruption(); e.ignore(); return
        if self.worker and self.worker.isRunning():
            self.worker.requestInterruption(); QMessageBox.information(self,'请稍候','当前页识别结束后再关闭软件。'); e.ignore(); return
        if self.doc: self.doc.close()
        if self.review: self.review.dispose()
        self.store.db.close(); e.accept()

def main():
    app=QApplication(sys.argv); w=MainWindow(); w.show(); sys.exit(app.exec())
