"""Painel C: nota Markdown ligada ao PDF, salva automaticamente."""
import json
import re
import unicodedata
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (QAction, QActionGroup, QColor, QFont, QPalette, QImage, QPainter, QSyntaxHighlighter,
                           QTextCharFormat, QTextCursor, QTextDocument, QTextImageFormat)
from PySide6.QtWidgets import (QFileDialog, QInputDialog, QLabel, QMessageBox, QPlainTextEdit,
                               QStackedWidget, QTextBrowser, QToolBar, QToolButton, QMenu,
                               QVBoxLayout, QWidget)

from . import cite, notes_extra, paths
from .icons import glyph_icon

FRONTMATTER_RE = re.compile(r"\A---\n.*?\n---\n?", re.S)
STAMP_RE = re.compile(r"^🕒 \*\*.+\*\*\s*$")
INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_name(text, limit=80):
    name = INVALID.sub("", text).strip().rstrip(".")
    name = re.sub(r"\s+", " ", name)[:limit].strip()
    return name or "nota"


def stamp():
    return f"🕒 **{datetime.now().strftime('%d/%m/%Y %H:%M')}**"


def frontmatter(meta):
    def q(v):
        return json.dumps(v or "", ensure_ascii=False)
    return ("---\n"
            f"Título: {q(meta.get('title'))}\n"
            f"Autor: {q(meta.get('authors'))}\n"
            f"Revista: {q(meta.get('journal'))}\n"
            f"Ano: {q(meta.get('year'))}\n"
            "---\n")


def paper_palette(widget):
    """A nota fica sempre como uma folha branca com texto escuro, qualquer que seja o tema."""
    pal = widget.palette()
    for group in (QPalette.Active, QPalette.Inactive, QPalette.Disabled):
        pal.setColor(group, QPalette.Base, QColor("#ffffff"))
        pal.setColor(group, QPalette.Text, QColor("#24292e" if group != QPalette.Disabled else "#8a8a8a"))
        pal.setColor(group, QPalette.PlaceholderText, QColor("#9a9a9a"))
        pal.setColor(group, QPalette.Highlight, QColor("#b3d4fc"))
        pal.setColor(group, QPalette.HighlightedText, QColor("#000000"))
        pal.setColor(group, QPalette.Link, QColor("#0b62c4"))
    widget.setPalette(pal)
    widget.viewport().setAutoFillBackground(True)
    widget.setStyleSheet("QPlainTextEdit, QTextBrowser { background: #ffffff; color: #24292e; "
                         "selection-background-color: #b3d4fc; selection-color: #000000; }")


class MarkdownHighlighter(QSyntaxHighlighter):
    def __init__(self, doc):
        super().__init__(doc)
        self.rules = []

        def fmt(color=None, bold=False, italic=False, size=None):
            f = QTextCharFormat()
            if color:
                f.setForeground(QColor(color))
            if bold:
                f.setFontWeight(QFont.Bold)
            if italic:
                f.setFontItalic(True)
            return f
        self.rules = [
            (re.compile(r"^#{1,6} .*$"), fmt("#3d7bd9", bold=True)),
            (re.compile(r"\*\*[^*]+\*\*"), fmt(bold=True)),
            (re.compile(r"(?<!\*)\*[^*\n]+\*(?!\*)"), fmt(italic=True)),
            (re.compile(r"`[^`]+`"), fmt("#c0392b")),
            (re.compile(r"!?\[[^\]]*\]\([^)]*\)"), fmt("#2e86c1")),
            (re.compile(r"^>.*$"), fmt("#7f8c8d", italic=True)),
            (re.compile(r"^> \[![\w-]+\].*$"), fmt("#2e9e5b", bold=True)),
            (re.compile(r"^🕒 .*$"), fmt("#e67e22", bold=True)),
            (re.compile(r"^(---|<break>)\s*$"), fmt("#95a5a6", bold=True)),
            (re.compile(r"^\s*([-*+]|\d+\.) "), fmt("#e67e22", bold=True)),
        ]
        self.front = fmt("#8e8e8e")

    def highlightBlock(self, text):
        # frontmatter: bloco 0 começa com --- e termina no próximo ---
        prev = self.previousBlockState()
        if (self.currentBlock().blockNumber() == 0 and text == "---") or prev == 1:
            self.setFormat(0, len(text), self.front)
            ends = prev == 1 and text == "---"
            self.setCurrentBlockState(0 if ends else 1)
            return
        self.setCurrentBlockState(0)
        for rx, f in self.rules:
            for m in rx.finditer(text):
                self.setFormat(m.start(), m.end() - m.start(), f)


