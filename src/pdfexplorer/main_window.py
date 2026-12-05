"""Janela principal: os quatro painéis em docks móveis, destacáveis e com layout salvo."""
import time
from pathlib import Path

from PySide6.QtCore import QByteArray, QSize, Qt, QTimer, QUrl, QUrlQuery
from PySide6.QtGui import QAction, QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QDockWidget, QFileDialog, QLabel, QMainWindow, QMessageBox,
                               QSizePolicy, QTabWidget, QToolBar, QToolButton, QMenu, QWidget)

from . import __copyright__, __url__, __version__, backup, importer, paths
from .db import now
from .icons import glyph_icon
from .info_panel import InfoPanel
from .library_panel import LibraryPanel
from .note_panel import NotePanel
from .search import Indexer
from .settings import Settings, SettingsDialog
from .theme import apply_theme
from .viewer_panel import MODE_HAND, ViewerPanel


APP_TITLE = f"pdf-explorer {__version__} — Prof. Dr Márcio Andrei Guimarães"


class MainWindow(QMainWindow):
    def __init__(self, db):
        super().__init__()
        self.db = db
        self.settings = Settings(db)
        self.current_pdf = None
        self._shown_key = None             # aba cujo PDF está carregado no leitor
        self.setWindowTitle(APP_TITLE)
        self.resize(1400, 860)
        self.setDockNestingEnabled(True)
        self.setDockOptions(QMainWindow.AnimatedDocks | QMainWindow.AllowNestedDocks
                            | QMainWindow.AllowTabbedDocks | QMainWindow.GroupedDragging)

        self.library = LibraryPanel(db, self.settings)
        self.viewer = ViewerPanel(self.settings)
        self.note = NotePanel(db, self.settings)
        self.info = InfoPanel(db)

        self.dock_a = self._dock("A · Biblioteca", "painel_a", self.library)
        self.dock_b = self._dock("B · Leitor de PDF", "painel_b", self.viewer)
        self.dock_c = self._dock("C · Nota", "painel_c", self.note)
        self.dock_d = self._dock("D · Informações", "painel_d", self.info)
        # Sem widget central: os quatro painéis dividem a janela inteira.
        self.setCentralWidget(None)
        self._default_layout()
        self.default_state = self.saveState()

        self.indexer = Indexer(db, self)
        self._index_timer = QTimer(self, singleShot=True, interval=1500, timeout=self.indexer.start)

        self._build_toolbar()
        self._connect()
        self._restore()
        QTimer.singleShot(2500, self.indexer.start)
        self._backup_thread = None
        self._restoring = False
        QTimer.singleShot(20000, self._auto_backup)      # espera o programa abrir e o índice começar
        if self.settings["ai_autostart"]:
            QTimer.singleShot(1500, self._start_ollama)

    # ---------- montagem ----------
    def _dock(self, title, name, widget):
        d = QDockWidget(title, self)
        d.setObjectName(name)
        d.setWidget(widget)
        d.setFeatures(QDockWidget.DockWidgetMovable | QDockWidget.DockWidgetFloatable
                      | QDockWidget.DockWidgetClosable)
        return d

    def _default_layout(self):
        for d in (self.dock_a, self.dock_b, self.dock_c, self.dock_d):
            d.setFloating(False)
            d.show()
        self.addDockWidget(Qt.LeftDockWidgetArea, self.dock_a)
        self.splitDockWidget(self.dock_a, self.dock_b, Qt.Horizontal)
        self.splitDockWidget(self.dock_b, self.dock_d, Qt.Horizontal)
        self.splitDockWidget(self.dock_b, self.dock_c, Qt.Vertical)
        self.resizeDocks([self.dock_a, self.dock_b, self.dock_d], [260, 820, 300], Qt.Horizontal)
        self.resizeDocks([self.dock_b, self.dock_c], [520, 300], Qt.Vertical)

    def _build_toolbar(self):
        tb = QToolBar("Principal")
        tb.setObjectName("toolbar_principal")
        tb.setMovable(False)
        tb.setIconSize(QSize(20, 20))
        tb.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.addToolBar(Qt.TopToolBarArea, tb)
        self.toggle_a = self.dock_a.toggleViewAction()
        self.toggle_a.setIcon(glyph_icon("◧")); self.toggle_a.setText("Biblioteca")
        self.toggle_a.setToolTip("Recolher/mostrar o painel A")
        self.toggle_d = self.dock_d.toggleViewAction()
        self.toggle_d.setIcon(glyph_icon("◨")); self.toggle_d.setText("Informações")
        self.toggle_d.setToolTip("Recolher/mostrar o painel D")
        tb.addAction(self.toggle_a)
        tb.addAction(self.toggle_d)
        tb.addSeparator()
        ws = QToolButton(); ws.setText("Workspace"); ws.setIcon(glyph_icon("▦"))
        ws.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        ws.setPopupMode(QToolButton.InstantPopup)
        m = QMenu(ws)
        m.addAction("Salvar workspace", self.save_workspace, QKeySequence("Ctrl+Shift+S"))
        m.addAction("Restaurar workspace salvo", self.restore_workspace)
        m.addAction("Layout padrão", self.reset_layout)
        m.addSeparator()
        m.addAction("Destacar painel B (leitor)", lambda: self._float(self.dock_b))
        m.addAction("Destacar painel C (nota)", lambda: self._float(self.dock_c))
        m.addAction("Recolocar painéis destacados", self._dock_all)
        m.addSeparator()
        for d in (self.dock_a, self.dock_b, self.dock_c, self.dock_d):
            m.addAction(d.toggleViewAction())
        ws.setMenu(m)
        tb.addWidget(ws)
        tb.addAction(glyph_icon("◎"), "Mapa", self.show_graph).setToolTip(
            "Mapa de ligações entre as notas, os PDFs e as tags")
        tb.addAction(glyph_icon("✦"), "IA", self.show_ai).setToolTip(
            "Assistente de IA (Ollama, no seu computador): resumo e perguntas sobre o PDF aberto")
        bk = QToolButton(); bk.setText("Backup"); bk.setIcon(glyph_icon("⛁"))
        bk.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        bk.setPopupMode(QToolButton.InstantPopup)
        m = QMenu(bk)
        m.addAction("Fazer backup agora", lambda: self.run_backup("manual"))
        m.addAction("Restaurar um backup…", self.restore_backup)
        m.addAction("Abrir a pasta dos backups", self.open_backup_dir)
        m.addSeparator()
        m.addAction("Configurar backup…", lambda: self.open_settings("Backup"))
        bk.setMenu(m)
        tb.addWidget(bk)
        spacer = QWidget(); spacer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        tb.addWidget(spacer)
        self.title_label = QLabel()
        tb.addWidget(self.title_label)
        spacer2 = QWidget(); spacer2.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        tb.addWidget(spacer2)
        gear = tb.addAction(glyph_icon("⚙"), "Configurações", self.open_settings)
        gear.setShortcut(QKeySequence("Ctrl+,"))
        tb.addAction(glyph_icon("?"), "Sobre", self.about)

    def _connect(self):
        self.library.pdfActivated.connect(self.open_pdf)
        self.library.pdfsRemoved.connect(self._on_pdfs_removed)
        self.library.searchHit.connect(self._on_search_hit)
        self.library.libraryChanged.connect(lambda: self._index_timer.start())
        self.note.saved.connect(lambda pid, path: self.indexer.index_note(pid, path))
        self.viewer.annotationsToNote.connect(self._annotations_to_note)
        self.viewer.ocrDone.connect(lambda _pid: self._index_timer.start())
        self.indexer.progress.connect(self._on_index_progress)
        self.indexer.finished.connect(lambda: self.library.set_index_status("", finished=True))
        self.library.libraryChanged.connect(lambda: self.info.load(self.current_pdf))
        self.viewer.openRequested.connect(self.open_file)
        self.viewer.closeRequested.connect(self.close_pdf)
        tb = self.viewer.tabbar
        tb.currentChanged.connect(self._on_tab_changed)
        tb.tabCloseRequested.connect(self.close_tab)
        tb.setContextMenuPolicy(Qt.CustomContextMenu)
        tb.customContextMenuRequested.connect(self._tab_menu)
        for keys, fn in (("Ctrl+Tab", lambda: self._cycle_tab(1)), ("Ctrl+Shift+Tab", lambda: self._cycle_tab(-1)),
                         ("Ctrl+W", self.close_pdf)):
            sc = QShortcut(QKeySequence(keys), self)
            sc.setContext(Qt.ApplicationShortcut)
            sc.activated.connect(fn)
        self.viewer.textCaptured.connect(self._on_text)
        self.viewer.areaCaptured.connect(self._on_area)
        self.viewer.modeChanged.connect(self.note.set_capture_mode)
        self.note.captureModeRequested.connect(self.viewer.set_mode)
        self.note.linkActivated.connect(self.open_link)
        self.info.metadataChanged.connect(self._on_metadata)
        self.info.tagClicked.connect(self._filter_tag)
        self.info.tagsChanged.connect(self.library.refresh_pdfs)
        self.info.exportRequested.connect(self.export_refs)
        self.info.importRequested.connect(self.import_refs)
        self.info.doiRequested.connect(lambda: self.lookup_doi([self.current_pdf] if self.current_pdf else []))
        self.info.insertReference.connect(self._insert_reference)
        self.info.insertCitation.connect(self._insert_citation)
        self.info.status.connect(lambda t: self.statusBar().showMessage(t, 5000))
        self.library.doiRequested.connect(self.lookup_doi)
        self.library.status.connect(lambda t: self.statusBar().showMessage(t, 5000))

    # ---------- workspace ----------
    def _float(self, dock):
        dock.setFloating(True)
        dock.resize(900, 700)
        dock.show()

    def _dock_all(self):
        for d in (self.dock_a, self.dock_b, self.dock_c, self.dock_d):
            d.setFloating(False)

    def save_workspace(self):
        self.db.set_setting("workspace_state", bytes(self.saveState().toBase64()).decode())
        self.db.set_setting("workspace_geometry", bytes(self.saveGeometry().toBase64()).decode())
        self.statusBar().showMessage("Workspace salvo.", 3000)

    def restore_workspace(self):
        state = self.db.get_setting("workspace_state")
        geo = self.db.get_setting("workspace_geometry")
        if geo:
            self.restoreGeometry(QByteArray.fromBase64(geo.encode()))
        if state:
            self.restoreState(QByteArray.fromBase64(state.encode()))
        return bool(state)

    def reset_layout(self):
        self.restoreState(self.default_state)
        self._dock_all()
        self._default_layout()

    def _restore(self):
        if not self.restore_workspace():
            geo = self.db.get_setting("window_geometry")
            if geo:
                self.restoreGeometry(QByteArray.fromBase64(geo.encode()))
        tabs, last = [], None
        if self.settings["startup_tabs"] != "blank":
            tabs = [t for t in (self.db.get_setting("open_tabs") or []) if self.db.pdf(t)]
            last = self.db.get_setting("last_pdf")
            if last and self.db.pdf(last) and last not in tabs:
                tabs.append(last)
        if tabs:
            QTimer.singleShot(0, lambda: self._reopen_tabs(tabs, last))
        elif self.db.count_all() == 0:
            QTimer.singleShot(300, self.first_run)

    def _reopen_tabs(self, tabs, active):
        views = self.db.get_setting("tab_views") or {}
        for pdf_id in tabs:
            pdf = self.db.pdf(pdf_id)
            if pdf and paths.from_store(pdf["path"]).exists() and self._find_tab(("pdf", pdf_id)) < 0:
                tb = self.viewer.tabbar
                tb.blockSignals(True)
                i = self._add_tab({"pdf": pdf_id, "view": views.get(str(pdf_id))}, pdf["title"] or pdf["filename"])
                tb.setCurrentIndex(i)
                tb.blockSignals(False)
        i = self._find_tab(("pdf", active)) if active in tabs else 0
        if self.viewer.tabbar.count():
            self._activate_tab(max(0, i))

    def first_run(self):
        box = QMessageBox(self)
        box.setWindowTitle("Bem-vindo ao pdf-explorer")
        box.setText("Como você quer começar?")
        b1 = box.addButton("Adicionar um PDF", QMessageBox.AcceptRole)
        b2 = box.addButton("Buscar em uma pasta", QMessageBox.AcceptRole)
        b3 = box.addButton("Buscar no PC inteiro", QMessageBox.AcceptRole)
        box.addButton("Depois", QMessageBox.RejectRole)
        box.exec()
        clicked = box.clickedButton()
        if clicked is b1:
            self.library.add_files()
        elif clicked is b2:
            self.library.add_folder_from_pc()
        elif clicked is b3:
            self.library.scan_pc()

    # ---------- PDFs e abas ----------
    # Cada aba guarda só o PDF e o ponto onde a leitura parou; o leitor carrega um documento
    # por vez, então muitas abas abertas não pesam na memória.
    MAX_TABS = 15

    def _tab_key(self, i):
        d = self.viewer.tabbar.tabData(i) or {}
        return ("pdf", d["pdf"]) if d.get("pdf") else ("file", d.get("path"))

    def _find_tab(self, key):
        for i in range(self.viewer.tabbar.count()):
            if self._tab_key(i) == key:
                return i
        return -1

    def _add_tab(self, data, title):
        tb = self.viewer.tabbar
        # passou do limite: fecha a aba usada há mais tempo (que não seja a atual)
        while tb.count() >= self.MAX_TABS:
            order = sorted(range(tb.count()), key=lambda i: (tb.tabData(i) or {}).get("used", 0))
            victim = next(i for i in order if i != tb.currentIndex())
            tb.blockSignals(True); tb.removeTab(victim); tb.blockSignals(False)
        tb.blockSignals(True)      # a aba só deve ser aberta depois de receber os dados
        i = tb.insertTab(tb.currentIndex() + 1 if tb.count() else 0, title[:30] + ("…" if len(title) > 30 else ""))
        tb.setTabData(i, data)
        tb.setTabToolTip(i, title)
        tb.blockSignals(False)
        tb.setVisible(True)
        return i

    def open_pdf(self, pdf_id):
        """Abre o PDF numa aba (ou só troca para a aba dele, se já estiver aberto)."""
        pdf = self.db.pdf(pdf_id)
        if not pdf:
            return
        i = self._find_tab(("pdf", pdf_id))
        if i < 0:
            path = paths.from_store(pdf["path"])
            if not path.exists():
                QMessageBox.warning(self, "Arquivo não encontrado",
                                    f"O arquivo não está mais em:\n{path}\n\nSe ele estava em outro PC ou "
                                    "unidade, importe-o novamente escolhendo copiar para a pasta PDFS.")
                return
            i = self._add_tab({"pdf": pdf_id}, pdf["title"] or pdf["filename"])
        self._activate_tab(i)

    def _activate_tab(self, i):
        tb = self.viewer.tabbar
        if tb.currentIndex() != i:
            tb.setCurrentIndex(i)          # dispara _on_tab_changed
        elif self._shown_key != self._tab_key(i) or not self.viewer.doc:
            self._on_tab_changed(i)

    def _remember_view(self):
        """Guarda página/zoom da aba que está saindo de cena."""
        if self._shown_key is None:
            return
        i = self._find_tab(self._shown_key)
        if i >= 0 and self.viewer.doc:
            d = dict(self.viewer.tabbar.tabData(i) or {})
            d["view"] = self.viewer.view_state()
            self.viewer.tabbar.setTabData(i, d)

    def _on_tab_changed(self, i):
        tb = self.viewer.tabbar
        if i < 0:
            return
        key = self._tab_key(i)
        if key == self._shown_key and self.viewer.doc:
            return
        self._remember_view()
        d = dict(tb.tabData(i) or {})
        d["used"] = time.time()
        tb.setTabData(i, d)
        ok = self._show_pdf(d["pdf"], d.get("view")) if d.get("pdf") else self._show_file(d["path"], d.get("view"))
        if not ok:
            tb.removeTab(i)    # o arquivo sumiu: a aba sai e outra assume
            if tb.count() == 0:
                self._clear_view()
            return
        self._shown_key = key

    def _show_pdf(self, pdf_id, view=None):
        pdf = self.db.pdf(pdf_id)
        if not pdf:
            return False
        path = paths.from_store(pdf["path"])
        try:
            self.viewer.load(path)
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "Erro ao abrir", f"Não foi possível abrir o PDF:\n{e}")
            return False
        self.viewer.restore_view(view)
        self.current_pdf = pdf_id
        self.viewer.set_context(self.db, pdf_id)
        if not pdf["pages"] and self.viewer.doc:
            self.db.update_pdf(pdf_id, pages=self.viewer.doc.page_count)
        self.db.update_pdf(pdf_id, last_opened=now())
        self.db.set_setting("last_pdf", pdf_id)
        self.note.load(pdf_id)
        self.info.load(pdf_id)
        if pdf_id not in self.library.selected_pdf_ids():
            self.library.select_pdf(pdf_id)
        title = pdf["title"] or pdf["filename"]
        self.title_label.setText(f"<b>{title[:90]}</b>")
        self.setWindowTitle(f"{title} — {APP_TITLE}")
        if getattr(self, "ai", None) is not None:
            self.ai.set_pdf(pdf_id)
        return True

    def _show_file(self, path, view=None):
        """PDF fora do catálogo: só visualiza, sem nota."""
        try:
            self.viewer.load(path)
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "Erro ao abrir", f"Não foi possível abrir o PDF:\n{e}")
            return False
        self.viewer.restore_view(view)
        self.note.clear()
        self.info.load(None)
        self.current_pdf = None
        self.title_label.setText(f"<b>{Path(path).name}</b> (não catalogado)")
        self.setWindowTitle(f"{Path(path).name} — {APP_TITLE}")
        return True

    def open_file(self, path):
        """PDF aberto pelo botão Abrir do leitor."""
        if self.settings["auto_add_opened"]:
            found = self.db.find_pdf(path)
            ids = [found["id"]] if found else self.library.import_paths([path], self.library.active_folder_id())
            if ids:
                self.library.select_pdf(ids[0])
                self.open_pdf(ids[0])
            return
        i = self._find_tab(("file", str(path)))
        if i < 0:
            i = self._add_tab({"path": str(path)}, Path(path).name)
        self._activate_tab(i)

    def close_tab(self, i):
        """Fecha a aba (e a nota do PDF, que é salva antes). Outra aba assume, se houver."""
        tb = self.viewer.tabbar
        if not (0 <= i < tb.count()):
            return
        if self._tab_key(i) == self._shown_key:
            self.note.save()
            self._shown_key = None
        tb.removeTab(i)          # se era a atual, a vizinha é aberta por _on_tab_changed
        if tb.count() == 0:
            self._clear_view()
        elif self._shown_key is None:
            self._on_tab_changed(tb.currentIndex())

    def close_pdf(self):
        """Botão Fechar PDF: fecha a aba atual."""
        if self.viewer.tabbar.count():
            self.close_tab(self.viewer.tabbar.currentIndex())
        else:
            self._clear_view()

    def _tab_menu(self, pos):
        tb = self.viewer.tabbar
        i = tb.tabAt(pos)
        if i < 0:
            return
        m = QMenu(self)
        m.addAction("Fechar aba", lambda: self.close_tab(i))
        m.addAction("Fechar as outras abas", lambda: self._close_others(i))
        m.addAction("Fechar todas as abas", lambda: [self.close_tab(0) for _ in range(tb.count())])
        m.exec(tb.mapToGlobal(pos))

    def _close_others(self, keep):
        tb = self.viewer.tabbar
        key = self._tab_key(keep)
        self._activate_tab(keep)
        for j in reversed(range(tb.count())):
            if self._tab_key(j) != key:
                tb.blockSignals(True); tb.removeTab(j); tb.blockSignals(False)

    def _cycle_tab(self, step):
        tb = self.viewer.tabbar
        if tb.count() > 1:
            self._activate_tab((tb.currentIndex() + step) % tb.count())

    def _clear_view(self):
        self.note.clear()
        self.viewer.close_doc()
        self.info.load(None)
        self.current_pdf = None
        self._shown_key = None
        self.viewer.tabbar.setVisible(self.viewer.tabbar.count() > 0)
        self.db.set_setting("last_pdf", None)
        self.title_label.clear()
        self.setWindowTitle(APP_TITLE)
        self.library.list.clearSelection()

    def _rename_tab(self, pdf_id):
        i = self._find_tab(("pdf", pdf_id))
        pdf = self.db.pdf(pdf_id)
        if i >= 0 and pdf:
            title = pdf["title"] or pdf["filename"]
            self.viewer.tabbar.setTabText(i, title[:30] + ("…" if len(title) > 30 else ""))
            self.viewer.tabbar.setTabToolTip(i, title)

    def _on_pdfs_removed(self, ids):
        tb = self.viewer.tabbar
        for j in reversed(range(tb.count())):
            if self._tab_key(j)[0] == "pdf" and self._tab_key(j)[1] in ids:
                self.close_tab(j)

    def _on_index_progress(self, done, total):
        msg = f"Preparando a busca no texto: {done} de {total} PDF(s)..." if done < total else ""
        self.library.set_index_status(msg)

    def _on_search_hit(self, pdf_id, page, terms):
        """Resultado da busca clicado: abre o PDF (em aba) e mostra o trecho."""
        self.open_pdf(pdf_id)
        if self.current_pdf != pdf_id:
            return
        if page < 0:
            self.dock_c.show(); self.dock_c.raise_()
            QTimer.singleShot(50, lambda: self.note.find_text(terms))
        else:
            self.dock_b.show(); self.dock_b.raise_()
            QTimer.singleShot(50, lambda: self.viewer.highlight_terms(page, terms))

    def _on_text(self, text, page, loc=None):
        if self.current_pdf:
            self.note.insert_pdf_text(text, page, loc)
            self.statusBar().showMessage(f"Texto da página {page} copiado e inserido na nota.", 3000)
        else:
            self.statusBar().showMessage("Texto copiado para a área de transferência.", 3000)

    def _on_area(self, pix, page, loc=None):
        if self.current_pdf:
            self.note.insert_pdf_area(pix, page, loc)
            self.statusBar().showMessage(f"Área da página {page} salva em Notas/Anexos e inserida na nota.", 3000)
        else:
            self.statusBar().showMessage("Imagem copiada para a área de transferência.", 3000)

    def open_link(self, url):
        """Link clicado na nota: pdfexplorer:// leva ao trecho do PDF; os demais abrem no navegador."""
        q = QUrl(url)
        if q.scheme() != "pdfexplorer":
            QDesktopServices.openUrl(q)
            return
        params = dict(QUrlQuery(q).queryItems())
        try:
            pdf_id = int(params.get("pdf", 0)) or self.current_pdf
            page = int(params.get("page", 1)) - 1
            rect = [float(v) for v in params["rect"].split(",")] if params.get("rect") else None
        except ValueError:
            return
        if pdf_id and pdf_id != self.current_pdf:
            self.library.select_pdf(pdf_id)
            self.open_pdf(pdf_id)
        self.dock_b.show()
        QTimer.singleShot(50, lambda: self.viewer.go_to_rect(page, rect))

    def lookup_doi(self, ids):
        from . import refs_ui
        ids = [i for i in ids if i]
        if not ids:
            return
        if len(ids) == 1:
            changed = ids if refs_ui.lookup_one(self.db, ids[0], self) else []
        else:
            changed = refs_ui.lookup_many(self.db, ids, self)
        for pid in changed:
            self._on_metadata(pid)
        if changed:
            self.info.load(self.current_pdf)
            self.statusBar().showMessage("Dados atualizados pelo Crossref.", 4000)

    def _insert_reference(self, style):
        self.note.insert_reference(style)
        self.dock_c.show()
        self.statusBar().showMessage("Referência inserida no fim da nota.", 3000)

    def show_graph(self):
        from .graph_view import GraphWindow
        self.note.save()
        if getattr(self, "graph", None) is None:
            self.graph = GraphWindow(self.db, self)
            self.graph.pdfClicked.connect(lambda pid: (self.open_pdf(pid), self.raise_(), self.activateWindow()))
        self.graph.show_graph(self.current_pdf)

    # ---------- assistente de IA ----------
    def _start_ollama(self):
        from .ai_window import OllamaStarter
        self._ollama_starter = OllamaStarter(self.settings["ai_host"], self.settings["ai_ollama_path"], self)
        self._ollama_starter.message.connect(lambda t, ms: self.statusBar().showMessage(t, ms))
        self._ollama_starter.start()

    def show_ai(self):
        if getattr(self, "ai", None) is None:
            from .ai_window import AiWindow
            self.ai = AiWindow(self.db, self.settings, self)
            self.ai.insertToNote.connect(self._ai_to_note)
            self.ai.abstractSaved.connect(self._ai_abstract)
            self.ai.linkClicked.connect(self.open_link)
        self.ai.set_pdf(self.current_pdf, lambda: self.viewer.current_page() + 1)
        self.ai.show(); self.ai.raise_(); self.ai.activateWindow()

    def _ai_to_note(self, pdf_id, block):
        if self.current_pdf != pdf_id:
            self.open_pdf(pdf_id)
        self.note.append_markdown(block)
        self.statusBar().showMessage("Resposta da IA inserida no fim da nota.", 4000)

    def _ai_abstract(self, pdf_id):
        self._on_metadata(pdf_id)
        if self.current_pdf == pdf_id:
            self.info.load(pdf_id)

    def _annotations_to_note(self, group):
        """Coloca na nota todas as anotações do PDF aberto (respeitando o filtro de categoria)."""
        import pymupdf
        from . import notes_extra
        if not self.current_pdf or not self.viewer.doc:
            QMessageBox.information(self, "Anotações", "Abra um PDF da biblioteca primeiro.")
            return
        v = self.viewer
        cat = v.annot_filter.currentData()
        annots = [a for a in self.db.annotations(self.current_pdf) if not cat or a["category"] == cat]
        if not annots:
            QMessageBox.information(self, "Anotações", "Este PDF não tem anotações" + (f" na categoria {cat}." if cat else "."))
            return
        annots.sort(key=lambda a: (a["page"], v._annot_bounds(a)[1], v._annot_bounds(a)[0]))

        def image_for(a):
            try:
                pix = v.doc[a["page"]].get_pixmap(matrix=pymupdf.Matrix(3, 3), clip=pymupdf.Rect(*v._annot_bounds(a)),
                                                  alpha=False)
                target = self.note._next_attachment_name(".jpg")
                pix.save(str(target), output="jpg", jpg_quality=90)
                return f"Anexos/{target.name}".replace(" ", "%20")
            except Exception:  # noqa: BLE001
                return ""
        md = notes_extra.annotations_markdown(self.db.pdf(self.current_pdf), annots, group,
                                              self.settings["callout_citation"], v._annot_bounds, image_for)
        self.note._insert_at_end(md)
        self.dock_c.show()
        self.statusBar().showMessage(f"{len(annots)} anotação(ões) enviada(s) para a nota.", 4000)

    def _insert_citation(self, style):
        text = self.note.insert_citation(style)
        if text:
            self.dock_c.show()
            self.statusBar().showMessage(f"Citação {text} inserida na nota, onde estava o cursor.", 4000)

    def _on_metadata(self, pdf_id):
        self._rename_tab(pdf_id)
        self.library.refresh_pdfs()
        self.note.update_frontmatter(pdf_id)

    def _filter_tag(self, tag):
        self.dock_a.show()
        self.library.set_tag_filter(tag)

    # ---------- importar / exportar referências (painel D) ----------
    def import_refs(self, kind):
        from . import bibio
        filt = "RIS (*.ris *.txt)" if kind == "ris" else "CSV (*.csv *.txt)"
        path, _ = QFileDialog.getOpenFileName(self, f"Importar {kind.upper()}", "", filt)
        if not path:
            return
        try:
            if kind == "ris":
                raw = Path(path).read_bytes()
                text = next(raw.decode(e) for e in ("utf-8-sig", "cp1252", "latin-1") if _decodes(raw, e))
                records = bibio.parse_ris(text)
            else:
                records = bibio.parse_csv(path)
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "Importar", f"Não foi possível ler o arquivo:\n{e}")
            return
        if not records:
            QMessageBox.information(self, "Importar", "Nenhuma referência encontrada no arquivo.")
            return
        base = Path(path).parent
        n_pdfs = sum(1 for r in records if any(bibio.resolve_file(f, base) for f in r.get("files", [])))
        mode = self.settings["ris_pdf_mode"]
        mode_txt = {"copy": "copiados para", "move": "movidos para", "keep": "catalogados sem sair de onde estão, fora de"}[mode]
        box = QMessageBox(self)
        box.setWindowTitle(f"Importar {kind.upper()}")
        box.setText(f"{len(records)} referência(s) no arquivo, {n_pdfs} com PDF anexo encontrado.")
        box.setInformativeText(f"Os PDFs serão {mode_txt} a pasta PDFS (mude em Configurações → Exportar e importar).\n"
                               "Referências sem PDF atualizam os PDFs já catalogados com o mesmo DOI ou título.")
        b_all = box.addButton("Importar com os PDFs", QMessageBox.AcceptRole) if n_pdfs else None
        b_meta = box.addButton("Só os metadados", QMessageBox.AcceptRole)
        box.addButton("Cancelar", QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() not in (b_all, b_meta):
            return
        summary = bibio.import_records(self.db, records, base, box.clickedButton() is b_all, mode,
                                       self.library.active_folder_id(), self)
        self.library.refresh()
        self.info.refresh_all_tags()
        self.info.load(self.current_pdf)
        msg = (f"PDFs novos importados: {summary['pdfs']}\n"
               f"Referências com metadados atualizados: {summary['updated']}\n"
               f"Sem PDF e sem correspondência no catálogo: {len(summary['unmatched'])}")
        if summary["unmatched"]:
            msg += "\n\n" + "\n".join("• " + t[:90] for t in summary["unmatched"][:12])
            if len(summary["unmatched"]) > 12:
                msg += f"\n... e mais {len(summary['unmatched']) - 12}"
        if summary["errors"]:
            msg += "\n\nErros:\n" + "\n".join(summary["errors"][:8])
        QMessageBox.information(self, "Importar", msg)

    def export_refs(self):
        from . import bibio
        box = QMessageBox(self)
        box.setWindowTitle("Exportar dados")
        box.setText("Quais PDFs exportar?")
        opts = []
        if self.current_pdf:
            opts.append((box.addButton("PDF aberto", QMessageBox.AcceptRole), [self.db.pdf(self.current_pdf)]))
        sel = self.library.selected_pdf_ids()
        if sel:
            opts.append((box.addButton(f"Selecionados ({len(sel)})", QMessageBox.AcceptRole),
                         [self.db.pdf(i) for i in sel]))
        folder = self.library.current_folder()
        opts.append((box.addButton("Lista atual da biblioteca", QMessageBox.AcceptRole),
                     self.db.pdfs(folder, self.library.search.text().strip(), self.library.tag_filter)))
        opts.append((box.addButton("Todos", QMessageBox.AcceptRole), self.db.pdfs()))
        box.addButton("Cancelar", QMessageBox.RejectRole)
        box.exec()
        rows = next((r for b, r in opts if b is box.clickedButton()), None)
        if not rows:
            return
        out, filt = QFileDialog.getSaveFileName(self, "Exportar dados", str(Path.home() / "referencias.csv"),
                                                "CSV para Excel (*.csv);;RIS (Zotero, Mendeley...) (*.ris);;"
                                                "BibTeX (LaTeX, JabRef...) (*.bib)")
        if not out:
            return
        low = out.lower()
        kind = ("ris" if low.endswith(".ris") else "bib" if low.endswith(".bib") else "csv" if low.endswith(".csv")
                else "ris" if "RIS" in filt else "bib" if "BibTeX" in filt else "csv")
        if not low.endswith("." + kind):
            out += "." + kind
        {"ris": bibio.export_ris, "bib": bibio.export_bib, "csv": bibio.export_csv}[kind](self.db, rows, out)
        QMessageBox.information(self, "Exportar dados", f"{len(rows)} referência(s) exportada(s) para:\n{out}")

    # ---------- configurações ----------
    def open_settings(self, tab=None):
        dlg = SettingsDialog(self.settings, self)
        if tab:
            tw = dlg.findChild(QTabWidget)
            for i in range(tw.count()):
                if tw.tabText(i) == tab:
                    tw.setCurrentIndex(i)
        if dlg.exec():
            self.settings.update(dlg.result_values())
            apply_theme(QApplication.instance(), self.settings["theme"])
            self.note.apply_settings()
            self.viewer.refresh_categories()
            self.viewer.set_context(self.db, self.current_pdf)

    def about(self):
        QMessageBox.about(self, "Sobre o pdf-explorer",
                          f"<p style='font-size:15px'><b>pdf-explorer</b> — versão {__version__}</p>"
                          f"<p>Direitos autorais {__copyright__}.<br>"
                          "Software livre sob a licença GNU AGPL-3.0: você pode usar, copiar, estudar e "
                          "modificar o programa, mantendo este aviso e a mesma licença.</p>"
                          "<p>Planejado por Prof. Dr Márcio Andrei Guimarães<br>"
                          f"<a href='{__url__}'>{__url__.removeprefix('https://')}</a><br>"
                          "Desenvolvimento com o Claude Code</p>"
                          f"<p>Pasta do programa:<br>{paths.BASE}</p>"
                          f"<p>Último backup: {self._last_backup_text()}</p>")

    # ---------- backup ----------
    def _last_backup_text(self):
        last = self.db.get_setting("last_backup")
        return time.strftime("%d/%m/%Y %H:%M", time.localtime(float(last))) if last else "nenhum ainda"

    def _auto_backup(self):
        if backup.is_due(self.settings, self.db.get_setting("last_backup")):
            self.run_backup("auto")

    def run_backup(self, kind="manual"):
        if self._backup_thread and self._backup_thread.isRunning():
            if kind == "manual":
                self.statusBar().showMessage("Já há um backup em andamento.", 4000)
            return
        self.note.save()
        dest = backup.backup_dir(self.settings)
        t = backup.BackupThread(dest, kind, self.settings["backup_pdfs"], self.settings["backup_keep"], self)
        t.progress.connect(lambda n, tot: self.statusBar().showMessage(f"Fazendo backup… {n} de {tot} arquivo(s)"))
        t.done.connect(lambda path, err, removed: self._backup_done(kind, path, err, removed))
        self._backup_thread = t
        self.statusBar().showMessage("Fazendo backup…")
        t.start()

    def _backup_done(self, kind, path, err, removed):
        if err:
            self.statusBar().showMessage("O backup falhou.", 6000)
            QMessageBox.warning(self, "Backup", f"Não foi possível fazer o backup em:\n"
                                f"{backup.backup_dir(self.settings)}\n\nMotivo: {err}\n\n"
                                "Confira a pasta em Configurações › Backup (ex.: pendrive ou unidade desconectada).")
            return
        self.db.set_setting("last_backup", time.time())
        size = Path(path).stat().st_size / 1e6
        msg = f"Backup salvo: {Path(path).name} ({size:.1f} MB)"
        if removed:
            msg += f"; {removed} backup(s) antigo(s) apagado(s)"
        self.statusBar().showMessage(msg, 8000)
        if kind == "manual":
            QMessageBox.information(self, "Backup", f"Backup salvo em:\n{path}\n\nTamanho: {size:.1f} MB")

    def open_backup_dir(self):
        d = backup.backup_dir(self.settings)
        d.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(d)))

    def restore_backup(self):
        if self._backup_thread and self._backup_thread.isRunning():
            QMessageBox.information(self, "Restaurar backup", "Espere o backup em andamento terminar.")
            return
        d = backup.backup_dir(self.settings)
        path, _ = QFileDialog.getOpenFileName(self, "Restaurar backup", str(d), "Backup do pdf-explorer (*.zip)")
        if not path:
            return
        info, err = backup.read_info(path)
        if err:
            QMessageBox.warning(self, "Restaurar backup", err)
            return
        when = (info.get("data") or "").replace("T", " às ")
        if when[:10].count("-") == 2:
            y, mo, dd = when[:10].split("-")
            when = f"{dd}/{mo}/{y}{when[10:]}"
        text = (f"Restaurar o backup de {when or Path(path).name}?\n\n"
                f"Ele tem {info['_notas']} arquivo(s) da pasta Notas (notas e imagens)" + (f" e {info['_pdfs']} PDF(s)" if info["_pdfs"] else "") +
                ".\n\nOs dados atuais (PDFs cadastrados, pastas, tags, anotações e configurações) serão trocados "
                "pelos do backup, e as notas do backup substituem as atuais com o mesmo nome.\n\n"
                "Antes disso, um backup do estado atual é feito automaticamente, para você poder voltar atrás.\n"
                "O programa será fechado e aberto de novo.")
        if QMessageBox.question(self, "Restaurar backup", text) != QMessageBox.Yes:
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.note.save()
            safety = backup.make_backup(d, "antes-de-restaurar", False)
            self.indexer.stop()
            self.db.close()
            backup.restore(path)
        except Exception as e:  # noqa: BLE001
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "Restaurar backup", f"A restauração falhou: {e}\n\n"
                                 "Feche o programa e abra de novo. Se algo estiver errado, restaure o backup "
                                 "\"antes-de-restaurar\" da pasta de backups.")
            self._restoring = True
            QApplication.quit()
            return
        QApplication.restoreOverrideCursor()
        QMessageBox.information(self, "Restaurar backup", "Backup restaurado. O programa vai abrir de novo.\n\n"
                                f"(O estado anterior ficou salvo em {safety.name}.)")
        self._restoring = True
        _relaunch()
        QApplication.quit()

    def closeEvent(self, e):
        st = getattr(self, "_ollama_starter", None)
        if st is not None and st.isRunning():
            st.requestInterruption(); st.wait(1500)
        if self._restoring:            # o banco já foi trocado: não grava nada por cima
            super().closeEvent(e)
            return
        self.note.save()
        self.indexer.stop()
        self._remember_view()
        tb = self.viewer.tabbar
        ids = [tb.tabData(i).get("pdf") for i in range(tb.count()) if (tb.tabData(i) or {}).get("pdf")]
        self.db.set_setting("open_tabs", ids)
        self.db.set_setting("tab_views", {str(tb.tabData(i)["pdf"]): tb.tabData(i).get("view")
                                          for i in range(tb.count()) if (tb.tabData(i) or {}).get("pdf")})
        self.db.set_setting("window_geometry", bytes(self.saveGeometry().toBase64()).decode())
        super().closeEvent(e)


def _relaunch():
    import sys
    from PySide6.QtCore import QProcess
    if getattr(sys, "frozen", False):
        QProcess.startDetached(sys.executable, [])
    else:
        QProcess.startDetached(sys.executable, [str(Path(sys.argv[0]).resolve())] + sys.argv[1:])


def _decodes(raw, enc):
    try:
        raw.decode(enc)
        return True
    except UnicodeDecodeError:
        return False
