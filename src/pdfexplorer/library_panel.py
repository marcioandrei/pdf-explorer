"""Painel A: explorador virtual de PDFs com pastas virtuais."""
import os
import subprocess
from pathlib import Path

from PySide6.QtCore import QMimeData, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import (QAbstractItemView, QColorDialog, QFileDialog, QHBoxLayout,
                               QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMenu, QMessageBox, QSplitter, QStackedWidget, QToolBar, QToolButton,
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from . import importer
from .icons import color_dot, glyph_icon
from .refs_ui import add_cite_actions
from .search import SearchResults

MIME_IDS = "application/x-pdfexplorer-ids"
ALL, UNFILED = "all", "unfiled"


class PdfList(QListWidget):
    def __init__(self):
        super().__init__()
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setDragEnabled(True)
        self.setDragDropMode(QAbstractItemView.DragOnly)
        self.setAlternatingRowColors(True)
        self.setUniformItemSizes(True)

    def mimeData(self, items):
        md = QMimeData()
        md.setData(MIME_IDS, ",".join(str(i.data(Qt.UserRole)) for i in items).encode())
        return md

    def mimeTypes(self):
        return [MIME_IDS]


class FolderTree(QTreeWidget):
    dropped = Signal(object, list)        # pasta (id|ALL|UNFILED), ids dos PDFs
    filesDropped = Signal(object, list)   # pasta, arquivos do Windows Explorer

    def __init__(self):
        super().__init__()
        self.setHeaderHidden(True)
        self.setRootIsDecorated(False)
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DropOnly)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setIconSize(QSize(14, 14))

    def _accepts(self, md):
        return md.hasFormat(MIME_IDS) or md.hasUrls()

    def dragEnterEvent(self, e):
        e.acceptProposedAction() if self._accepts(e.mimeData()) else e.ignore()

    def dragMoveEvent(self, e):
        item = self.itemAt(e.position().toPoint())
        if item and self._accepts(e.mimeData()):
            self.setCurrentItem(item) if e.mimeData().hasUrls() else None
            e.acceptProposedAction()
        else:
            e.ignore()

    def dropEvent(self, e):
        item = self.itemAt(e.position().toPoint())
        if not item:
            return e.ignore()
        target = item.data(0, Qt.UserRole)
        md = e.mimeData()
        if md.hasFormat(MIME_IDS):
            ids = [int(x) for x in bytes(md.data(MIME_IDS)).decode().split(",") if x]
            self.dropped.emit(target, ids)
        elif md.hasUrls():
            files = []
            for u in md.urls():
                p = u.toLocalFile()
                if os.path.isdir(p):
                    for root, _, names in os.walk(p):
                        files += [os.path.join(root, n) for n in names if n.lower().endswith(".pdf")]
                elif p.lower().endswith(".pdf"):
                    files.append(p)
            self.filesDropped.emit(target, files)
        e.acceptProposedAction()