class NoteEditor(QPlainTextEdit):
    imagePasted = Signal(QImage)
    filesDropped = Signal(list)
    linkActivated = Signal(str)

    LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)|(pdfexplorer://\S+|https?://\S+)")

    def link_at(self, pos):
        cur = self.cursorForPosition(pos)
        col, text = cur.positionInBlock(), cur.block().text()
        for m in self.LINK_RE.finditer(text):
            if m.start() <= col <= m.end():
                return m.group(1) or m.group(2)
        return None

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and e.modifiers() & Qt.ControlModifier:
            url = self.link_at(e.position().toPoint())
            if url:
                self.linkActivated.emit(url)
                return
        super().mouseReleaseEvent(e)

    def mouseMoveEvent(self, e):
        super().mouseMoveEvent(e)
        if e.modifiers() & Qt.ControlModifier and self.link_at(e.position().toPoint()):
            self.viewport().setCursor(Qt.PointingHandCursor)
        else:
            self.viewport().setCursor(Qt.IBeamCursor)

    def canInsertFromMimeData(self, md):
        return md.hasImage() or md.hasUrls() or super().canInsertFromMimeData(md)

    def insertFromMimeData(self, md):
        if md.hasUrls():
            imgs = [u.toLocalFile() for u in md.urls()
                    if u.toLocalFile().lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".tif", ".tiff"))]
            if imgs:
                return self.filesDropped.emit(imgs)
        if md.hasImage() and not md.hasText():
            return self.imagePasted.emit(QImage(md.imageData()))
        super().insertFromMimeData(md)


def pdf_link(loc):
    """Link que leva ao trecho do PDF (como no PDF++ do Obsidian)."""
    if not loc or not loc.get("pdf"):
        return ""
    url = f"pdfexplorer://open?pdf={loc['pdf']}&page={loc['page']}"
    if loc.get("rect"):
        url += "&rect=" + ",".join(f"{v:.1f}" for v in loc["rect"])
    return url


