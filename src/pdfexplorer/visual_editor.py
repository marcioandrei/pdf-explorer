"""Editor visual da nota (estilo Obsidian/Typora), usando o Vditor dentro de um navegador embutido.

O texto Markdown continua sendo a fonte de verdade: o editor visual recebe o corpo da nota
(sem o frontmatter) e devolve o Markdown editado.
"""
import base64
import json
from pathlib import Path

from PySide6.QtCore import QObject, QUrl, Signal, Slot
from PySide6.QtGui import QImage
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QVBoxLayout, QWidget

from . import paths
from .notes_extra import callout_colors

EDITOR_DIR = Path(__file__).resolve().parent / "editor"


class _Bridge(QObject):
    readySignal = Signal()
    loadedSignal = Signal()
    changedSignal = Signal(str)
    linkSignal = Signal(str)

    def __init__(self, save_image):
        super().__init__()
        self._save_image = save_image

    @Slot()
    def ready(self):
        self.readySignal.emit()

    @Slot()
    def loaded(self):
        self.loadedSignal.emit()

    @Slot(str)
    def changed(self, md):
        self.changedSignal.emit(md)

    @Slot(str)
    def openLink(self, url):
        self.linkSignal.emit(url)

    @Slot(str, result=str)
    def saveImage(self, data_url):
        try:
            raw = base64.b64decode(data_url.split(",", 1)[1])
            img = QImage.fromData(raw)
            return self._save_image(img) or ""
        except Exception:  # noqa: BLE001
            return ""


class _Page(QWebEnginePage):
    """Links nunca navegam dentro do editor: vão para o pdf-explorer ou para o navegador."""
    linkClicked = Signal(str)

    def acceptNavigationRequest(self, url, nav_type, is_main_frame):
        if nav_type == QWebEnginePage.NavigationTypeLinkClicked:
            self.linkClicked.emit(url.toString())
            return False
        return super().acceptNavigationRequest(url, nav_type, is_main_frame)


class VisualEditor(QWidget):
    changed = Signal(str)
    linkActivated = Signal(str)

    def __init__(self, settings, save_image, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.view = QWebEngineView(self)
        self.page = _Page(self.view)
        self.view.setPage(self.page)
        s = self.page.settings()
        s.setAttribute(QWebEngineSettings.LocalContentCanAccessFileUrls, True)
        s.setAttribute(QWebEngineSettings.LocalContentCanAccessRemoteUrls, False)
        self.bridge = _Bridge(save_image)
        self.channel = QWebChannel(self.page)
        self.channel.registerObject("bridge", self.bridge)
        self.page.setWebChannel(self.channel)
        self.bridge.readySignal.connect(self._init_editor)
        self.bridge.loadedSignal.connect(self._on_loaded)
        self.bridge.changedSignal.connect(self.changed)
        self.bridge.linkSignal.connect(self.linkActivated)
        self.page.linkClicked.connect(self.linkActivated)
        self._ready = False
        self._pending = None      # (markdown, ir_ao_fim) a enviar quando o editor terminar de carregar
        self._markdown = ""
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.view)
        self.reload()

    def reload(self):
        """(Re)carrega o editor, por exemplo depois de mudar tema ou fontes."""
        self._ready = False
        self.view.setUrl(QUrl.fromLocalFile(str(EDITOR_DIR / "index.html")))

    def _config(self):
        st = self.settings
        colors = callout_colors(st)
        return {
            "cdn": QUrl.fromLocalFile(str(EDITOR_DIR / "vditor")).toString(),
            "base": QUrl.fromLocalFile(str(paths.NOTAS)).toString() + "/",
            "dark": False,  # a nota fica sempre com fundo branco
            "font": st["note_font"], "fontSize": st["note_font_size"],
            "h1": st["h1_size"], "h2": st["h2_size"], "h3": st["h3_size"],
            "calloutColors": colors, "calloutDefault": st["callout_text_color"],
        }

    def _init_editor(self):
        self.page.runJavaScript(
            f"initEditor({json.dumps(self._config())}, {json.dumps(self._markdown)})")

    def _on_loaded(self):
        self._ready = True
        if self._pending is not None:
            md, to_end = self._pending
            self._pending = None
            self.set_markdown(md, to_end)

    def insert_text(self, text):
        """Insere texto onde está o cursor do editor visual."""
        if self._ready:
            self.page.runJavaScript(f"vditor && vditor.insertValue({json.dumps(text)})")
            self.view.setFocus()

    def set_markdown(self, md, to_end=False):
        self._markdown = md
        if not self._ready:
            self._pending = (md, to_end)
            return
        self.page.runJavaScript(f"setNote({json.dumps(md)}, {json.dumps(bool(to_end))})")
