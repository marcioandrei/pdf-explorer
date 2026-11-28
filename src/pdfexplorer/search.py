"""Busca em texto completo: todos os PDFs (inclusive o texto do OCR) e todas as notas.

O texto dos PDFs é extraído num processo separado e guardado num índice FTS5 do SQLite,
então a busca em si é instantânea mesmo com centenas de PDFs.
"""
import html
import multiprocessing as mp
import queue
import re

from PySide6.QtCore import QObject, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAbstractTextDocumentLayout, QPalette, QTextDocument
from PySide6.QtWidgets import QStyle, QStyledItemDelegate, QStyleOptionViewItem, QTreeWidget, QTreeWidgetItem

from . import paths

LINK_RE = re.compile(r"\(pdfexplorer://[^)]*\)")


# ---------------------------------------------------------------------------
# Consulta
# ---------------------------------------------------------------------------
def build_query(text):
    """Transforma o que a pessoa digitou numa consulta FTS5.

    Palavras soltas buscam também o começo da palavra (cogni → cognitivo, cognição);
    "entre aspas" busca a frase exata. Devolve (consulta, termos para destacar)."""
    out, terms = [], []
    for phrase, word in re.findall(r'"([^"]+)"|(\S+)', text):
        if phrase:
            toks = re.findall(r"\w+", phrase)
            if toks:
                out.append('"' + " ".join(toks) + '"')
                terms.append(" ".join(toks))
        else:
            for t in re.findall(r"\w+", word):
                out.append(f'"{t}"*' if len(t) > 1 else f'"{t}"')
                terms.append(t)
    return " ".join(out), terms


def ocr_text(chars):
    lines, last = [], None
    for ch in chars:
        if ch[5] != last:
            lines.append("")
            last = ch[5]
        lines[-1] += ch[4]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Indexação em segundo plano
# ---------------------------------------------------------------------------
def _worker(items, out_q, stop):
    """Roda em outro processo: extrai o texto de cada página."""
    import pymupdf
    for pdf_id, path, fh in items:
        if stop.is_set():
            break
        try:
            with pymupdf.open(path) as doc:
                pages = [p.get_text("text") for p in doc]
        except Exception:  # noqa: BLE001
            pages = []
        out_q.put(("pdf", pdf_id, fh, pages))
    out_q.put(("done",))


class Indexer(QObject):
    progress = Signal(int, int)    # feitos, total
    finished = Signal()

    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.proc = None
        self._again = False
        self.total = self.done = 0
        self.timer = QTimer(self, interval=250, timeout=self._poll)

    @property
    def running(self):
        return self.proc is not None

    def start(self):
        """Indexa o que ainda não está no índice (ou mudou). Pode ser chamado à vontade."""
        if not self.db.has_fts:
            return
        if self.proc is not None:
            self._again = True
            return
        state = self.db.search_state()
        ocr = self.db.ocr_counts()
        items = []
        with self.db.transaction():
            for p in self.db.pdfs():
                st = state.get(p["id"])
                if p["note_file"]:
                    self._index_note_if_changed(p["id"], paths.from_store(p["note_file"]), st)
                if st is not None and st["file_hash"] == p["file_hash"] and (st["ocr_count"] or 0) == ocr.get(p["id"], 0):
                    continue
                path = paths.from_store(p["path"])
                if path.exists():
                    items.append((p["id"], str(path), p["file_hash"]))
        if not items:
            self.finished.emit()
            return
        self.total, self.done = len(items), 0
        ctx = mp.get_context("spawn")
        self.q = ctx.Queue()
        self.stop_event = ctx.Event()
        self.proc = ctx.Process(target=_worker, daemon=True, args=(items, self.q, self.stop_event))
        self.proc.start()
        self.timer.start()
        self.progress.emit(0, self.total)

    def stop(self):
        if self.proc is not None:
            self.stop_event.set()
            self.proc.join(timeout=2)
            if self.proc.is_alive():
                self.proc.terminate()
            self.proc = None
            self.timer.stop()

    def _index_note_if_changed(self, pdf_id, path, st):
        try:
            mtime = path.stat().st_mtime
        except OSError:
            return
        if st is not None and abs((st["note_mtime"] or 0) - mtime) < 0.001:
            return
        self.index_note(pdf_id, path, mtime)

    def index_note(self, pdf_id, path, mtime=None):
        """Atualiza a nota no índice (chamado a cada salvamento da nota)."""
        if not self.db.has_fts or not pdf_id or not path:
            return
        try:
            text = path.read_text(encoding="utf-8")
            mtime = mtime if mtime is not None else path.stat().st_mtime
        except OSError:
            return
        self.db.index_note_text(pdf_id, LINK_RE.sub("", text), mtime)

    def _poll(self):
        got = []
        while True:
            try:
                got.append(self.q.get_nowait())
            except queue.Empty:
                break
        finished = False
        if got:
            with self.db.transaction():
                for msg in got:
                    if msg[0] == "pdf":
                        _, pdf_id, fh, pages = msg
                        if not self.db.pdf(pdf_id):
                            continue
                        ocr = self.db.ocr_pages(pdf_id)
                        for i, chars in ocr.items():
                            if i < len(pages) and not pages[i].strip():
                                pages[i] = ocr_text(chars)
                        self.db.index_pdf_text(pdf_id, fh, pages, len(ocr))
                        self.done += 1
                    elif msg[0] == "done":
                        finished = True
            self.progress.emit(self.done, self.total)
        if finished or (self.proc is not None and not self.proc.is_alive() and self.q.empty()):
            self.timer.stop()
            self.proc.join(timeout=2)
            self.proc = None
            if self._again:
                self._again = False
                self.start()
            else:
                self.finished.emit()


