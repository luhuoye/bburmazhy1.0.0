import sqlite3, io, json
from PIL import Image
from .paths import data_dir

class MappingStore:
    def __init__(self):
        self.db = sqlite3.connect(data_dir() / 'mapping.sqlite3')
        self.db.execute('CREATE TABLE IF NOT EXISTS samples (id INTEGER PRIMARY KEY, yi_char TEXT NOT NULL, image_blob BLOB NOT NULL, source_page INTEGER, bbox TEXT, source TEXT)')
        self.db.execute('CREATE INDEX IF NOT EXISTS idx_char ON samples(yi_char)')
        self.db.commit()
    def add(self, char, image, page, bbox, source):
        buf = io.BytesIO(); image.save(buf, format='PNG')
        with self.db:
            self.db.execute('INSERT INTO samples(yi_char,image_blob,source_page,bbox,source) VALUES(?,?,?,?,?)', (char,buf.getvalue(),page,json.dumps(bbox),source))
    def latest(self, char):
        row = self.db.execute('SELECT image_blob FROM samples WHERE yi_char=? ORDER BY id DESC LIMIT 1',(char,)).fetchone()
        return Image.open(io.BytesIO(row[0])).copy() if row else None
    def latest_sample(self, char):
        row = self.db.execute('SELECT image_blob,source_page,bbox,source FROM samples WHERE yi_char=? ORDER BY id DESC LIMIT 1', (char,)).fetchone()
        if not row: return None
        return (Image.open(io.BytesIO(row[0])).copy(), row[1], json.loads(row[2]), row[3])
    def missing(self, chars):
        present = {r[0] for r in self.db.execute('SELECT DISTINCT yi_char FROM samples')}
        return [c for c in chars if c not in present]

    def source_pages(self, source):
        return [r[0] for r in self.db.execute('SELECT DISTINCT source_page FROM samples WHERE source=? AND source_page IS NOT NULL ORDER BY source_page', (str(source),))]

    def samples(self, char=None):
        if char is None:
            return self.db.execute('SELECT id,yi_char,source_page FROM samples ORDER BY id DESC').fetchall()
        return self.db.execute('SELECT id,yi_char,source_page FROM samples WHERE yi_char=? ORDER BY id DESC',(char,)).fetchall()
    def sample_by_id(self, sample_id):
        row=self.db.execute('SELECT image_blob,source_page,bbox,source FROM samples WHERE id=?',(sample_id,)).fetchone()
        if not row: return None
        return (Image.open(io.BytesIO(row[0])).copy(),row[1],json.loads(row[2]),row[3])

    def counts(self):
        return dict(self.db.execute("SELECT yi_char, COUNT(*) FROM samples GROUP BY yi_char"))

    def page_boxes(self, source, page):
        rows = self.db.execute('SELECT yi_char,bbox FROM samples WHERE source=? AND source_page=?', (str(source), page)).fetchall()
        boxes = []
        for char, raw in rows:
            try:
                box = json.loads(raw)
                if len(box) == 4 and box[2] > box[0] and box[3] > box[1]:
                    boxes.append((char, box))
            except (TypeError, ValueError, IndexError):
                continue
        return boxes

    def update_char(self, sample_id, char):
        with self.db:
            self.db.execute('UPDATE samples SET yi_char=? WHERE id=?', (char, sample_id))

    def delete_sample(self, sample_id):
        with self.db:
            self.db.execute('DELETE FROM samples WHERE id=?', (sample_id,))

    def sample_at_box(self, source, page, bbox):
        rows=self.db.execute('SELECT id,bbox FROM samples WHERE source=? AND source_page=? ORDER BY id DESC', (str(source),page)).fetchall()
        for sid, raw in rows:
            try:
                if tuple(json.loads(raw)) == tuple(bbox): return sid
            except (TypeError, ValueError): pass
        return None

    # Bounding boxes are stored as [left, top, right, bottom] in 300-DPI
    # rendered-image pixels. Preserve the existing schema for 1.0.8 databases.
