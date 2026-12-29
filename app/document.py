from pathlib import Path
from PIL import Image, ImageOps

class Document:
    def __init__(self, path):
        self.path = Path(path).resolve()
        self.pdf = self.path.suffix.lower() == '.pdf'
        if self.pdf:
            import pdfsieve
            self.doc = pdfsieve.open(str(self.path))
            self.count = self.doc.page_count
        else:
            with Image.open(self.path) as im: im.verify()
            self.count = 1
    def render(self, page, dpi=200):
        if not 0 <= page < self.count: raise IndexError(page)
        if self.pdf:
            import pdfpainter
            return pdfpainter.render_pdf(str(self.path), page=page, dpi=dpi).convert('RGB')
        with Image.open(self.path) as im: return ImageOps.exif_transpose(im).convert('RGB')
    def close(self):
        if self.pdf: self.doc.close()
