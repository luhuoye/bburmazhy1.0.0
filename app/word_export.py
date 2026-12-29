"""Editable OCR text, with original page images for layout reference."""
from io import BytesIO
from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH

def export_word(path, pages, source=None):
    doc = Document()
    section = doc.sections[0]
    section.top_margin = section.bottom_margin = Inches(.55)
    section.left_margin = section.right_margin = Inches(.55)
    style = doc.styles['Normal']
    style.font.name = 'Microsoft YaHei'
    style.font.size = Pt(11)
    style.paragraph_format.space_after = Pt(0)
    for n, (page, text) in enumerate(pages):
        if n: doc.add_page_break()
        doc.add_heading(f'第 {page+1} 页', level=2)
        for line in text.splitlines():
            doc.add_paragraph(line)
    if source and pages:
        doc.add_page_break(); doc.add_heading('原 PDF 页面参考', 1)
        for n,(page,_) in enumerate(pages):
            if n: doc.add_page_break()
            doc.add_paragraph(f'第 {page+1} 页')
            im=source.render(page,120); buf=BytesIO(); im.save(buf,format='PNG'); buf.seek(0)
            width=min(7.1, 8.8*im.width/im.height)
            doc.add_picture(buf,width=Inches(width))
    doc.save(path)
