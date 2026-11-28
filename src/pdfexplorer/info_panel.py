"""Painel D: propriedades, metadados e tags do PDF."""
from html import escape
from urllib.parse import quote, unquote

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (QComboBox, QCompleter, QMenu, QFormLayout, QFrame, QGroupBox, QHBoxLayout, QLabel,
                               QLayout, QLineEdit, QPlainTextEdit, QPushButton, QScrollArea,
                               QSizePolicy, QToolBar, QToolButton, QVBoxLayout, QWidget)
from PySide6.QtCore import QPoint, QRect

from .bibio import TYPE_LABELS
from .icons import glyph_icon
from .refs_ui import add_cite_actions

FIELDS = (("title", "Título"), ("authors", "Autor(es)"), ("journal", "Revista / livro"),
          ("year", "Ano"), ("volume", "Volume"), ("issue", "Número"), ("page_range", "Páginas"),
          ("publisher", "Editora"), ("doi", "DOI"), ("url", "URL"))


class FlowLayout(QLayout):
    """Layout que quebra linha, usado para as tags."""

    def __init__(self, parent=None, spacing=4):
        super().__init__(parent)
        self.items = []
        self.setSpacing(spacing)
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self.items.append(item)

    def count(self):
        return len(self.items)

    def itemAt(self, i):
        return self.items[i] if 0 <= i < len(self.items) else None

    def takeAt(self, i):
        return self.items.pop(i) if 0 <= i < len(self.items) else None

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return self._do(QRect(0, 0, w, 0), True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._do(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        s = QSize()
        for it in self.items:
            s = s.expandedTo(it.minimumSize())
        return s

    def _do(self, rect, test):
        x, y, line_h = rect.x(), rect.y(), 0
        for it in self.items:
            hint = it.sizeHint()
            if x + hint.width() > rect.right() and line_h > 0:
                x, y, line_h = rect.x(), y + line_h + self.spacing(), 0
            if not test:
                it.setGeometry(QRect(QPoint(x, y), hint))
            x += hint.width() + self.spacing()
            line_h = max(line_h, hint.height())
        return y + line_h - rect.y()


class InfoPanel(QWidget):
    metadataChanged = Signal(int)
    tagClicked = Signal(str)
    tagsChanged = Signal()
    exportRequested = Signal()
    importRequested = Signal(str)
    doiRequested = Signal()
    insertReference = Signal(str)          # estilo: referência inserida na nota
    insertCitation = Signal(str)           # estilo: citação curta inserida onde está o cursor da nota
    status = Signal(str)

    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.pdf_id = None

        tb = QToolBar(); tb.setIconSize(QSize(18, 18))
        tb.addAction(glyph_icon("⇪"), "Exportar dados (CSV, RIS ou BibTeX)", self.exportRequested.emit)
        tb.addAction(glyph_icon("CSV"), "Importar dados de um arquivo CSV", lambda: self.importRequested.emit("csv"))
        tb.addAction(glyph_icon("RIS"), "Importar arquivo .ris (Zotero, Mendeley, EndNote...), com os PDFs anexos",
                     lambda: self.importRequested.emit("ris"))
        tb.addSeparator()
        self.doi_act = tb.addAction(glyph_icon("DOI"), "Buscar os dados deste PDF na internet pelo DOI (Crossref)",
                                    self.doiRequested.emit)
        cite_btn = QToolButton()
        cite_btn.setText("Citar")
        cite_btn.setToolTip("Copiar a referência ou a citação (ABNT ou APA), ou inserir a referência na nota")
        cite_btn.setPopupMode(QToolButton.InstantPopup)
        cite_menu = QMenu(cite_btn)
        add_cite_actions(cite_menu, lambda: [self.db.pdf(self.pdf_id)] if self.pdf_id else [],
                         on_insert=self.insertReference.emit, status=self.status.emit,
                         on_insert_cite=self.insertCitation.emit)
        cite_btn.setMenu(cite_menu)
        self.cite_btn = cite_btn
        tb.addWidget(cite_btn)

        body = QWidget()
        v = QVBoxLayout(body)
        self.header = QLabel("Nenhum PDF selecionado.")
        self.header.setWordWrap(True)
        self.header.setStyleSheet("font-weight: bold; font-size: 13px;")
        v.addWidget(self.header)

        info = QGroupBox("Informações")
        form = QFormLayout(info)
        form.setLabelAlignment(Qt.AlignRight)
        self.edits = {}
        for key, label in FIELDS:
            le = QLineEdit(); le.setProperty("flat", True)
            le.setPlaceholderText("clique para editar")
            le.editingFinished.connect(lambda k=key: self._save_field(k))
            self.edits[key] = le
            form.addRow(label + ":", le)
            if key == "year":
                self.type_combo = QComboBox()
                self.type_combo.addItem("", "")
                for k, name in TYPE_LABELS:
                    self.type_combo.addItem(name, k)
                self.type_combo.activated.connect(self._save_type)
                form.addRow("Tipo:", self.type_combo)
        self.abstract = QPlainTextEdit(); self.abstract.setPlaceholderText("Resumo (clique para editar)")
        self.abstract.setMaximumHeight(120)
        self.abstract.focusOutEvent = self._abstract_focus_out
        form.addRow("Resumo:", self.abstract)
        v.addWidget(info)

        tags = QGroupBox("Tags")
        tv = QVBoxLayout(tags)
        self.tag_box = QWidget()
        self.tag_flow = FlowLayout(self.tag_box)
        tv.addWidget(self.tag_box)
        self.tag_input = QLineEdit(); self.tag_input.setPlaceholderText("Nova tag + Enter")
        self.tag_input.returnPressed.connect(self._add_tag)
        tv.addWidget(self.tag_input)
        self.all_tags_label = QLabel()
        self.all_tags_label.setWordWrap(True)
        self.all_tags_label.linkActivated.connect(lambda href: self.tagClicked.emit(unquote(href)))
        tv.addWidget(QLabel("<small>Todas as tags (clique para filtrar):</small>"))
        tv.addWidget(self.all_tags_label)
        v.addWidget(tags)

        props = QGroupBox("Arquivo")
        pf = QFormLayout(props)
        self.props = {}
        for key, label in (("filename", "Nome"), ("path", "Local"), ("pages", "Páginas"),
                           ("size", "Tamanho"), ("added_at", "Adicionado em"), ("last_opened", "Último acesso"),
                           ("folders", "Pastas"), ("note", "Nota")):
            l = QLabel(); l.setWordWrap(True); l.setTextInteractionFlags(Qt.TextSelectableByMouse)
            self.props[key] = l
            pf.addRow(label + ":", l)
        v.addWidget(props)
        v.addStretch(1)

        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(body)
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(0)
        lay.addWidget(tb); lay.addWidget(scroll)
        self.set_enabled(False)
        self.refresh_all_tags()

    def set_enabled(self, on):
        for le in self.edits.values():
            le.setEnabled(on)
        self.abstract.setEnabled(on)
        self.tag_input.setEnabled(on)
        self.type_combo.setEnabled(on)
        self.doi_act.setEnabled(on)
        self.cite_btn.setEnabled(on)

    def load(self, pdf_id):
        self.pdf_id = pdf_id
        p = self.db.pdf(pdf_id) if pdf_id else None
        if not p:
            self.pdf_id = None
            self.header.setText("Nenhum PDF selecionado.")
            for le in self.edits.values():
                le.clear()
            self.abstract.clear()
            self.type_combo.setCurrentIndex(0)
            for l in self.props.values():
                l.clear()
            self._render_tags([])
            self.set_enabled(False)
            return
        self.set_enabled(True)
        self.header.setText(p["title"] or p["filename"])
        for key, le in self.edits.items():
            le.setText(p[key] or "")
            le.setCursorPosition(0)
        self.abstract.setPlainText(p["abstract"] or "")
        self.type_combo.setCurrentIndex(max(0, self.type_combo.findData(p["item_type"] or "")))
        path = self.db.pdf_path(pdf_id)
        size = path.stat().st_size if path.exists() else 0
        self.props["filename"].setText(p["filename"])
        self.props["path"].setText(str(path) + ("" if path.exists() else "  (arquivo não encontrado)"))
        self.props["pages"].setText(str(p["pages"] or ""))
        self.props["size"].setText(f"{size / 1024 / 1024:.1f} MB" if size else "")
        self.props["added_at"].setText(p["added_at"] or "")
        self.props["last_opened"].setText(p["last_opened"] or "")
        self.props["folders"].setText(", ".join(f["name"] for f in self.db.folders_of(pdf_id)) or "—")
        self.props["note"].setText(p["note_file"] or "")
        self._render_tags(self.db.tags_of(pdf_id))

    def _save_field(self, key):
        if not self.pdf_id:
            return
        value = self.edits[key].text().strip()
        if value != (self.db.pdf(self.pdf_id)[key] or ""):
            self.db.update_pdf(self.pdf_id, **{key: value})
            if key == "title":
                self.header.setText(value)
            self.metadataChanged.emit(self.pdf_id)

    def _save_type(self, _i):
        if self.pdf_id:
            self.db.update_pdf(self.pdf_id, item_type=self.type_combo.currentData() or "")
            self.metadataChanged.emit(self.pdf_id)

    def _abstract_focus_out(self, e):
        QPlainTextEdit.focusOutEvent(self.abstract, e)
        if self.pdf_id:
            self.db.update_pdf(self.pdf_id, abstract=self.abstract.toPlainText())

    # ---------- tags ----------
    def _render_tags(self, tags):
        while self.tag_flow.count():
            it = self.tag_flow.takeAt(0)
            it.widget().deleteLater()
        for t in tags:
            b = QPushButton(f"{t}  ✕")
            b.setToolTip("Clique para remover a tag deste PDF")
            b.setStyleSheet("QPushButton{border-radius:9px; padding:2px 8px; background:#3d7bd9; color:white;}")
            b.clicked.connect(lambda _=False, t=t: self._remove_tag(t))
            self.tag_flow.addWidget(b)
        self.tag_box.updateGeometry()

    def _add_tag(self):
        if self.pdf_id and self.tag_input.text().strip():
            for t in self.tag_input.text().split(","):
                self.db.add_tag(self.pdf_id, t)
            self.tag_input.clear()
            self._render_tags(self.db.tags_of(self.pdf_id))
            self.refresh_all_tags()
            self.tagsChanged.emit()

    def _remove_tag(self, t):
        self.db.remove_tag(self.pdf_id, t)
        self._render_tags(self.db.tags_of(self.pdf_id))
        self.refresh_all_tags()
        self.tagsChanged.emit()

    def refresh_all_tags(self):
        tags = self.db.tags()
        self.all_tags_label.setText(" · ".join(f"<a href='{quote(t)}'>{escape(t)}</a>" for t in tags) or "<i>nenhuma</i>")
        self.tag_input.setCompleter(QCompleter(tags, self))