class NotePanel(QWidget):
    captureModeRequested = Signal(str)   # "text" | "area" | "hand"
    linkActivated = Signal(str)          # link clicado na nota (pdfexplorer:// ou web)
    saved = Signal(int, object)          # id do PDF, caminho da nota (para atualizar a busca)

    def __init__(self, db, settings, parent=None):
        super().__init__(parent)
        self.db, self.settings = db, settings
        self.pdf_id = None
        self.path = None

        tb = QToolBar(); tb.setIconSize(QSize(18, 18))
        group = QActionGroup(self)
        self.code_act = tb.addAction(glyph_icon("M↓"), "Código (editar o Markdown)")
        self.view_act = tb.addAction(glyph_icon("👁"), "Visualizar e editar (texto formatado)")
        for a in (self.code_act, self.view_act):
            a.setCheckable(True); group.addAction(a)
        self.code_act.setChecked(True)
        self.code_act.triggered.connect(lambda: self.show_mode("code"))
        self.view_act.triggered.connect(lambda: self.show_mode("view"))
        tb.addSeparator()
        self.text_act = tb.addAction(glyph_icon("Ɪ"), "Selecionar texto do PDF (vira callout na nota)")
        self.area_act = tb.addAction(glyph_icon("⬚"), "Selecionar área do PDF (vira imagem na nota)")
        for a, m in ((self.text_act, "text"), (self.area_act, "area")):
            a.setCheckable(True)
            a.triggered.connect(lambda on, m=m: self.captureModeRequested.emit(m if on else "hand"))
        tb.addSeparator()
        tb.addAction(glyph_icon("🖼"), "Inserir imagem externa", self.insert_external_image)
        tb.addAction(glyph_icon("🔗"), "Inserir link (site, vídeo, áudio)", self.insert_link)
        tb.addAction(glyph_icon("⤓"), "Inserir quebra de página (<break>)",
                     lambda: self.insert_snippet("\n<break>\n"))
        tpl_btn = QToolButton(); tpl_btn.setText("Modelo")
        tpl_btn.setToolTip("Inserir um modelo de nota (fichamento, resenha...) no fim da nota.\n"
                           "Os modelos são editados em Configurações → Modelos de nota.")
        tpl_btn.setPopupMode(QToolButton.InstantPopup)
        self.tpl_menu = QMenu(tpl_btn)
        self.tpl_menu.aboutToShow.connect(self._fill_template_menu)
        tpl_btn.setMenu(self.tpl_menu)
        tb.addWidget(tpl_btn)
        tb.addSeparator()
        exp = QToolButton(); exp.setIcon(glyph_icon("⇪")); exp.setToolTip("Exportar nota")
        exp.setPopupMode(QToolButton.InstantPopup)
        m = QMenu(exp)
        m.addAction("Exportar como .pdf...", lambda: self.export_note("pdf"))
        m.addAction("Exportar como .docx (Word)...", lambda: self.export_note("docx"))
        m.addAction("Exportar como .txt...", self.export_txt)
        exp.setMenu(m)
        tb.addWidget(exp)
        self.status = QLabel()
        self.status.setStyleSheet("color: gray; padding-left: 8px;")
        tb.addWidget(self.status)

        self.editor = NoteEditor()
        self.editor.setPlaceholderText("Abra um PDF para começar a anotar.")
        self.editor.setReadOnly(True)
        self.highlighter = MarkdownHighlighter(self.editor.document())
        self.editor.textChanged.connect(self._changed)
        self.editor.imagePasted.connect(lambda img: self._insert_image(img, None))
        self.editor.linkActivated.connect(self.linkActivated)
        self.editor.setToolTip("")
        self.editor.filesDropped.connect(lambda files: [self._insert_image(QImage(f), f) for f in files])
        self.preview = QTextBrowser()
        self.preview.setOpenExternalLinks(True)
        for w in (self.editor, self.preview):
            paper_palette(w)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.editor); self.stack.addWidget(self.preview)
        self.visual = None            # editor visual (criado na primeira vez que for usado)
        self._visual_pending = None   # Markdown vindo do editor visual, ainda não aplicado

        self.save_timer = QTimer(self, singleShot=True, interval=800, timeout=self.save)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(0)
        lay.addWidget(tb); lay.addWidget(self.stack)
        self.apply_settings()

    # ---------- configurações ----------
    def apply_settings(self):
        f = QFont(self.settings["note_font"], self.settings["note_font_size"])
        self.editor.setFont(f)
        self.preview.setFont(f)
        if self.visual is not None:
            self._flush_visual()
            self.visual.reload()
        if self.stack.currentWidget() is self.preview:
            self.render_preview()

    def set_capture_mode(self, mode):
        self.text_act.setChecked(mode == "text")
        self.area_act.setChecked(mode == "area")

    # ---------- abrir / salvar ----------
    def note_path_for(self, pdf):
        if pdf["note_file"]:
            return paths.from_store(pdf["note_file"])
        base = safe_name(pdf["title"] or Path(pdf["filename"]).stem)
        path, i = paths.NOTAS / f"{base}.md", 2
        while path.exists():
            path = paths.NOTAS / f"{base} {i}.md"
            i += 1
        self.db.update_pdf(pdf["id"], note_file=paths.to_store(path))
        return path

    def load(self, pdf_id):
        """Abre a nota do PDF, criando-a se preciso, e acrescenta o timestamp desta sessão."""
        self.save()
        pdf = self.db.pdf(pdf_id)
        self.pdf_id = pdf_id
        self.path = self.note_path_for(pdf)
        if self.path.exists():
            text = self.path.read_text(encoding="utf-8")
        else:
            text = frontmatter(dict(pdf)) + f"\n# {pdf['title'] or pdf['filename']}\n"
            # nota nova: entra o modelo escolhido nas configurações
            tpl = next((t for t in notes_extra.templates(self.settings)
                        if t["name"] == self.settings["default_template"]), None)
            body = notes_extra.render_template(tpl["body"], pdf) if tpl else ""
            if body.strip():
                text += "\n" + body.rstrip() + "\n"
        text = self._append_stamp(text)
        self.editor.blockSignals(True)
        self.editor.setPlainText(text)
        self.editor.blockSignals(False)
        self.editor.setReadOnly(False)
        self.editor.moveCursor(QTextCursor.End)
        self.editor.ensureCursorVisible()
        self.save(force=True)
        self.refresh_view(to_end=True)

    @staticmethod
    def _append_stamp(text):
        """Acrescenta o timestamp da sessão após a última anotação.

        Se a sessão anterior ficou vazia (só o timestamp), ele é substituído em vez de empilhado.
        """
        m = FRONTMATTER_RE.match(text)
        fm_lines = m.group(0).rstrip("\n").count("\n") + 1 if m else 0
        lines = text.rstrip().split("\n") if text.strip() else []

        def strip_blank():
            while len(lines) > fm_lines and not lines[-1].strip():
                lines.pop()
        strip_blank()
        if lines and STAMP_RE.match(lines[-1]):
            lines.pop(); strip_blank()
            if len(lines) > fm_lines and lines[-1].strip() == "---":
                lines.pop(); strip_blank()
        body = "\n".join(lines)
        sep = "\n\n---\n\n" if len(lines) > fm_lines else "\n"
        return f"{body}{sep}{stamp()}\n\n"

    def _changed(self):
        self.status.setText("editando...")
        self.save_timer.start()

    def save(self, force=False):
        self.save_timer.stop()
        self._flush_visual()
        if not self.path or (not force and not self.editor.document().isModified()):
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".md.tmp")
        tmp.write_text(self.editor.toPlainText(), encoding="utf-8")
        tmp.replace(self.path)
        self.editor.document().setModified(False)
        self.status.setText(f"salvo às {datetime.now().strftime('%H:%M:%S')}")
        if self.pdf_id:
            self.saved.emit(self.pdf_id, self.path)

    def find_text(self, terms):
        """Mostra na nota o trecho achado pela busca (sem diferenciar maiúsculas nem acentos)."""
        terms = [t for t in terms if t.strip()]
        if not terms:
            return
        if self.visual is not None and self.stack.currentWidget() is self.visual:
            self.visual.view.findText(max(terms, key=len))
            return
        text = self.editor.toPlainText()

        def fold(t):
            return "".join(ch for ch in unicodedata.normalize("NFD", t.lower()) if not unicodedata.combining(ch))
        folded = "".join(fold(c)[:1] or c for c in text)      # mesma quantidade de letras do original
        hits = [(folded.find(fold(t)), len(t)) for t in terms]
        hits = [h for h in hits if h[0] >= 0]
        if not hits:
            return
        i, n = min(hits)

        def utf16(k):    # o Qt conta posições em UTF-16 (emojis valem 2)
            return len(text[:k].encode("utf-16-le")) // 2
        cur = self.editor.textCursor()
        cur.setPosition(utf16(i))
        cur.setPosition(utf16(i + n), QTextCursor.KeepAnchor)
        self.editor.setTextCursor(cur)
        self.editor.centerCursor()

    def clear(self):
        self.save()
        self.pdf_id = self.path = None
        self.editor.blockSignals(True)
        self.editor.clear()
        self.editor.blockSignals(False)
        self.editor.setReadOnly(True)
        self.preview.clear()
        if self.visual is not None:
            self.visual.set_markdown("")
        self.status.setText("")

    def update_frontmatter(self, pdf_id):
        if pdf_id != self.pdf_id:
            return
        text = self.editor.toPlainText()
        new = frontmatter(dict(self.db.pdf(pdf_id)))
        text = FRONTMATTER_RE.sub(lambda _: new, text, count=1) if FRONTMATTER_RE.match(text) else new + text
        cur = self.editor.textCursor(); pos = cur.position()
        self.editor.setPlainText(text)
        cur = self.editor.textCursor(); cur.setPosition(min(pos, len(text))); self.editor.setTextCursor(cur)
        self.save(force=True)

    # ---------- inserções ----------
    def _insert_at_end(self, block):
        if not self.path:
            return
        self._flush_visual()
        cur = self.editor.textCursor()
        cur.movePosition(QTextCursor.End)
        doc_text = self.editor.toPlainText()
        prefix = "" if doc_text.endswith("\n\n") else ("\n" if doc_text.endswith("\n") else "\n\n")
        cur.insertText(prefix + block.rstrip() + "\n\n")
        self.editor.setTextCursor(cur)
        self.editor.ensureCursorVisible()
        self.refresh_view(to_end=True)

    def insert_snippet(self, text):
        """Insere no cursor (modo código) ou no fim da nota (modo visual)."""
        if not self.path:
            return
        if self.in_visual():
            self._insert_at_end(text.strip("\n"))
        else:
            self.editor.insertPlainText(text)

    def _callout(self, kind, page, lines, loc=None):
        ctype = self.settings[f"callout_{kind}_type"] or "quote"
        template = self.settings[f"callout_{kind}_title"] or ""
        style = self.settings["callout_citation"]
        row = self.db.pdf(self.pdf_id) if self.pdf_id else None
        if style and style != "none" and row is not None and cite.split_authors(row["authors"]):
            c = cite.in_text(row, style, page)        # ex.: Silva, 2020, p. 6
            if "{cite}" in template:
                template = template.replace("{cite}", c)
            elif "(p. {page})" in template:
                template = template.replace("(p. {page})", f"({c})")
            else:
                template = f"{template} ({c})".strip()
        else:
            template = template.replace("{cite}", f"p. {page}")
        title = template.replace("{page}", str(page))
        url = pdf_link(loc)
        if url:
            title = f"[{title or f'p. {page}'}]({url})"
        return "\n".join([f"> [!{ctype}] {title}".rstrip()] + [f"> {l}" if l else ">" for l in lines])

    def append_markdown(self, block):
        """Acrescenta um bloco de Markdown no fim da nota (usado pelo assistente de IA)."""
        self._insert_at_end(block)

    def insert_reference(self, style):
        """Acrescenta a referência completa do PDF (ABNT ou APA) no fim da nota."""
        if not self.pdf_id:
            return
        md, _h = cite.reference(self.db.pdf(self.pdf_id), style)
        self._insert_at_end(md)

    def _fill_template_menu(self):
        self.tpl_menu.clear()
        for t in notes_extra.templates(self.settings):
            if t["body"].strip():
                self.tpl_menu.addAction(t["name"], lambda t=t: self.insert_template(t))
        if self.tpl_menu.isEmpty():
            self.tpl_menu.addAction("(nenhum modelo com conteúdo)").setEnabled(False)

    def insert_template(self, t):
        if not self.pdf_id:
            return
        body = notes_extra.render_template(t["body"], self.db.pdf(self.pdf_id))
        if body.strip():
            self._insert_at_end(body)

    def insert_citation(self, style):
        """Insere a citação curta, ex.: (Silva, 2020), onde está o cursor da nota."""
        if not self.pdf_id:
            return ""
        text = f"({cite.in_text(self.db.pdf(self.pdf_id), style)})"
        if self.visual is not None and self.stack.currentWidget() is self.visual:
            self.visual.insert_text(text)
        else:
            self.editor.insertPlainText(text)
            self.editor.setFocus()
        return text

    def insert_pdf_text(self, text, page, loc=None):
        self._insert_at_end(self._callout("text", page, text.split("\n"), loc))

    def insert_pdf_area(self, pix, page, loc=None):
        if not self.path:
            return
        target = self._next_attachment_name(".jpg")
        pix.save(str(target), output="jpg", jpg_quality=90)
        rel = f"Anexos/{target.name}"
        self._insert_at_end(self._callout("area", page, [f"![{target.stem}]({rel.replace(' ', '%20')})"], loc))

    def _next_attachment_name(self, ext):
        stem = self.path.stem
        paths.ANEXOS.mkdir(parents=True, exist_ok=True)
        n = 1
        for f in paths.ANEXOS.glob(f"{stem}_*"):
            m = re.fullmatch(re.escape(stem) + r"_(\d{3,})", f.stem)
            if m:
                n = max(n, int(m.group(1)) + 1)
        return paths.ANEXOS / f"{stem}_{n:03d}{ext}"

    def insert_external_image(self):
        if not self.path:
            return
        files, _ = QFileDialog.getOpenFileNames(self, "Inserir imagem", "",
                                                "Imagens (*.png *.jpg *.jpeg *.gif *.bmp *.webp *.tif *.tiff)")
        for f in files:
            self._insert_image(QImage(f), f)

    def _store_image(self, img, source=None):
        """Salva a imagem em Notas/Anexos (nome da nota + _001...) e devolve o Markdown dela."""
        if not self.path or img.isNull():
            return None
        if self.settings["convert_images_jpg"] or source is None:
            target = self._next_attachment_name(".jpg")
            if img.hasAlphaChannel():
                bg = QImage(img.size(), QImage.Format_RGB32); bg.fill(Qt.white)
                p = QPainter(bg); p.drawImage(0, 0, img); p.end(); img = bg
            img.save(str(target), "JPG", 90)
        else:
            target = self._next_attachment_name(Path(source).suffix.lower())
            target.write_bytes(Path(source).read_bytes())
        rel = f"Anexos/{target.name}".replace(" ", "%20")
        return f"![{target.stem}]({rel})"

    def _insert_image(self, img, source):
        md = self._store_image(img, source)
        if md:
            self.insert_snippet(f"\n{md}\n")

    def insert_link(self):
        if not self.path:
            return
        url, ok = QInputDialog.getText(self, "Inserir link", "Endereço (site, vídeo, áudio):")
        if not ok or not url.strip():
            return
        label, ok = QInputDialog.getText(self, "Inserir link", "Texto do link:", text=url.strip())
        self.insert_snippet(f"[{label or url}]({url.strip()})")

    # ---------- visualização ----------
    def _ensure_visual(self):
        if self.visual is None:
            try:
                from .visual_editor import VisualEditor
                self.visual = VisualEditor(self.settings, self._store_image)
                self.visual.changed.connect(self._visual_changed)
                self.visual.linkActivated.connect(self.linkActivated)
                self.stack.addWidget(self.visual)
            except Exception as e:  # noqa: BLE001 - sem motor web: usa a visualização simples
                self.visual = False
                self.status.setText(f"editor visual indisponível: {e}")
        return self.visual or None

    def in_visual(self):
        return bool(self.visual) and self.stack.currentWidget() is self.visual

    def _split(self):
        text = self.editor.toPlainText()
        m = FRONTMATTER_RE.match(text)
        return (m.group(0), text[m.end():]) if m else ("", text)

    def _visual_changed(self, md):
        if not self.path:
            return
        self._visual_pending = md
        self.status.setText("editando...")
        self.save_timer.start()

    def _flush_visual(self):
        """Aplica no texto da nota o que foi editado no modo visual."""
        md, self._visual_pending = self._visual_pending, None
        if md is None or not self.path:
            return
        fm, body = self._split()
        if md.strip() == body.strip():
            return
        new = (fm + "\n" + md.lstrip("\n")) if fm else md
        self.editor.blockSignals(True)
        self.editor.setPlainText(new)
        self.editor.blockSignals(False)
        self.editor.document().setModified(True)

    def refresh_view(self, to_end=False):
        if self.in_visual():
            self.visual.set_markdown(self._split()[1], to_end)
        elif self.stack.currentWidget() is self.preview:
            self.render_preview()

    def show_mode(self, mode):
        self._flush_visual()
        if mode == "view":
            visual = self._ensure_visual()
            if visual:
                visual.set_markdown(self._split()[1], to_end=True)
                self.stack.setCurrentWidget(visual)
            else:
                self.render_preview()
                self.stack.setCurrentWidget(self.preview)
            self.view_act.setChecked(True)
        else:
            self.stack.setCurrentWidget(self.editor)
            self.code_act.setChecked(True)

    def render_preview(self):
        text = FRONTMATTER_RE.sub("", self.editor.toPlainText(), count=1)
        text = re.sub(r"^> \[!([\w-]+)\][ ]?(.*)$", lambda m: f"> **{m.group(2) or m.group(1).title()}**  ",
                      text, flags=re.M)
        text = re.sub(r"^<break>\s*$", "---", text, flags=re.M)
        doc = self.preview.document()
        doc.setBaseUrl(QUrl.fromLocalFile(str(paths.NOTAS) + "/"))
        doc.setDefaultFont(QFont(self.settings["note_font"], self.settings["note_font_size"]))
        self.preview.setMarkdown(text)
        # Tamanhos dos cabeçalhos e largura máxima das imagens
        sizes = {1: self.settings["h1_size"], 2: self.settings["h2_size"], 3: self.settings["h3_size"]}
        maxw = max(200, self.preview.viewport().width() - 40)
        block = doc.begin()
        while block.isValid():
            lvl = block.blockFormat().headingLevel()
            if lvl in sizes:
                cur = QTextCursor(block)
                cur.movePosition(QTextCursor.EndOfBlock, QTextCursor.KeepAnchor)
                f = QTextCharFormat(); f.setFontPointSize(sizes[lvl])
                cur.mergeCharFormat(f)
            it = block.begin()
            while not it.atEnd():
                frag = it.fragment()
                if frag.isValid() and frag.charFormat().isImageFormat():
                    imgf = frag.charFormat().toImageFormat()
                    img = QImage(str(paths.NOTAS / QUrl.fromPercentEncoding(imgf.name().encode())))
                    if not img.isNull() and img.width() > maxw:
                        imgf.setWidth(maxw); imgf.setHeight(img.height() * maxw / img.width())
                        cur = QTextCursor(doc)
                        cur.setPosition(frag.position())
                        cur.setPosition(frag.position() + frag.length(), QTextCursor.KeepAnchor)
                        cur.setCharFormat(imgf)
                it += 1
            block = block.next()

    # ---------- exportação ----------
    def export_txt(self):
        if not self.path:
            return
        out, _ = QFileDialog.getSaveFileName(self, "Exportar nota", str(Path.home() / f"{self.path.stem}.txt"),
                                             "Texto (*.txt)")
        if out:
            Path(out).write_text(self.editor.toPlainText(), encoding="utf-8")
            QMessageBox.information(self, "Exportar", f"Nota exportada para:\n{out}")

    def export_note(self, fmt):
        """Exporta a nota para .pdf ou .docx com papel e margens das configurações."""
        if not self.path:
            return
        self.save(force=True)
        labels = {"pdf": "PDF (*.pdf)", "docx": "Word (*.docx)"}
        out, _ = QFileDialog.getSaveFileName(self, "Exportar nota",
                                             str(Path.home() / f"{self.path.stem}.{fmt}"), labels[fmt])
        if not out:
            return
        if not out.lower().endswith("." + fmt):
            out += "." + fmt
        from .exporter import NoteExporter
        meta = dict(self.db.pdf(self.pdf_id)) if self.pdf_id else {}
        self.status.setText(f"exportando .{fmt}...")
        self._exporter = NoteExporter(self.settings, self)

        def done(ok, msg):
            self.status.setText("")
            self._exporter = None
            if ok:
                QMessageBox.information(self, "Exportar", f"Nota exportada para:\n{out}")
            else:
                QMessageBox.warning(self, "Exportar", f"Não foi possível exportar: {msg}")
        self._exporter.finished.connect(done)
        self._exporter.export(self.editor.toPlainText(), meta, fmt, out)