class LibraryPanel(QWidget):
    pdfActivated = Signal(int)
    pdfsRemoved = Signal(list)
    libraryChanged = Signal()
    searchHit = Signal(int, int, list)    # PDF, página (-1 = nota), termos buscados
    doiRequested = Signal(list)           # ids dos PDFs para buscar os dados no Crossref
    status = Signal(str)

    def __init__(self, db, settings, parent=None):
        super().__init__(parent)
        self.db, self.settings = db, settings
        self.tag_filter = None

        tb = QToolBar()
        tb.setIconSize(QSize(18, 18))
        self.search = QLineEdit()
        self.search.setPlaceholderText("Pesquisar PDFs catalogados...")
        self.search.setClearButtonEnabled(True)
        self._search_timer = QTimer(self, singleShot=True, interval=250, timeout=self._on_search)
        self.search.textChanged.connect(lambda: self._search_timer.start(500 if self.fulltext.isChecked() else 250))
        self.search.returnPressed.connect(self._on_search)
        self.fulltext = QToolButton()
        self.fulltext.setText("No texto")
        self.fulltext.setCheckable(True)
        self.fulltext.setToolTip("Buscar dentro do texto de todos os PDFs (inclusive o OCR) e das notas.\n"
                                 "Palavras soltas acham também o começo da palavra; use \"aspas\" para frase exata.")
        self.fulltext.toggled.connect(self._toggle_fulltext)
        self.search_info = QLabel()
        self.search_info.setStyleSheet("color: gray; padding: 1px 3px;")
        self.search_info.setWordWrap(True)
        self.search_info.setVisible(False)
        tb.addAction(glyph_icon("📁"), "Nova pasta virtual", self.new_folder)
        imp = QToolButton()
        imp.setIcon(glyph_icon("＋"))
        imp.setToolTip("Adicionar PDFs")
        imp.setPopupMode(QToolButton.InstantPopup)
        m = QMenu(imp)
        m.addAction("Adicionar PDFs avulsos...", self.add_files)
        m.addAction("Adicionar PDFs de uma pasta do PC...", self.add_folder_from_pc)
        imp.setMenu(m)
        tb.addWidget(imp)
        tb.addAction(glyph_icon("🔍"), "Procurar PDFs no PC (na primeira vez, no PC inteiro; depois, só PDFs novos)",
                     self.scan_pc)
        tb.addSeparator()
        tb.addAction(glyph_icon("✕"), "Excluir pastas selecionadas (os PDFs não são apagados)",
                     self.delete_selected_folders)
        tb.addAction(glyph_icon("🗑"), "Remover PDFs selecionados do explorador", self.remove_selected_pdfs)

        self.tree = FolderTree()
        self.tree.itemSelectionChanged.connect(self.refresh_pdfs)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._folder_menu)
        self.tree.itemDoubleClicked.connect(lambda it, _: self.rename_folder(it))
        self.tree.dropped.connect(self._on_drop)
        self.tree.filesDropped.connect(self._on_files_drop)

        self.list = PdfList()
        self.list.itemClicked.connect(lambda it: self.pdfActivated.emit(it.data(Qt.UserRole)))
        self.list.itemActivated.connect(lambda it: self.pdfActivated.emit(it.data(Qt.UserRole)))
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._pdf_menu)

        self.filter_label = QLabel()
        self.filter_label.setVisible(False)
        self.filter_label.linkActivated.connect(lambda _: self.set_tag_filter(None))

        split = QSplitter(Qt.Vertical)
        split.addWidget(self.tree)
        lw = QWidget(); ll = QVBoxLayout(lw); ll.setContentsMargins(0, 0, 0, 0); ll.setSpacing(2)
        ll.addWidget(self.filter_label); ll.addWidget(self.list)
        self.results = SearchResults(self.db)
        self.results.hitActivated.connect(self.searchHit)
        self.stack = QStackedWidget()
        self.stack.addWidget(lw); self.stack.addWidget(self.results)
        split.addWidget(self.stack)
        split.setSizes([180, 420])

        lay = QVBoxLayout(self)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(2)
        lay.addWidget(tb)
        row = QHBoxLayout(); row.setContentsMargins(0, 0, 0, 0); row.setSpacing(2)
        row.addWidget(self.search, 1); row.addWidget(self.fulltext)
        lay.addLayout(row)
        lay.addWidget(self.search_info)
        lay.addWidget(split)
        self.refresh()

    # ---------- dados ----------
    def current_folder(self):
        it = self.tree.currentItem()
        return it.data(0, Qt.UserRole) if it else ALL

    def active_folder_id(self):
        f = self.current_folder()
        return f if isinstance(f, int) else None

    def refresh(self):
        current = self.current_folder()
        self.tree.blockSignals(True)
        self.tree.clear()
        items = [QTreeWidgetItem([f"Todos os PDFs ({self.db.count_all()})"]),
                 QTreeWidgetItem([f"Sem pasta ({self.db.count_unfiled()})"])]
        items[0].setData(0, Qt.UserRole, ALL); items[0].setIcon(0, glyph_icon("📚"))
        items[1].setData(0, Qt.UserRole, UNFILED); items[1].setIcon(0, glyph_icon("📄"))
        for f in self.db.folders():
            it = QTreeWidgetItem([f"{f['name']} ({f['n']})"])
            it.setData(0, Qt.UserRole, f["id"])
            it.setIcon(0, color_dot(f["color"]))
            items.append(it)
        self.tree.addTopLevelItems(items)
        sel = next((i for i in items if i.data(0, Qt.UserRole) == current), items[0])
        self.tree.setCurrentItem(sel)
        self.tree.blockSignals(False)
        self.refresh_pdfs()

    def refresh_pdfs(self):
        selected = {i.data(Qt.UserRole) for i in self.list.selectedItems()}
        self.list.clear()
        for p in self.db.pdfs(self.current_folder(), self.search.text().strip(), self.tag_filter):
            sub = " · ".join(x for x in (p["authors"], p["year"]) if x)
            it = QListWidgetItem(glyph_icon("📕", "#c0392b"), p["title"] or p["filename"])
            it.setData(Qt.UserRole, p["id"])
            it.setToolTip(f"{p['title']}\n{sub}\n{p['filename']}".strip())
            self.list.addItem(it)
            if p["id"] in selected:
                it.setSelected(True)

    # ---------- busca no texto ----------
    def _toggle_fulltext(self, on):
        self.search.setPlaceholderText("Buscar no texto dos PDFs e das notas..." if on
                                       else "Pesquisar PDFs catalogados...")
        self.stack.setCurrentIndex(1 if on else 0)
        self.search_info.setVisible(on)
        if on and not self.db.has_fts:
            self.search_info.setText("A busca no texto não está disponível nesta instalação (SQLite sem FTS5).")
        self._on_search()
        self.search.setFocus()

    def set_index_status(self, text, finished=False):
        self._index_status = text
        if self.fulltext.isChecked():
            if finished:
                self._on_search()      # o índice cresceu: refaz a busca
            else:
                self._show_info()

    def _show_info(self, base=""):
        extra = getattr(self, "_index_status", "")
        self.search_info.setText("\n".join(x for x in (base or getattr(self, "_last_info", ""), extra) if x))

    def _on_search(self):
        self._search_timer.stop()
        if not self.fulltext.isChecked():
            self.refresh_pdfs()
            return
        text = self.search.text().strip()
        res = self.results.run(text) if text else None
        if res is None:
            self.results.clear()
            info = "Digite uma ou mais palavras."
        elif res[0] == 0:
            info = "Nada encontrado."
        else:
            info = f"{res[0]} trecho(s) em {res[1]} PDF(s)" + (" (mostrando os 400 mais relevantes)" if res[0] >= 400 else "")
        self._last_info = info
        self._show_info(info)

    def set_tag_filter(self, tag):
        self.tag_filter = tag
        self.filter_label.setVisible(bool(tag))
        if tag:
            self.filter_label.setText(f"Filtrando pela tag <b>{tag}</b> — <a href='x'>limpar</a>")
        self.refresh_pdfs()

    def select_pdf(self, pdf_id):
        for i in range(self.list.count()):
            it = self.list.item(i)
            if it.data(Qt.UserRole) == pdf_id:
                self.list.setCurrentItem(it)
                return

    def selected_pdf_ids(self):
        return [i.data(Qt.UserRole) for i in self.list.selectedItems()]

    # ---------- importação ----------
    def import_paths(self, files, folder_id=None):
        if not files:
            return []
        mode = importer.ask_import_mode(self.settings, len(files), self)
        if not mode:
            return []
        ids, existing, errors = importer.import_files(self.db, files, mode, folder_id, self)
        self.refresh()
        self.libraryChanged.emit()
        msg = f"{len(ids) - existing} PDF(s) importado(s)."
        if existing:
            msg += f" {existing} já estava(m) no explorador."
        if errors:
            QMessageBox.warning(self, "Importar", msg + "\n\nErros:\n" + "\n".join(errors[:15]))
        return ids

    def add_files(self, folder_id=None):
        files, _ = QFileDialog.getOpenFileNames(self, "Adicionar PDFs", "", "PDF (*.pdf)")
        self.import_paths(files, folder_id if folder_id is not None else self.active_folder_id())

    def add_folder_from_pc(self, folder_id=None):
        d = QFileDialog.getExistingDirectory(self, "Escolher pasta com PDFs")
        if not d:
            return
        res = importer.run_scan(self, [d], self.db.known_paths())
        if res is None:
            return
        files, dirs = res
        if not files:
            QMessageBox.information(self, "Procurar", "Nenhum PDF novo nessa pasta.")
            return
        self.import_paths(files, folder_id if folder_id is not None else self.active_folder_id())
        self.db.mark_scanned(dirs)

    def scan_pc(self):
        first = not self.db.get_setting("pc_scanned", False)
        roots = importer.all_drives()
        text = ("Esta é a primeira busca: o PC inteiro será verificado ("
                + ", ".join(roots) + "). Pode demorar alguns minutos." if first else
                "Procurar PDFs novos no PC? Só serão listados os que ainda não estão no explorador.")
        if QMessageBox.question(self, "Procurar PDFs no PC", text) != QMessageBox.Yes:
            return
        res = importer.run_scan(self, roots, self.db.known_paths())
        if res is None:
            return
        files, dirs = res
        self.db.set_setting("pc_scanned", True)
        if not files:
            QMessageBox.information(self, "Procurar", "Nenhum PDF novo encontrado.")
            return
        if QMessageBox.question(self, "Procurar PDFs no PC",
                                f"{len(files)} PDF(s) novo(s) em {len(dirs)} pasta(s). Importar?") \
                != QMessageBox.Yes:
            return
        self.import_paths(files, self.active_folder_id())
        self.db.mark_scanned(dirs)

    # ---------- pastas ----------
    def new_folder(self):
        name, ok = QInputDialog.getText(self, "Nova pasta virtual", "Nome da pasta:")
        if ok and name.strip():
            fid = self.db.add_folder(name.strip())
            self.refresh()
            self._select_folder(fid)

    def _select_folder(self, fid):
        for i in range(self.tree.topLevelItemCount()):
            it = self.tree.topLevelItem(i)
            if it.data(0, Qt.UserRole) == fid:
                self.tree.setCurrentItem(it)

    def rename_folder(self, item):
        fid = item.data(0, Qt.UserRole)
        if not isinstance(fid, int):
            return
        old = item.text(0).rsplit(" (", 1)[0]
        name, ok = QInputDialog.getText(self, "Renomear pasta", "Novo nome:", text=old)
        if ok and name.strip():
            self.db.rename_folder(fid, name.strip())
            self.refresh()

    def color_folder(self, item):
        fid = item.data(0, Qt.UserRole)
        c = QColorDialog.getColor(QColor("#e0b040"), self, "Cor da pasta")
        if c.isValid():
            self.db.set_folder_color(fid, c.name())
            self.refresh()

    def delete_selected_folders(self):
        ids = [i.data(0, Qt.UserRole) for i in self.tree.selectedItems()
               if isinstance(i.data(0, Qt.UserRole), int)]
        if not ids:
            return
        if QMessageBox.question(self, "Excluir pastas",
                                f"Excluir {len(ids)} pasta(s) virtual(is)? Os PDFs continuam no explorador.") \
                == QMessageBox.Yes:
            self.db.delete_folders(ids)
            self.refresh()
            self.libraryChanged.emit()

    def _folder_menu(self, pos):
        item = self.tree.itemAt(pos)
        if not item:
            m = QMenu(self); m.addAction("Nova pasta virtual", self.new_folder)
            return m.exec(self.tree.viewport().mapToGlobal(pos))
        fid = item.data(0, Qt.UserRole)
        target = fid if isinstance(fid, int) else None
        m = QMenu(self)
        m.addAction("Adicionar PDFs avulsos...", lambda: self.add_files(target))
        m.addAction("Adicionar PDFs de uma pasta do PC...", lambda: self.add_folder_from_pc(target))
        m.addSeparator()
        m.addAction("Nova pasta virtual", self.new_folder)
        if isinstance(fid, int):
            m.addAction("Renomear", lambda: self.rename_folder(item))
            m.addAction("Cor da pasta...", lambda: self.color_folder(item))
            m.addSeparator()
            m.addAction("Excluir pasta", self.delete_selected_folders)
        m.exec(self.tree.viewport().mapToGlobal(pos))

    def _on_drop(self, target, ids):
        if isinstance(target, int):
            self.db.add_to_folder(target, ids)
            self.refresh()
            self.libraryChanged.emit()

    def _on_files_drop(self, target, files):
        self.import_paths(files, target if isinstance(target, int) else None)

    # ---------- PDFs ----------
    def remove_selected_pdfs(self):
        ids = self.selected_pdf_ids()
        if not ids:
            return
        if QMessageBox.question(self, "Remover do explorador",
                                f"Tem certeza? {len(ids)} PDF(s) sairão do explorador.\n"
                                "Os arquivos e as notas não são apagados do disco.") == QMessageBox.Yes:
            self.db.remove_pdfs(ids)
            self.refresh()
            self.pdfsRemoved.emit(ids)
            self.libraryChanged.emit()

    def _pdf_menu(self, pos):
        item = self.list.itemAt(pos)
        if not item:
            return
        ids = self.selected_pdf_ids() or [item.data(Qt.UserRole)]
        folder = self.current_folder()
        m = QMenu(self)
        m.addAction("Abrir", lambda: self.pdfActivated.emit(item.data(Qt.UserRole)))
        m.addAction("Mostrar no Explorador de Arquivos", lambda: self._reveal(item.data(Qt.UserRole)))
        m.addSeparator()
        m.addAction(f"Buscar dados pelo DOI{'' if len(ids) == 1 else f' ({len(ids)} PDFs)'}",
                    lambda: self.doiRequested.emit(ids))
        cm = m.addMenu("Citar" if len(ids) == 1 else f"Citar ({len(ids)} PDFs, em ordem alfabética)")
        add_cite_actions(cm, lambda: [self.db.pdf(i) for i in ids], status=self.status.emit)
        m.addSeparator()
        add_menu = m.addMenu("Adicionar à pasta")
        move_menu = m.addMenu("Mover para outra pasta")
        for f in self.db.folders():
            add_menu.addAction(color_dot(f["color"]), f["name"],
                               lambda fid=f["id"]: self._on_drop(fid, ids))
            if isinstance(folder, int) and f["id"] != folder:
                move_menu.addAction(color_dot(f["color"]), f["name"],
                                    lambda fid=f["id"]: self._move(folder, fid, ids))
        move_menu.setEnabled(isinstance(folder, int) and not move_menu.isEmpty())
        add_menu.setEnabled(not add_menu.isEmpty())
        if isinstance(folder, int):
            m.addAction("Remover da pasta", lambda: self._remove_from_folder(folder, ids))
        m.addSeparator()
        m.addAction("Remover do explorador...", self.remove_selected_pdfs)
        m.exec(self.list.viewport().mapToGlobal(pos))

    def _move(self, src, dst, ids):
        self.db.add_to_folder(dst, ids)
        self.db.remove_from_folder(src, ids)
        self.refresh(); self.libraryChanged.emit()

    def _remove_from_folder(self, folder, ids):
        self.db.remove_from_folder(folder, ids)
        self.refresh(); self.libraryChanged.emit()

    def _reveal(self, pdf_id):
        path = self.db.pdf_path(pdf_id)
        if os.name == "nt":
            subprocess.Popen(["explorer", "/select,", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(Path(path).parent)])