# ---------------------------------------------------------------------------
# Lista de resultados
# ---------------------------------------------------------------------------
class _HtmlDelegate(QStyledItemDelegate):
    """Desenha o trecho encontrado com as palavras buscadas em negrito."""

    def _doc(self, option, index):
        doc = QTextDocument()
        doc.setDefaultFont(option.font)
        doc.setHtml(index.data(Qt.UserRole + 1) or html.escape(index.data(Qt.DisplayRole) or ""))
        doc.setTextWidth(max(80, option.rect.width() - 4))
        return doc

    def paint(self, painter, option, index):
        if not index.data(Qt.UserRole + 1):
            return super().paint(painter, option, index)
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        doc = self._doc(opt, index)
        opt.text = ""
        style = opt.widget.style() if opt.widget else None
        if style:
            style.drawControl(QStyle.CE_ItemViewItem, opt, painter, opt.widget)
        ctx = QAbstractTextDocumentLayout.PaintContext()
        if opt.state & QStyle.State_Selected:
            ctx.palette.setColor(QPalette.Text, opt.palette.color(QPalette.HighlightedText))
        else:
            ctx.palette.setColor(QPalette.Text, opt.palette.color(QPalette.Text))
        text_rect = style.subElementRect(QStyle.SE_ItemViewItemText, opt, opt.widget) if style else opt.rect
        painter.save()
        painter.translate(text_rect.topLeft())
        painter.setClipRect(QRectF(0, 0, text_rect.width(), text_rect.height()))
        doc.setTextWidth(text_rect.width())
        doc.documentLayout().draw(painter, ctx)
        painter.restore()

    def sizeHint(self, option, index):
        if not index.data(Qt.UserRole + 1):
            return super().sizeHint(option, index)
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        view = self.parent()
        depth = 1 if index.parent().isValid() else 0
        width = max(80, view.viewport().width() - view.indentation() * (depth + 1) - 8)
        doc = self._doc(opt, index)
        doc.setTextWidth(width)
        return QSize(width, int(doc.size().height()) + 2)


class SearchResults(QTreeWidget):
    """Resultados agrupados por PDF; cada linha é uma página (ou a nota) com o trecho encontrado."""
    hitActivated = Signal(int, int, list)    # id do PDF, página (0..n-1; -1 = nota), termos

    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.terms = []
        self.setHeaderHidden(True)
        self.setWordWrap(True)
        self.setUniformRowHeights(False)
        self.setItemDelegate(_HtmlDelegate(self))
        self.itemClicked.connect(self._clicked)
        self.setVerticalScrollMode(QTreeWidget.ScrollPerPixel)
        self.itemActivated.connect(self._clicked)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.scheduleDelayedItemsLayout()     # recalcula a altura das linhas com a nova largura

    def run(self, text):
        """Faz a busca. Devolve (ocorrências, PDFs) ou None se não havia o que buscar."""
        self.clear()
        match, self.terms = build_query(text)
        if not match:
            return None
        try:
            rows = self.db.search_text(match)
        except Exception:  # noqa: BLE001  (consulta inválida)
            rows = []
        groups = {}
        for r in rows:
            groups.setdefault(r["pdf_id"], []).append(r)
        for pdf_id, hits in groups.items():
            pdf = self.db.pdf(pdf_id)
            if not pdf:
                continue
            top = QTreeWidgetItem([f"{pdf['title'] or pdf['filename']}  ({len(hits)})"])
            top.setData(0, Qt.UserRole, (pdf_id, None))
            f = top.font(0); f.setBold(True); top.setFont(0, f)
            top.setToolTip(0, pdf["filename"])
            self.addTopLevelItem(top)
            hits.sort(key=lambda r: (r["page"] >= 0, r["page"]))   # a nota primeiro, depois as páginas
            for r in hits:
                where = "Nota" if r["page"] < 0 else f"p. {r['page'] + 1}"
                snip = html.escape(" ".join((r["snip"] or "").split()))
                snip = snip.replace("\x01", "<b style='background:#fff3a3;color:#000'>").replace("\x02", "</b>")
                it = QTreeWidgetItem([f"{where}: {r['snip']}"])
                it.setData(0, Qt.UserRole, (pdf_id, r["page"]))
                it.setData(0, Qt.UserRole + 1, f"<span style='color:#888'>{where}</span>&nbsp; {snip}")
                top.addChild(it)
            top.setExpanded(len(groups) <= 8)
        return len(rows), len(groups)

    def _clicked(self, item):
        pdf_id, page = item.data(0, Qt.UserRole)
        if page is None:
            item.setExpanded(True)
            first = item.child(0)
            page = first.data(0, Qt.UserRole)[1] if first else 0
        self.hitActivated.emit(pdf_id, page, self.terms)
