"""Banco de dados SQLite do pdf-explorer."""
import hashlib
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from . import paths

SCHEMA = """
CREATE TABLE IF NOT EXISTS pdfs (
    id INTEGER PRIMARY KEY,
    path TEXT NOT NULL UNIQUE,
    filename TEXT NOT NULL,
    file_hash TEXT,
    title TEXT DEFAULT '',
    authors TEXT DEFAULT '',
    journal TEXT DEFAULT '',
    year TEXT DEFAULT '',
    doi TEXT DEFAULT '',
    abstract TEXT DEFAULT '',
    pages INTEGER DEFAULT 0,
    note_file TEXT,
    added_at TEXT,
    last_opened TEXT
);
CREATE INDEX IF NOT EXISTS idx_pdfs_hash ON pdfs(file_hash);
CREATE INDEX IF NOT EXISTS idx_pdfs_path ON pdfs(path);
CREATE TABLE IF NOT EXISTS folders (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    color TEXT DEFAULT '#e0b040'
);
CREATE TABLE IF NOT EXISTS folder_pdfs (
    folder_id INTEGER REFERENCES folders(id) ON DELETE CASCADE,
    pdf_id INTEGER REFERENCES pdfs(id) ON DELETE CASCADE,
    PRIMARY KEY (folder_id, pdf_id)
);
CREATE TABLE IF NOT EXISTS tags (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE
);
CREATE TABLE IF NOT EXISTS pdf_tags (
    pdf_id INTEGER REFERENCES pdfs(id) ON DELETE CASCADE,
    tag_id INTEGER REFERENCES tags(id) ON DELETE CASCADE,
    PRIMARY KEY (pdf_id, tag_id)
);
CREATE TABLE IF NOT EXISTS scanned_dirs (
    path TEXT PRIMARY KEY,
    scanned_at TEXT
);
CREATE TABLE IF NOT EXISTS annotations (
    id INTEGER PRIMARY KEY,
    pdf_id INTEGER REFERENCES pdfs(id) ON DELETE CASCADE,
    page INTEGER NOT NULL,              -- 0..n-1
    kind TEXT NOT NULL,                 -- highlight | underline | box | draw | sticky
    category TEXT DEFAULT '',
    color TEXT DEFAULT '#f1c40f',
    geometry TEXT NOT NULL,             -- JSON: retângulos ou pontos, em pontos do PDF
    text TEXT DEFAULT '',               -- texto marcado (destaque/sublinhado)
    comment TEXT DEFAULT '',            -- texto da nota adesiva ou comentário
    created_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_annot_pdf ON annotations(pdf_id, page);
CREATE TABLE IF NOT EXISTS ocr_pages (
    pdf_id INTEGER REFERENCES pdfs(id) ON DELETE CASCADE,
    page INTEGER NOT NULL,
    chars TEXT NOT NULL,                -- JSON: [x0, y0, x1, y1, letra, linha]
    created_at TEXT,
    PRIMARY KEY (pdf_id, page)
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT
);
"""

# Campos acrescentados depois da primeira versão (o banco antigo ganha essas colunas ao abrir)
EXTRA_COLUMNS = ("volume", "issue", "page_range", "publisher", "item_type", "url")

PDF_FIELDS = ("title", "authors", "journal", "year", "doi", "abstract") + EXTRA_COLUMNS + (
              "pages", "note_file", "last_opened", "path", "filename")


def file_hash(path) -> str:
    """Hash rápido: tamanho + primeiros 2 MB. Serve para achar duplicatas."""
    p = Path(path)
    h = hashlib.sha1(str(p.stat().st_size).encode())
    with open(p, "rb") as f:
        h.update(f.read(2 * 1024 * 1024))
    return h.hexdigest()


def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class Database:
    def __init__(self, path=None):
        self.con = sqlite3.connect(str(path or paths.DB_FILE))
        self.con.row_factory = sqlite3.Row
        self.con.execute("PRAGMA foreign_keys = ON")
        self.con.executescript(SCHEMA)
        have = {r["name"] for r in self.con.execute("PRAGMA table_info(pdfs)")}
        for col in EXTRA_COLUMNS:
            if col not in have:
                self.con.execute(f"ALTER TABLE pdfs ADD COLUMN {col} TEXT DEFAULT ''")
        self.has_fts = self._create_search_tables()
        self.con.commit()
        self._batch = 0

    def _commit(self):
        if not self._batch:
            self.con.commit()

    @contextmanager
    def transaction(self):
        """Agrupa muitas gravações num único commit. Num pendrive cada commit custa caro,
        então importar centenas de PDFs fica muito mais rápido assim."""
        self._batch += 1
        try:
            yield
        finally:
            self._batch -= 1
            if not self._batch:
                self.con.commit()

    def close(self):
        self.con.close()

    # ---------- configurações ----------
    def get_setting(self, key, default=None):
        row = self.con.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        if row is None:
            return default
        try:
            return json.loads(row["value"])
        except (TypeError, ValueError):
            return default

    def set_setting(self, key, value):
        self.con.execute("INSERT OR REPLACE INTO settings(key, value) VALUES (?, ?)",
                         (key, json.dumps(value)))
        self._commit()

    # ---------- PDFs ----------
    def find_pdf(self, path=None, fhash=None):
        if path is not None:
            row = self.con.execute("SELECT * FROM pdfs WHERE path=?", (paths.to_store(path),)).fetchone()
            if row:
                return row
        if fhash:
            return self.con.execute("SELECT * FROM pdfs WHERE file_hash=?", (fhash,)).fetchone()
        return None

    def add_pdf(self, path, fhash=None, **meta):
        """Adiciona um PDF. Retorna (id, novo?)."""
        fhash = fhash or file_hash(path)
        existing = self.find_pdf(path, fhash)
        if existing:
            return existing["id"], False
        cur = self.con.execute(
            "INSERT INTO pdfs(path, filename, file_hash, title, authors, year, pages, added_at)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (paths.to_store(path), Path(path).name, fhash,
             meta.get("title") or Path(path).stem, meta.get("authors", ""),
             meta.get("year", ""), meta.get("pages", 0), now()))
        self._commit()
        return cur.lastrowid, True

    def pdf(self, pdf_id):
        return self.con.execute("SELECT * FROM pdfs WHERE id=?", (pdf_id,)).fetchone()

    def pdf_path(self, pdf_id) -> Path:
        return paths.from_store(self.pdf(pdf_id)["path"])

    def update_pdf(self, pdf_id, **fields):
        fields = {k: v for k, v in fields.items() if k in PDF_FIELDS}
        if "path" in fields:
            fields["path"] = paths.to_store(fields["path"])
        if not fields:
            return
        cols = ", ".join(f"{k}=?" for k in fields)
        self.con.execute(f"UPDATE pdfs SET {cols} WHERE id=?", (*fields.values(), pdf_id))
        self._commit()

    def remove_pdfs(self, pdf_ids):
        self.con.executemany("DELETE FROM pdfs WHERE id=?", [(i,) for i in pdf_ids])
        if self.has_fts:
            self.con.executemany("DELETE FROM search_fts WHERE pdf_id=?", [(i,) for i in pdf_ids])
            self.con.executemany("DELETE FROM search_state WHERE pdf_id=?", [(i,) for i in pdf_ids])
        self._commit()

    def pdfs(self, folder=None, search="", tag=None):
        """folder: None=todos, 'unfiled'=sem pasta, int=id da pasta."""
        sql = "SELECT p.* FROM pdfs p"
        where, args = [], []
        if folder == "unfiled":
            where.append("NOT EXISTS (SELECT 1 FROM folder_pdfs fp WHERE fp.pdf_id=p.id)")
        elif isinstance(folder, int):
            sql += " JOIN folder_pdfs fp ON fp.pdf_id=p.id"
            where.append("fp.folder_id=?")
            args.append(folder)
        if tag:
            where.append("EXISTS (SELECT 1 FROM pdf_tags pt JOIN tags t ON t.id=pt.tag_id"
                         " WHERE pt.pdf_id=p.id AND t.name=?)")
            args.append(tag)
        if search:
            like = f"%{search}%"
            where.append("(p.title LIKE ? OR p.authors LIKE ? OR p.filename LIKE ?"
                         " OR p.journal LIKE ? OR p.year LIKE ? OR EXISTS (SELECT 1 FROM pdf_tags pt"
                         " JOIN tags t ON t.id=pt.tag_id WHERE pt.pdf_id=p.id AND t.name LIKE ?))")
            args += [like] * 6
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY p.title COLLATE NOCASE"
        return self.con.execute(sql, args).fetchall()

    def count_all(self):
        return self.con.execute("SELECT COUNT(*) FROM pdfs").fetchone()[0]

    def count_unfiled(self):
        return self.con.execute("SELECT COUNT(*) FROM pdfs p WHERE NOT EXISTS"
                                " (SELECT 1 FROM folder_pdfs fp WHERE fp.pdf_id=p.id)").fetchone()[0]

    def known_hashes(self):
        return {r[0] for r in self.con.execute("SELECT file_hash FROM pdfs")}

    def known_paths(self):
        return {str(paths.from_store(r[0])).lower() for r in self.con.execute("SELECT path FROM pdfs")}

    # ---------- pastas virtuais ----------
    def folders(self):
        return self.con.execute(
            "SELECT f.*, (SELECT COUNT(*) FROM folder_pdfs fp WHERE fp.folder_id=f.id) AS n"
            " FROM folders f ORDER BY f.name COLLATE NOCASE").fetchall()

    def add_folder(self, name, color="#e0b040"):
        cur = self.con.execute("INSERT INTO folders(name, color) VALUES (?,?)", (name, color))
        self._commit()
        return cur.lastrowid

    def rename_folder(self, folder_id, name):
        self.con.execute("UPDATE folders SET name=? WHERE id=?", (name, folder_id))
        self._commit()

    def set_folder_color(self, folder_id, color):
        self.con.execute("UPDATE folders SET color=? WHERE id=?", (color, folder_id))
        self._commit()

    def delete_folders(self, folder_ids):
        self.con.executemany("DELETE FROM folders WHERE id=?", [(i,) for i in folder_ids])
        self._commit()

    def add_to_folder(self, folder_id, pdf_ids):
        self.con.executemany("INSERT OR IGNORE INTO folder_pdfs(folder_id, pdf_id) VALUES (?,?)",
                             [(folder_id, i) for i in pdf_ids])
        self._commit()

    def remove_from_folder(self, folder_id, pdf_ids):
        self.con.executemany("DELETE FROM folder_pdfs WHERE folder_id=? AND pdf_id=?",
                             [(folder_id, i) for i in pdf_ids])
        self._commit()

    def folders_of(self, pdf_id):
        return self.con.execute(
            "SELECT f.* FROM folders f JOIN folder_pdfs fp ON fp.folder_id=f.id"
            " WHERE fp.pdf_id=? ORDER BY f.name COLLATE NOCASE", (pdf_id,)).fetchall()

    # ---------- tags ----------
    def tags(self):
        return [r[0] for r in self.con.execute(
            "SELECT t.name FROM tags t WHERE EXISTS (SELECT 1 FROM pdf_tags pt WHERE pt.tag_id=t.id)"
            " ORDER BY t.name COLLATE NOCASE")]

    def tags_of(self, pdf_id):
        return [r[0] for r in self.con.execute(
            "SELECT t.name FROM tags t JOIN pdf_tags pt ON pt.tag_id=t.id WHERE pt.pdf_id=?"
            " ORDER BY t.name COLLATE NOCASE", (pdf_id,))]

    def add_tag(self, pdf_id, name):
        name = name.strip()
        if not name:
            return
        self.con.execute("INSERT OR IGNORE INTO tags(name) VALUES (?)", (name,))
        tag_id = self.con.execute("SELECT id FROM tags WHERE name=?", (name,)).fetchone()[0]
        self.con.execute("INSERT OR IGNORE INTO pdf_tags(pdf_id, tag_id) VALUES (?,?)", (pdf_id, tag_id))
        self._commit()

    def remove_tag(self, pdf_id, name):
        self.con.execute("DELETE FROM pdf_tags WHERE pdf_id=? AND tag_id=(SELECT id FROM tags WHERE name=?)",
                         (pdf_id, name))
        self._commit()

    # ---------- anotações (ficam no banco, nunca dentro do PDF) ----------
    def annotations(self, pdf_id, page=None):
        sql, args = "SELECT * FROM annotations WHERE pdf_id=?", [pdf_id]
        if page is not None:
            sql += " AND page=?"; args.append(page)
        rows = self.con.execute(sql + " ORDER BY page, id", args).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["geometry"] = json.loads(d["geometry"])
            out.append(d)
        return out

    def add_annotation(self, pdf_id, page, kind, geometry, color, category="", text="", comment=""):
        cur = self.con.execute(
            "INSERT INTO annotations(pdf_id, page, kind, category, color, geometry, text, comment, created_at)"
            " VALUES (?,?,?,?,?,?,?,?,?)",
            (pdf_id, page, kind, category, color, json.dumps(geometry), text, comment, now()))
        self._commit()
        return cur.lastrowid

    def update_annotation(self, annot_id, **fields):
        fields = {k: v for k, v in fields.items() if k in ("category", "color", "comment", "text")}
        if fields:
            cols = ", ".join(f"{k}=?" for k in fields)
            self.con.execute(f"UPDATE annotations SET {cols} WHERE id=?", (*fields.values(), annot_id))
            self._commit()

    def delete_annotation(self, annot_id):
        self.con.execute("DELETE FROM annotations WHERE id=?", (annot_id,))
        self._commit()

    # ---------- OCR ----------
    def ocr_pages(self, pdf_id):
        return {r["page"]: json.loads(r["chars"]) for r in
                self.con.execute("SELECT page, chars FROM ocr_pages WHERE pdf_id=?", (pdf_id,))}

    def save_ocr_page(self, pdf_id, page, chars):
        self.con.execute("INSERT OR REPLACE INTO ocr_pages(pdf_id, page, chars, created_at) VALUES (?,?,?,?)",
                         (pdf_id, page, json.dumps(chars, ensure_ascii=False), now()))
        self._commit()

    # ---------- busca em texto completo (FTS5) ----------
    def _create_search_tables(self):
        try:
            self.con.execute("CREATE VIRTUAL TABLE IF NOT EXISTS search_fts USING fts5("
                             "text, pdf_id UNINDEXED, page UNINDEXED, "
                             "tokenize='unicode61 remove_diacritics 2')")
        except sqlite3.OperationalError:
            return False      # SQLite sem FTS5: a busca no texto fica desativada
        self.con.execute("CREATE TABLE IF NOT EXISTS search_state ("
                         "pdf_id INTEGER PRIMARY KEY, file_hash TEXT, ocr_count INTEGER DEFAULT 0, "
                         "note_mtime REAL DEFAULT 0)")
        return True

    def search_state(self):
        if not self.has_fts:
            return {}
        return {r["pdf_id"]: r for r in self.con.execute("SELECT * FROM search_state")}

    def ocr_counts(self):
        return {r[0]: r[1] for r in self.con.execute("SELECT pdf_id, COUNT(*) FROM ocr_pages GROUP BY pdf_id")}

    def index_pdf_text(self, pdf_id, file_hash, pages, ocr_count):
        """pages: texto de cada página (índice 0 = página 1)."""
        self.con.execute("DELETE FROM search_fts WHERE pdf_id=? AND page>=0", (pdf_id,))
        self.con.executemany("INSERT INTO search_fts(text, pdf_id, page) VALUES (?,?,?)",
                             [(t, pdf_id, i) for i, t in enumerate(pages) if t and t.strip()])
        self.con.execute("INSERT INTO search_state(pdf_id, file_hash, ocr_count) VALUES (?,?,?) "
                         "ON CONFLICT(pdf_id) DO UPDATE SET file_hash=excluded.file_hash, ocr_count=excluded.ocr_count",
                         (pdf_id, file_hash, ocr_count))
        self._commit()

    def index_note_text(self, pdf_id, text, mtime):
        self.con.execute("DELETE FROM search_fts WHERE pdf_id=? AND page=-1", (pdf_id,))
        if text and text.strip():
            self.con.execute("INSERT INTO search_fts(text, pdf_id, page) VALUES (?,?,-1)", (text, pdf_id))
        self.con.execute("INSERT INTO search_state(pdf_id, note_mtime) VALUES (?,?) "
                         "ON CONFLICT(pdf_id) DO UPDATE SET note_mtime=excluded.note_mtime", (pdf_id, mtime))
        self._commit()

    def search_text(self, match, limit=400):
        """Ocorrências da busca: (pdf_id, page, trecho). page -1 = a nota do PDF."""
        return self.con.execute(
            "SELECT f.pdf_id, f.page, snippet(search_fts, 0, '\x01', '\x02', '…', 14) AS snip "
            "FROM search_fts f JOIN pdfs p ON p.id = f.pdf_id "
            "WHERE search_fts MATCH ? ORDER BY bm25(search_fts) LIMIT ?", (match, limit)).fetchall()

    def find_by_doi_or_title(self, doi="", title=""):
        if doi:
            row = self.con.execute("SELECT * FROM pdfs WHERE lower(doi)=lower(?)", (doi.strip(),)).fetchone()
            if row:
                return row
        if title:
            norm = lambda t: "".join(ch for ch in t.lower() if ch.isalnum())
            target = norm(title)
            if len(target) > 8:
                for row in self.con.execute("SELECT * FROM pdfs"):
                    if norm(row["title"] or "") == target:
                        return row
        return None

    # ---------- varredura ----------
    def scanned_dirs(self):
        return {r[0] for r in self.con.execute("SELECT path FROM scanned_dirs")}

    def mark_scanned(self, dirs):
        self.con.executemany("INSERT OR REPLACE INTO scanned_dirs(path, scanned_at) VALUES (?,?)",
                             [(d, now()) for d in dirs])
        self._commit()
