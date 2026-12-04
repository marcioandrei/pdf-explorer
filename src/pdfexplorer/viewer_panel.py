"""Painel B: visualizador de PDF. Nada é gravado dentro do PDF: as anotações ficam no banco."""
import math
import unicodedata
from collections import OrderedDict
from pathlib import Path

import pymupdf
from PySide6.QtPdf import QPdfDocument, QPdfPageRenderer
from PySide6.QtCore import QPoint, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtCore import QPointF
from PySide6.QtGui import (QAction, QActionGroup, QBrush, QColor, QIcon, QImage, QKeySequence, QPainter,
                           QPainterPath, QPen, QPixmap, QPolygonF, QShortcut)
from PySide6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QDialog, QDialogButtonBox,
                               QFileDialog, QFormLayout, QHBoxLayout, QInputDialog, QLabel,
                               QListWidget, QListWidgetItem, QMenu, QMessageBox, QProgressBar,
                               QProgressDialog, QRadioButton,
                               QScrollArea, QSlider, QSpinBox, QSplitter, QTabBar, QTabWidget, QToolBar, QToolButton,
                               QToolTip, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from .icons import color_dot, exit_icon, glyph_icon
from . import tts as speech

PX_PER_PT = 96 / 72   # zoom 100% = tamanho real na tela
GAP = 12
MODE_HAND, MODE_TEXT, MODE_AREA = "hand", "text", "area"
MODE_HIGHLIGHT, MODE_UNDERLINE, MODE_BOX, MODE_DRAW, MODE_STICKY = (
    "highlight", "underline", "box", "draw", "sticky")
TEXT_MODES = (MODE_TEXT, MODE_HIGHLIGHT, MODE_UNDERLINE)
RECT_MODES = (MODE_AREA, MODE_BOX)
KIND_NAMES = {"highlight": "Destaque", "underline": "Sublinhado", "box": "Área",
              "draw": "Desenho", "sticky": "Nota adesiva"}
STICKY = 18   # tamanho do ícone da nota adesiva, em pixels


class PageWidget(QWidget):
    def __init__(self, viewer, index, parent=None):
        # nasce já dentro do leitor: sem pai, cada página apareceria por um instante como janela solta
        super().__init__(parent)
        self.viewer, self.index = viewer, index
        self.drag_start = self.drag_rect = None
        self.text_anchor = None
        self.draw_points = None
        self.setMouseTracking(True)

    def sizeHint(self):
        return self.viewer.page_size(self.index)

    def paintEvent(self, _):
        v = self.viewer
        p = QPainter(self)
        pm = v.pixmap(self.index)
        p.fillRect(self.rect(), Qt.white)  # página sempre branca, qualquer que seja o tema
        if pm is not None:
            p.drawPixmap(self.rect(), pm)
        else:
            p.setPen(QColor(150, 150, 150))
            p.drawText(self.rect(), Qt.AlignCenter, f"Carregando página {self.index + 1}...")
        p.setPen(QPen(QColor(0, 0, 0, 60)))
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))
        p.setRenderHint(QPainter.Antialiasing)
        for a in v.page_annotations(self.index):
            v.paint_annotation(p, a)
        for pg, a, b in v.selection_ranges():
            if pg == self.index:
                color = QColor(v.active_color() if v.mode != MODE_TEXT else v.settings["callout_text_color"])
                color.setAlpha(90)
                for r in v.selection_rects(self.index, a, b):
                    p.fillRect(r, color)
        if v.tts_mark and v.tts_mark[0] == self.index:
            # trecho sendo lido em voz alta: frase em verde claro, palavra atual mais forte
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(76, 175, 80, 55))
            for r in v.selection_rects(self.index, v.tts_mark[1], v.tts_mark[2]):
                p.drawRoundedRect(r.adjusted(-1, -1, 1, 1), 2, 2)
            if v.tts_word and v.tts_word[0] == self.index:
                p.setBrush(QColor(255, 193, 7, 120))
                for r in v.selection_rects(self.index, v.tts_word[1], v.tts_word[2]):
                    p.drawRoundedRect(r.adjusted(-1, -1, 1, 1), 2, 2)
            p.setBrush(Qt.NoBrush)
        if self.drag_rect is not None:
            color = QColor(v.selection_color())
            p.setPen(QPen(color, 2, Qt.DashLine))
            fill = QColor(color); fill.setAlpha(40)
            p.fillRect(self.drag_rect, fill)
            p.drawRect(self.drag_rect)
        if self.draw_points:
            p.setPen(QPen(QColor(v.active_color()), v.settings["draw_width"] * v.zoom * PX_PER_PT / 1.333,
                          Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPolyline(QPolygonF([QPointF(pt) for pt in self.draw_points]))
        if v.flash and v.flash[0] == self.index:
            if v.flash_search:
                # palavras achadas pela busca: marca-texto amarelo, a primeira com contorno
                p.setPen(Qt.NoPen); p.setBrush(QColor(255, 214, 0, 110))
                for r in v.flash[1]:
                    p.drawRect(r.adjusted(3, 3, -3, -3))
                p.setPen(QPen(QColor("#ff5722"), 2)); p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(v.flash[1][0], 3, 3)
            else:
                p.setPen(QPen(QColor("#ff5722"), 3))
                p.setBrush(QColor(255, 87, 34, 40))
                for r in v.flash[1]:
                    p.drawRoundedRect(r, 4, 4)

    def mousePressEvent(self, e):
        pos = e.position().toPoint()
        v = self.viewer
        if e.button() == Qt.RightButton:
            v.annotation_menu(self.index, pos, self.mapToGlobal(pos))
            return
        if e.button() != Qt.LeftButton:
            return
        if v.mode in TEXT_MODES:
            self.text_anchor = (self.index, v.char_boundary_at(self.index, pos))
            v.set_text_selection(self.text_anchor, self.text_anchor)
            v.start_text_drag(self)
        elif v.mode in RECT_MODES:
            self.drag_start = pos
            self.drag_rect = QRect(self.drag_start, QSize())
        elif v.mode == MODE_DRAW:
            self.draw_points = [pos]
        elif v.mode == MODE_STICKY:
            v.add_sticky(self.index, pos)
        else:
            a = v.annotation_at(self.index, pos)
            if a and a["kind"] == "sticky":
                v.edit_comment(a)
                return
            v.start_pan(e)

    def mouseMoveEvent(self, e):
        pos = e.position().toPoint()
        v = self.viewer
        if self.text_anchor is not None:
            v.drag_text_to(self.mapToGlobal(pos))
        elif self.drag_start is not None:
            self.drag_rect = QRect(self.drag_start, pos).normalized() & self.rect()
            self.update()
        elif self.draw_points is not None:
            self.draw_points.append(pos)
            self.update()
        elif e.buttons() & Qt.LeftButton:
            v.pan(e)
        else:
            a = v.annotation_at(self.index, pos)
            tip = (a.get("comment") or "").strip() if a else ""
            if tip:
                QToolTip.showText(e.globalPosition().toPoint(), tip, self)
            else:
                QToolTip.hideText()

    def mouseReleaseEvent(self, e):
        v = self.viewer
        if self.text_anchor is not None:
            self.text_anchor = None
            v.stop_text_drag()
            v.text_selection_done()
        elif self.drag_start is not None:
            rect = self.drag_rect
            self.drag_start = self.drag_rect = None
            self.update()
            if rect and rect.width() > 4 and rect.height() > 4:
                v.selection_done(self.index, rect)
        elif self.draw_points is not None:
            pts, self.draw_points = self.draw_points, None
            if len(pts) > 1:
                v.add_drawing(self.index, pts)
            self.update()
        v.end_pan()

    def mouseDoubleClickEvent(self, e):
        if self.viewer.mode in TEXT_MODES:
            self.viewer.select_word(self.index, e.position().toPoint())


def _fold(text):
    """Minúsculas e sem acentos, letra por letra (para buscar 'acao' e achar 'Ação')."""
    return "".join(ch for ch in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(ch))


class ViewerPanel(QWidget):
    textCaptured = Signal(str, int, object)      # texto, página (1..n), local {pdf, page, rect}
    areaCaptured = Signal(object, int, object)   # pymupdf.Pixmap, página, local
    openRequested = Signal(str)              # caminho escolhido em "Abrir"
    closeRequested = Signal()
    modeChanged = Signal(str)
    annotationsToNote = Signal(str)          # "page" | "category"
    ocrDone = Signal(int)                    # id do PDF cujo OCR terminou (para reindexar a busca)

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.doc = None
        self.zoom = 1.0
        self.fit = settings["default_zoom_mode"]   # width | page | None
        self.mode = MODE_HAND
        self.cache = OrderedDict()
        self.pages = []
        self._pan_origin = None
        self._building = False
        self._pending_page = None
        self.text_selection = None   # (página1, início, página2, fim) em índices de caracteres; pode cruzar páginas
        self._drag_page = None       # página onde começou o arraste de seleção de texto
        self._drag_global = None
        self._autoscroll = QTimer(self, interval=40, timeout=self._autoscroll_tick)
        self.chars = {}              # página -> lista de caracteres (retângulo, letra, linha)
        self.qdoc = QPdfDocument(self)
        # A renderização roda em outra thread (pdfium) para a janela nunca congelar,
        # mesmo com PDFs escaneados pesados. O PyMuPDF fica só com texto e recortes.
        self.renderer = QPdfPageRenderer(self)
        self.renderer.setDocument(self.qdoc)
        self.renderer.setRenderMode(QPdfPageRenderer.RenderMode.MultiThreaded)
        self.renderer.pageRendered.connect(self._on_rendered)
        self.thumb_renderer = QPdfPageRenderer(self)
        self.thumb_renderer.setDocument(self.qdoc)
        self.thumb_renderer.setRenderMode(QPdfPageRenderer.RenderMode.MultiThreaded)
        self.thumb_renderer.pageRendered.connect(self._on_thumb_rendered)
        self.pending = {}            # requestId -> chave do cache
        self.pending_keys = set()
        self.thumbs_requested = False
        self.thumb_reqs = set()
        self.page_sizes = []
        self.db = None
        self.pdf_id = None
        self.annots = {}             # página -> anotações
        self.flash = None            # (página, QRect) destacado ao seguir um link da nota
        self._link_target = None
        self.flash_search = False    # destaque vindo da busca (amarelo) ou de um link (laranja)
        self._flash_timer = QTimer(self, singleShot=True, interval=1800, timeout=self._clear_flash)

        tb = QToolBar(); tb.setIconSize(QSize(18, 18))
        tb.addAction(glyph_icon("📂"), "Abrir PDF", self._open_dialog)
        self.close_act = tb.addAction(exit_icon(), "Fechar PDF (fecha também a nota)",
                                      self.closeRequested.emit)
        self.close_act.setEnabled(False)
        tb.addSeparator()
        self.side_act = tb.addAction(glyph_icon("☰"), "Miniaturas e sumário")
        self.side_act.setCheckable(True)
        self.side_act.toggled.connect(self._toggle_side)
        tb.addSeparator()
        tb.addAction(glyph_icon("▲"), "Página anterior", lambda: self.go_to(self.current_page() - 1))
        self.page_spin = QSpinBox(); self.page_spin.setMinimum(1); self.page_spin.setKeyboardTracking(False)
        self.page_spin.valueChanged.connect(lambda v: self.go_to(v - 1))
        tb.addWidget(self.page_spin)
        self.page_total = QLabel(" de 0 ")
        tb.addWidget(self.page_total)
        tb.addAction(glyph_icon("▼"), "Próxima página", lambda: self.go_to(self.current_page() + 1))
        tb.addSeparator()
        tb.addAction(glyph_icon("−"), "Diminuir zoom", lambda: self.set_zoom(self.zoom / 1.15))
        self.zoom_slider = QSlider(Qt.Horizontal); self.zoom_slider.setRange(25, 400)
        self.zoom_slider.setFixedWidth(110)
        self.zoom_slider.valueChanged.connect(lambda v: self.set_zoom(v / 100) if not self._building else None)
        tb.addWidget(self.zoom_slider)
        tb.addAction(glyph_icon("+"), "Aumentar zoom", lambda: self.set_zoom(self.zoom * 1.15))
        self.zoom_spin = QSpinBox(); self.zoom_spin.setRange(25, 400); self.zoom_spin.setSuffix("%")
        self.zoom_spin.setKeyboardTracking(False)
        self.zoom_spin.valueChanged.connect(lambda v: self.set_zoom(v / 100) if not self._building else None)
        tb.addWidget(self.zoom_spin)
        self.fit_combo = QComboBox()
        for label, key in (("Largura da página", "width"), ("Página inteira", "page"), ("50%", 0.5),
                           ("75%", 0.75), ("100%", 1.0), ("125%", 1.25), ("150%", 1.5), ("200%", 2.0)):
            self.fit_combo.addItem(label, key)
        self.fit_combo.activated.connect(self._fit_chosen)
        tb.addWidget(self.fit_combo)

        # Segunda linha: ferramentas
        tb2 = QToolBar(); tb2.setIconSize(QSize(18, 18))
        group = QActionGroup(self)
        self.mode_actions = {}
        tools = ((MODE_HAND, "✋", "Navegar (arrastar a página)"),
                 None,
                 (MODE_TEXT, "Ɪ", "Copiar texto para a nota (seleção letra por letra)"),
                 (MODE_AREA, "⬚", "Copiar área para a nota (vira imagem .jpg)"),
                 None,
                 "categoria",
                 (MODE_HIGHLIGHT, "🖍", "Destacar texto"),
                 (MODE_UNDERLINE, "U̲", "Sublinhar texto"),
                 (MODE_BOX, "▭", "Marcar área (contorno)"),
                 (MODE_DRAW, "✎", "Desenhar à mão livre"),
                 (MODE_STICKY, "🗒", "Nota adesiva (clique onde quer colar)"))
        for t in tools:
            if t is None:
                tb2.addSeparator(); continue
            if t == "categoria":
                self.cat_combo = QComboBox()
                self.cat_combo.setToolTip("Categoria e cor das próximas anotações (edite nas configurações)")
                self.cat_combo.setMinimumWidth(120)
                tb2.addWidget(self.cat_combo)
                continue
            mode, glyph, tip = t
            a = tb2.addAction(glyph_icon(glyph), tip)
            a.setCheckable(True)
            a.triggered.connect(lambda _=False, m=mode: self.set_mode(m))
            group.addAction(a)
            self.mode_actions[mode] = a
        self.mode_actions[MODE_HAND].setChecked(True)
        tb2.addSeparator()
        self.extract_act = tb2.addAction(glyph_icon("🖼"), "Extrair imagens do PDF para uma pasta",
                                         self.extract_images)
        self.extract_act.setEnabled(False)
        self.ocr_act = tb2.addAction(glyph_icon("OCR"), "OCR: reconhecer o texto de páginas escaneadas",
                                     self.start_ocr)
        self.ocr_act.setEnabled(False)
        self.ocr_progress = QProgressBar(); self.ocr_progress.setMaximumWidth(140)
        self.ocr_progress.setFormat("OCR %v/%m"); self.ocr_progress.setVisible(False)
        self.ocr_progress_act = tb2.addWidget(self.ocr_progress)
        self.ocr_progress_act.setVisible(False)
        self.ocr_cancel = tb2.addAction(glyph_icon("■"), "Parar o OCR", self.cancel_ocr)
        self.ocr_cancel.setVisible(False)
        self.ocr_job = None
        self._build_tts_tools(tb2)
        self.ocr = {}                # página -> caracteres reconhecidos pelo OCR
        self.refresh_categories()

        # Área das páginas
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setAlignment(Qt.AlignHCenter)
        self.container = QWidget()
        self.vbox = QVBoxLayout(self.container)
        self.vbox.setSpacing(GAP)
        self.vbox.setContentsMargins(GAP, GAP, GAP, GAP)
        self.vbox.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self.scroll.setWidget(self.container)
        self.scroll.verticalScrollBar().valueChanged.connect(self._on_scroll)
        self.scroll.viewport().installEventFilter(self)
        self.placeholder = QLabel("Selecione um PDF no painel A ou clique em Abrir.")
        self.placeholder.setAlignment(Qt.AlignCenter)
        self.vbox.addWidget(self.placeholder)

        # Barra lateral
        self.side = QTabWidget()
        self.thumbs = QListWidget(); self.thumbs.setViewMode(QListWidget.IconMode)
        self.thumbs.setIconSize(QSize(110, 150)); self.thumbs.setFlow(QListWidget.TopToBottom)
        self.thumbs.setMovement(QListWidget.Static); self.thumbs.setWrapping(False)
        self.thumbs.setResizeMode(QListWidget.Adjust)
        self.thumbs.currentRowChanged.connect(lambda r: self.go_to(r) if r >= 0 and not self._building else None)
        self.toc = QTreeWidget(); self.toc.setHeaderHidden(True)
        self.toc.itemClicked.connect(lambda it: self.go_to(it.data(0, Qt.UserRole)))
        self.side.addTab(self.thumbs, "Miniaturas")
        self.side.addTab(self.toc, "Sumário")
        aw = QWidget(); al = QVBoxLayout(aw); al.setContentsMargins(0, 0, 0, 0); al.setSpacing(2)
        self.annot_filter = QComboBox()
        self.annot_filter.currentIndexChanged.connect(lambda _: self.refresh_annotation_list())
        self.annot_list = QTreeWidget(); self.annot_list.setHeaderLabels(["Pág.", "Anotação"])
        self.annot_list.setRootIsDecorated(False)
        self.annot_list.setColumnWidth(0, 44)
        self.annot_list.itemClicked.connect(self._annot_item_clicked)
        send = QToolButton()
        send.setText("Enviar para a nota")
        send.setToolTip("Coloca na nota todas as anotações deste PDF (as da categoria escolhida acima), com links")
        send.setPopupMode(QToolButton.InstantPopup)
        send_menu = QMenu(send)
        send_menu.addAction("Agrupadas por página", lambda: self.annotationsToNote.emit("page"))
        send_menu.addAction("Agrupadas por categoria", lambda: self.annotationsToNote.emit("category"))
        send.setMenu(send_menu)
        al.addWidget(self.annot_filter); al.addWidget(self.annot_list); al.addWidget(send)
        self.side.addTab(aw, "Anotações")
        self.refresh_categories()
        self.side.setVisible(False)

        split = QSplitter(Qt.Horizontal)
        split.addWidget(self.side); split.addWidget(self.scroll)
        split.setStretchFactor(1, 1); split.setSizes([160, 700])

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(0)
        lay.addWidget(tb)
        lay.addWidget(tb2)
        # Abas dos PDFs abertos (a troca de aba é tratada pela janela principal)
        self.tabbar = QTabBar()
        self.tabbar.setTabsClosable(True)
        self.tabbar.setMovable(True)
        self.tabbar.setDocumentMode(True)
        self.tabbar.setExpanding(False)
        self.tabbar.setElideMode(Qt.ElideRight)
        self.tabbar.setUsesScrollButtons(True)
        self.tabbar.setVisible(False)
        lay.addWidget(self.tabbar)
        lay.addWidget(split)
        self._update_zoom_widgets()

    # ---------- documento ----------
    def load(self, path):
        self.close_doc()
        self.doc = pymupdf.open(str(path))
        self.qdoc.load(str(path))
        n = self.doc.page_count
        self.page_sizes = []
        for i in range(n):
            sz = self.qdoc.pagePointSize(i)
            self.page_sizes.append((sz.width(), sz.height()) if sz.width() > 0 else
                                   (self.doc[i].rect.width, self.doc[i].rect.height))
        self.placeholder.hide()
        self.close_act.setEnabled(True)
        self.extract_act.setEnabled(True)
        self.ocr_act.setEnabled(self.ocr_job is None)
        self.tts_read_act.setEnabled(True)
        self._building = True
        self.pages = [PageWidget(self, i, self.container) for i in range(self.doc.page_count)]
        for w in self.pages:
            self.vbox.addWidget(w)
        self.page_spin.setMaximum(max(1, self.doc.page_count))
        self.page_total.setText(f" de {self.doc.page_count} ")
        self._building = False
        self._pending_page = 0
        self.fit = self.settings["default_zoom_mode"]
        if self.fit == "100":
            self.fit, self.zoom = None, 1.0
        QTimer.singleShot(0, self._apply_fit)
        self._build_sidebar()

    def close_doc(self):
        self.stop_reading()
        for w in self.pages:
            w.hide(); self.vbox.removeWidget(w); w.deleteLater()
        self.pages = []
        self.cache.clear()
        self.pending.clear(); self.pending_keys.clear()
        self.chars.clear(); self.text_selection = None
        self.thumbs.clear(); self.toc.clear(); self.thumbs_requested = False
        self.thumb_reqs.clear()
        if self.doc:
            self.doc.close()
        self.qdoc.close()
        self.doc = None
        self.page_sizes = []
        self.close_act.setEnabled(False)
        self.extract_act.setEnabled(False)
        self.ocr_act.setEnabled(False)
        self.tts_read_act.setEnabled(False)
        self.ocr = {}
        self.pdf_id = None
        self.annots = {}
        self.annot_list.clear()
        self.placeholder.show()
        self.page_total.setText(" de 0 ")

    def view_state(self):
        """Página e zoom atuais, para voltar ao mesmo ponto ao trocar de aba."""
        return {"page": self.current_page(), "fit": self.fit, "zoom": self.zoom} if self.doc else None

    def restore_view(self, state):
        if not state or not self.doc:
            return
        self.fit = state.get("fit")
        self.zoom = state.get("zoom") or self.zoom
        self._pending_page = max(0, min(self.doc.page_count - 1, int(state.get("page") or 0)))

    def _open_dialog(self):
        path, _ = QFileDialog.getOpenFileName(self, "Abrir PDF", "", "PDF (*.pdf)")
        if path:
            self.openRequested.emit(path)

    # ---------- renderização ----------
    def page_size(self, i):
        w, h = self.page_sizes[i]
        s = self.zoom * PX_PER_PT
        return QSize(int(w * s), int(h * s))

    def _zoom_key(self):
        return round(self.zoom, 3)

    def pixmap(self, i):
        """Devolve a imagem da página. Se ainda não existe, pede à thread de renderização
        e, enquanto isso, devolve a mesma página em outro zoom (fica borrada por um instante)."""
        key = (i, self._zoom_key())
        if key in self.cache:
            self.cache.move_to_end(key)
            return self.cache[key]
        if not self.doc:
            return None
        if key not in self.pending_keys:
            dpr = self.devicePixelRatioF()
            size = self.page_size(i)
            req = self.renderer.requestPage(i, QSize(int(size.width() * dpr), int(size.height() * dpr)))
            self.pending[req] = key
            self.pending_keys.add(key)
        for (pi, _z), pm in reversed(self.cache.items()):
            if pi == i:
                return pm
        return None

    def _on_rendered(self, page, _size, image, _opts, req):
        key = self.pending.pop(req, None)
        if key is None:
            return
        self.pending_keys.discard(key)
        pm = QPixmap.fromImage(image)
        pm.setDevicePixelRatio(self.devicePixelRatioF())
        self.cache[key] = pm
        while len(self.cache) > 30:
            self.cache.popitem(last=False)
        if key[1] == self._zoom_key() and page < len(self.pages):
            self.pages[page].update()

    def _relayout(self):
        for w in self.pages:
            w.setFixedSize(self.page_size(w.index))

    # ---------- zoom ----------
    def set_zoom(self, z, keep_fit=False):
        if not self.doc:
            return
        z = max(0.25, min(4.0, z))
        if not keep_fit:
            self.fit = None
        if abs(z - self.zoom) < 0.002 and self.pages and self.pages[0].width() == self.page_size(0).width():
            if self._pending_page is not None:
                page = self._pending_page
                QTimer.singleShot(0, lambda: self._after_zoom(page))
            self._update_zoom_widgets()
            return
        # _pending_page só é limpo quando go_to chega à página: vários ajustes de zoom seguidos
        # (abrir o documento, a barra de rolagem aparecer) não perdem a página de destino
        page = self._pending_page if self._pending_page is not None else self.current_page()
        self._pending_page = page
        self.zoom = z
        self._relayout()
        self._update_zoom_widgets()
        QTimer.singleShot(0, lambda: self._after_zoom(page))

    def _after_zoom(self, page):
        # se acabamos de seguir um link da nota, o zoom não pode tirar o trecho da tela
        if self._link_target and self._flash_timer.isActive():
            self._pending_page = None
            self.go_to_rect(*self._link_target, _repeat=False)
        else:
            self.go_to(page)

    def _fit_chosen(self, idx):
        key = self.fit_combo.itemData(idx)
        if key in ("width", "page"):
            self.fit = key
            self._apply_fit()
        else:
            self.set_zoom(float(key))

    def _apply_fit(self):
        if not self.doc or not self.fit:
            if self.doc:
                self.set_zoom(self.zoom)
            return
        pw, ph = self.page_sizes[self._pending_page or self.current_page()]
        vw = self.scroll.viewport().width() - 2 * GAP - 4
        vh = self.scroll.viewport().height() - 2 * GAP
        zw = vw / (pw * PX_PER_PT)
        z = zw if self.fit == "width" else min(zw, vh / (ph * PX_PER_PT))
        self.set_zoom(z, keep_fit=True)

    def _update_zoom_widgets(self):
        self._building = True
        self.zoom_slider.setValue(int(self.zoom * 100))
        self.zoom_spin.setValue(int(round(self.zoom * 100)))
        idx = self.fit_combo.findData(self.fit) if self.fit else -1
        if idx < 0:
            idx = self.fit_combo.findData(round(self.zoom, 2))
        if idx >= 0:
            self.fit_combo.setCurrentIndex(idx)
        else:
            self.fit_combo.setCurrentIndex(-1)
            self.fit_combo.setEditText(f"{int(self.zoom * 100)}%")
        self._building = False

    def eventFilter(self, obj, e):
        if obj is self.scroll.viewport():
            if e.type() == e.Type.Resize and self.fit and self.doc:
                QTimer.singleShot(0, self._apply_fit)
            elif e.type() == e.Type.Wheel and e.modifiers() & Qt.ControlModifier:
                self.set_zoom(self.zoom * (1.1 if e.angleDelta().y() > 0 else 1 / 1.1))
                return True
        return super().eventFilter(obj, e)

    # ---------- navegação ----------
    def current_page(self):
        if not self.pages:
            return 0
        y = self.scroll.verticalScrollBar().value() + self.scroll.viewport().height() // 3
        for w in self.pages:
            if w.y() + w.height() + GAP // 2 >= y:
                return w.index
        return len(self.pages) - 1

    def go_to(self, i, _tries=0):
        if not self.pages:
            return
        i = max(0, min(len(self.pages) - 1, int(i)))
        self.vbox.activate()
        bar = self.scroll.verticalScrollBar()
        y = self.pages[i].y() - GAP // 2
        if y > bar.maximum() and _tries < 10:
            # a área de rolagem ainda não cresceu (documento recém-aberto): tenta de novo em seguida
            self._pending_page = i
            QTimer.singleShot(30, lambda: self.go_to(i, _tries + 1) if self._pending_page == i else None)
            return
        self._pending_page = None
        bar.setValue(y)
        self._on_scroll()

    def _on_scroll(self, *_):
        if not self.pages or self._building:
            return
        cur = self.current_page()
        self._building = True
        self.page_spin.setValue(cur + 1)
        if self.thumbs.count() > cur:
            self.thumbs.setCurrentRow(cur)
        self._building = False

    def start_pan(self, e):
        if e.button() == Qt.LeftButton:
            self._pan_origin = (e.globalPosition().toPoint(), self.scroll.horizontalScrollBar().value(),
                                self.scroll.verticalScrollBar().value())
            self.scroll.viewport().setCursor(Qt.ClosedHandCursor)

    def pan(self, e):
        if self._pan_origin:
            origin, h, v = self._pan_origin
            d = e.globalPosition().toPoint() - origin
            self.scroll.horizontalScrollBar().setValue(h - d.x())
            self.scroll.verticalScrollBar().setValue(v - d.y())

    def end_pan(self):
        self._pan_origin = None
        self._apply_cursor()

    # ---------- seleção ----------
    def set_mode(self, mode):
        self.mode = mode
        self.mode_actions[mode].setChecked(True)
        self._apply_cursor()
        self.modeChanged.emit(mode)

    def _apply_cursor(self):
        cursor = {MODE_HAND: Qt.OpenHandCursor, MODE_TEXT: Qt.IBeamCursor, MODE_HIGHLIGHT: Qt.IBeamCursor,
                  MODE_UNDERLINE: Qt.IBeamCursor, MODE_STICKY: Qt.PointingHandCursor}.get(self.mode, Qt.CrossCursor)
        self.scroll.viewport().setCursor(cursor)
        for w in self.pages:
            w.setCursor(cursor)

    def selection_color(self):
        if self.mode == MODE_BOX:
            return self.active_color()
        key = "callout_text_color" if self.mode == MODE_TEXT else "callout_area_color"
        return self.settings[key]

    def page_chars(self, i):
        """Lista de caracteres da página em ordem de leitura: (x0, y0, x1, y1, letra, linha).

        Se a página não tem texto próprio (escaneada), usa o texto do OCR, quando houver."""
        if i not in self.chars and not self.doc[i].get_text("text").strip() and i in self.ocr:
            self.chars[i] = [tuple(c) for c in self.ocr[i]]
        if i not in self.chars:
            out, line_id = [], 0
            raw = self.doc[i].get_text("rawdict", sort=True)
            for block in raw.get("blocks", []):
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        for ch in span.get("chars", []):
                            x0, y0, x1, y1 = ch["bbox"]
                            out.append((x0, y0, x1, y1, ch["c"], line_id))
                    line_id += 1
            self.chars[i] = out
        return self.chars[i]

    def char_boundary_at(self, i, pos: QPoint):
        """Posição entre letras mais próxima do ponto do mouse (como num editor de texto)."""
        chars = self.page_chars(i)
        if not chars:
            return 0
        s = self.zoom * PX_PER_PT
        x, y = pos.x() / s, pos.y() / s
        best, best_d = 0, None
        for n, (x0, y0, x1, y1, _c, _l) in enumerate(chars):
            dx = 0 if x0 <= x <= x1 else min(abs(x - x0), abs(x - x1))
            dy = 0 if y0 <= y <= y1 else min(abs(y - y0), abs(y - y1))
            d = dy * 4 + dx
            if best_d is None or d < best_d:
                best, best_d = n, d
                if d == 0:
                    break
        x0, _, x1, _, _, _ = chars[best]
        return best + 1 if x > (x0 + x1) / 2 else best

    def set_text_selection(self, start, end):
        """start/end = (página, índice entre letras). A seleção pode começar e terminar em páginas diferentes."""
        old = self.text_selection
        a, b = sorted([tuple(start), tuple(end)])
        self.text_selection = (a[0], a[1], b[0], b[1])
        touched = set(range(a[0], b[0] + 1))
        if old:
            touched |= set(range(old[0], old[2] + 1))
        for p in touched:
            if p < len(self.pages):
                self.pages[p].update()

    def selection_ranges(self):
        """[(página, início, fim)] de cada página tocada pela seleção."""
        if not self.text_selection:
            return []
        p0, a, p1, b = self.text_selection
        if p0 == p1:
            return [(p0, a, b)] if b > a else []
        out = [(p0, a, len(self.page_chars(p0)))]
        out += [(p, 0, len(self.page_chars(p))) for p in range(p0 + 1, p1)]
        out.append((p1, 0, b))
        return [r for r in out if r[2] > r[1]]

    # arraste de seleção que passa de uma página para outra (com rolagem automática)
    def start_text_drag(self, widget):
        self._drag_page = widget.index
        self._drag_global = None

    def drag_text_to(self, global_pos):
        self._drag_global = global_pos
        anchor = self.pages[self._drag_page].text_anchor if self._drag_page is not None else None
        if anchor is None:
            return
        vp = self.scroll.viewport()
        y = vp.mapFromGlobal(global_pos).y()
        if y < 0 or y > vp.height():
            if not self._autoscroll.isActive():
                self._autoscroll.start()
        else:
            self._autoscroll.stop()
        self.set_text_selection(anchor, self._boundary_at_global(global_pos))

    def _autoscroll_tick(self):
        if self._drag_global is None:
            self._autoscroll.stop()
            return
        vp = self.scroll.viewport()
        y = vp.mapFromGlobal(self._drag_global).y()
        bar = self.scroll.verticalScrollBar()
        if y < 0:
            bar.setValue(bar.value() - min(60, 8 + (-y) // 2))
        elif y > vp.height():
            bar.setValue(bar.value() + min(60, 8 + (y - vp.height()) // 2))
        else:
            self._autoscroll.stop()
        self.drag_text_to(self._drag_global)

    def stop_text_drag(self):
        self._autoscroll.stop()
        self._drag_page = self._drag_global = None

    def _boundary_at_global(self, global_pos):
        """Página e posição entre letras sob o mouse, mesmo fora da página onde o arraste começou."""
        cy = self.container.mapFromGlobal(global_pos).y()
        target = self.pages[-1]
        for w in self.pages:
            if cy < w.y() + w.height() + GAP // 2:
                target = w
                break
        local = target.mapFromGlobal(global_pos)
        if local.y() < 0:
            return (target.index, 0)
        if local.y() > target.height():
            return (target.index, len(self.page_chars(target.index)))
        return (target.index, self.char_boundary_at(target.index, local))

    def select_word(self, i, pos):
        chars = self.page_chars(i)
        if not chars:
            return
        n = min(self.char_boundary_at(i, pos), len(chars) - 1)
        a = b = n
        while a > 0 and not chars[a - 1][4].isspace() and chars[a - 1][5] == chars[n][5]:
            a -= 1
        while b < len(chars) and not chars[b][4].isspace() and chars[b][5] == chars[n][5]:
            b += 1
        self.set_text_selection((i, a), (i, b))
        self.text_selection_done()

    def selection_rects(self, i, a, b):
        """Um retângulo por linha selecionada, em pixels da tela."""
        s = self.zoom * PX_PER_PT
        return [QRect(int(r[0] * s), int(r[1] * s), int((r[2] - r[0]) * s) + 1, int((r[3] - r[1]) * s) + 1)
                for r in self.selection_pdf_rects(i, a, b)]

    def selection_pdf_rects(self, i, a, b):
        """Um retângulo por linha selecionada, em pontos do PDF."""
        rects, cur = [], None
        for x0, y0, x1, y1, _c, line in self.page_chars(i)[a:b]:
            if cur and cur[4] == line:
                cur = [min(cur[0], x0), min(cur[1], y0), max(cur[2], x1), max(cur[3], y1), line]
            else:
                if cur:
                    rects.append(cur)
                cur = [x0, y0, x1, y1, line]
        if cur:
            rects.append(cur)
        return [[round(x, 1) for x in r[:4]] for r in rects]

    def page_text(self, i, a, b):
        lines, last = [], None
        for *_r, c, line in self.page_chars(i)[a:b]:
            if line != last:
                lines.append("")
                last = line
            lines[-1] += c
        out = ""
        for line in (l.strip() for l in lines):
            if not line:
                continue
            if out.endswith("-") and line[:1].islower():
                out = out[:-1] + line
            else:
                out = f"{out} {line}" if out else line
        return out

    def selected_text(self):
        out = ""
        for i, a, b in self.selection_ranges():
            t = self.page_text(i, a, b)
            if not t:
                continue
            if out.endswith("-") and t[:1].islower():
                out = out[:-1] + t
            else:
                out = f"{out} {t}" if out else t
        return out

    def text_selection_done(self):
        text = self.selected_text()
        ranges = self.selection_ranges()
        if not text.strip() or not ranges:
            return
        QApplication.clipboard().setText(text)
        i, a, b = ranges[0]
        if self.mode == MODE_TEXT:
            # o link do callout aponta para o começo do trecho
            self.textCaptured.emit(text, i + 1, self._loc(i, _union(self.selection_pdf_rects(i, a, b))))
        elif self.mode in (MODE_HIGHLIGHT, MODE_UNDERLINE):
            for i, a, b in ranges:
                rects = self.selection_pdf_rects(i, a, b)
                if rects:
                    self._add_annotation(i, self.mode, rects, text=self.page_text(i, a, b))
            touched = [r[0] for r in ranges]
            self.text_selection = None
            for p in touched:
                self.pages[p].update()

    def selection_done(self, index, rect: QRect):
        s = self.zoom * PX_PER_PT
        clip = pymupdf.Rect(rect.left() / s, rect.top() / s, rect.right() / s, rect.bottom() / s)
        page = self.doc[index]
        r = [round(clip.x0, 1), round(clip.y0, 1), round(clip.x1, 1), round(clip.y1, 1)]
        if self.mode == MODE_AREA:
            self.capture_area(index, r)
        elif self.mode == MODE_BOX:
            text = page.get_text("text", clip=clip).strip()
            self._add_annotation(index, MODE_BOX, [r], text=text)

    def capture_area(self, index, r):
        clip = pymupdf.Rect(*r)
        pix = self.doc[index].get_pixmap(matrix=pymupdf.Matrix(3, 3), clip=clip, alpha=False)
        img = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format_RGB888).copy()
        QApplication.clipboard().setImage(img)
        self.areaCaptured.emit(pix, index + 1, self._loc(index, r))

    def _loc(self, index, rect):
        return {"pdf": self.pdf_id, "page": index + 1, "rect": rect}

    # ---------- barra lateral ----------
    def _build_sidebar(self):
        stack = [self.toc.invisibleRootItem()]
        for lvl, title, page in self.doc.get_toc(simple=True):
            while len(stack) > lvl:
                stack.pop()
            it = QTreeWidgetItem([title])
            it.setData(0, Qt.UserRole, max(0, page - 1))
            stack[-1].addChild(it)
            stack.append(it)
        self.toc.expandToDepth(0)
        if self.toc.topLevelItemCount() == 0:
            QTreeWidgetItem(self.toc, ["(Este PDF não tem sumário)"])
        for i in range(self.doc.page_count):
            it = QListWidgetItem(str(i + 1))
            it.setTextAlignment(Qt.AlignHCenter)
            self.thumbs.addItem(it)
        if self.side.isVisible():
            self._request_thumbs()

    def _toggle_side(self, on):
        self.side.setVisible(on)
        if on:
            self._request_thumbs()

    def _request_thumbs(self):
        """Miniaturas só são geradas quando a barra lateral é aberta, em outra thread."""
        if self.thumbs_requested or not self.doc:
            return
        self.thumbs_requested = True
        for i, (w, h) in enumerate(self.page_sizes):
            self.thumb_reqs.add(self.thumb_renderer.requestPage(i, QSize(max(1, int(150 * w / h)), 150)))

    def _on_thumb_rendered(self, page, _size, image, _opts, req):
        if req in self.thumb_reqs and page < self.thumbs.count():
            self.thumb_reqs.discard(req)
            pm = QPixmap(image.size()); pm.fill(Qt.white)
            tp = QPainter(pm); tp.drawImage(0, 0, image); tp.end()
            self.thumbs.item(page).setIcon(QIcon(pm))

    # ---------- anotações ----------
    def set_context(self, db, pdf_id):
        """Liga o leitor ao PDF do catálogo (para guardar as anotações no banco)."""
        self.db, self.pdf_id = db, pdf_id
        self.annots = {}
        self.ocr = db.ocr_pages(pdf_id) if db and pdf_id else {}
        if db and pdf_id:
            for a in db.annotations(pdf_id):
                self.annots.setdefault(a["page"], []).append(a)
        self.refresh_annotation_list()
        for w in self.pages:
            w.update()

    def page_annotations(self, i):
        return self.annots.get(i, [])

    def refresh_categories(self):
        current = self.cat_combo.currentText()
        self.cat_combo.blockSignals(True)
        self.cat_combo.clear()
        for c in self.settings["annot_categories"]:
            self.cat_combo.addItem(color_dot(c["color"]), c["name"], c["color"])
        idx = self.cat_combo.findText(current)
        self.cat_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.cat_combo.blockSignals(False)
        if hasattr(self, "annot_filter"):
            cur = self.annot_filter.currentText()
            self.annot_filter.blockSignals(True)
            self.annot_filter.clear()
            self.annot_filter.addItem("Todas as categorias", None)
            for c in self.settings["annot_categories"]:
                self.annot_filter.addItem(color_dot(c["color"]), c["name"], c["name"])
            i = self.annot_filter.findText(cur)
            self.annot_filter.setCurrentIndex(max(0, i))
            self.annot_filter.blockSignals(False)
            self.refresh_annotation_list()

    def active_color(self):
        return self.cat_combo.currentData() or "#f1c40f"

    def _add_annotation(self, page, kind, geometry, text="", comment=""):
        if not (self.db and self.pdf_id):
            QMessageBox.information(self, "Anotações",
                                    "Este PDF não está catalogado. Adicione-o à biblioteca para anotar.")
            return None
        aid = self.db.add_annotation(self.pdf_id, page, kind, geometry, self.active_color(),
                                     self.cat_combo.currentText(), text, comment)
        self.set_context(self.db, self.pdf_id)
        return aid

    def add_drawing(self, page, pts):
        s = self.zoom * PX_PER_PT
        self._add_annotation(page, MODE_DRAW, [[round(p.x() / s, 1), round(p.y() / s, 1)] for p in pts])

    def add_sticky(self, page, pos):
        text, ok = QInputDialog.getMultiLineText(self, "Nota adesiva", "Texto da nota:")
        if ok and text.strip():
            s = self.zoom * PX_PER_PT
            self._add_annotation(page, MODE_STICKY, [round(pos.x() / s, 1), round(pos.y() / s, 1)],
                                 comment=text.strip())

    def _screen_rects(self, a):
        s = self.zoom * PX_PER_PT
        g = a["geometry"]
        if a["kind"] == "sticky":
            return [QRect(int(g[0] * s) - STICKY // 2, int(g[1] * s) - STICKY // 2, STICKY, STICKY)]
        if a["kind"] == "draw":
            xs, ys = [p[0] for p in g], [p[1] for p in g]
            return [QRect(int(min(xs) * s), int(min(ys) * s), int((max(xs) - min(xs)) * s) + 1,
                          int((max(ys) - min(ys)) * s) + 1)]
        return [QRect(int(r[0] * s), int(r[1] * s), int((r[2] - r[0]) * s) + 1, int((r[3] - r[1]) * s) + 1)
                for r in g]

    def paint_annotation(self, p: QPainter, a):
        color = QColor(a["color"])
        s = self.zoom * PX_PER_PT
        kind = a["kind"]
        if kind == "highlight":
            fill = QColor(color); fill.setAlpha(int(255 * self.settings["highlight_opacity"] / 100))
            p.setCompositionMode(QPainter.CompositionMode_Multiply)
            for r in self._screen_rects(a):
                p.fillRect(r, fill)
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        elif kind == "underline":
            p.setPen(QPen(color, max(1.5, 1.2 * self.zoom)))
            for r in self._screen_rects(a):
                p.drawLine(r.bottomLeft(), r.bottomRight())
        elif kind == "box":
            p.setPen(QPen(color, 2))
            p.setBrush(Qt.NoBrush)
            for r in self._screen_rects(a):
                p.drawRect(r)
        elif kind == "draw":
            p.setPen(QPen(color, self.settings["draw_width"] * s / 1.333, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPolyline(QPolygonF([QPointF(x * s, y * s) for x, y in a["geometry"]]))
        elif kind == "sticky":
            r = self._screen_rects(a)[0]
            path = QPainterPath()
            path.moveTo(r.left(), r.top()); path.lineTo(r.right() - 5, r.top())
            path.lineTo(r.right(), r.top() + 5); path.lineTo(r.right(), r.bottom())
            path.lineTo(r.left(), r.bottom()); path.closeSubpath()
            p.setPen(QPen(color.darker(160), 1))
            p.setBrush(color)
            p.drawPath(path)
            p.setPen(QPen(color.darker(200), 1))
            for k in (5, 9, 13):
                p.drawLine(r.left() + 3, r.top() + k, r.right() - 4, r.top() + k)
        if a.get("comment") and kind != "sticky":
            r = self._screen_rects(a)[0]
            p.setPen(Qt.NoPen); p.setBrush(color.darker(130))
            p.drawEllipse(QPointF(r.right() + 4, r.top()), 4, 4)

    def annotation_at(self, page, pos: QPoint):
        s = self.zoom * PX_PER_PT
        for a in reversed(self.page_annotations(page)):
            if a["kind"] == "draw":
                if any(math.hypot(x * s - pos.x(), y * s - pos.y()) < 7 for x, y in a["geometry"]):
                    return a
                continue
            for r in self._screen_rects(a):
                if r.adjusted(-3, -3, 3, 3).contains(pos):
                    return a
        return None

    def annotation_menu(self, page, pos, global_pos):
        a = self.annotation_at(page, pos)
        if not a:
            m = QMenu(self)
            self._add_read_actions(m, page, pos)
            m.exec(global_pos)
            return
        m = QMenu(self)
        title = m.addAction(KIND_NAMES.get(a["kind"], "Anotação") + (f" · {a['category']}" if a["category"] else ""))
        title.setEnabled(False)
        m.addSeparator()
        m.addAction("Enviar para a nota", lambda: self.send_to_note(a))
        if a["text"]:
            m.addAction("Copiar texto", lambda: QApplication.clipboard().setText(a["text"]))
            m.addAction(glyph_icon("🔊"), "Ler em voz alta", lambda: self.read_annotation(a))
        m.addAction("Editar comentário..." if a["kind"] != "sticky" else "Editar nota adesiva...",
                    lambda: self.edit_comment(a))
        cat = m.addMenu("Categoria")
        for c in self.settings["annot_categories"]:
            act = cat.addAction(color_dot(c["color"]), c["name"],
                                lambda c=c: self._update(a, category=c["name"], color=c["color"]))
            act.setCheckable(True); act.setChecked(c["name"] == a["category"])
        m.addSeparator()
        m.addAction("Excluir anotação", lambda: self._delete(a))
        m.exec(global_pos)

    def edit_comment(self, a):
        label = "Texto da nota:" if a["kind"] == "sticky" else "Comentário:"
        text, ok = QInputDialog.getMultiLineText(self, KIND_NAMES.get(a["kind"], "Anotação"), label,
                                                 a.get("comment") or "")
        if ok:
            if a["kind"] == "sticky" and not text.strip():
                return self._delete(a)
            self._update(a, comment=text.strip())

    def _update(self, a, **fields):
        self.db.update_annotation(a["id"], **fields)
        self.set_context(self.db, self.pdf_id)

    def _delete(self, a):
        self.db.delete_annotation(a["id"])
        self.set_context(self.db, self.pdf_id)

    def _annot_bounds(self, a):
        g = a["geometry"]
        if a["kind"] == "sticky":
            return [g[0] - 6, g[1] - 6, g[0] + 6, g[1] + 6]
        if a["kind"] == "draw":
            xs, ys = [p[0] for p in g], [p[1] for p in g]
            return [min(xs), min(ys), max(xs), max(ys)]
        return _union(g)

    def send_to_note(self, a):
        page, rect = a["page"], self._annot_bounds(a)
        if a["kind"] in ("highlight", "underline") and a["text"]:
            text = a["text"] + (f"\n\n{a['comment']}" if a.get("comment") else "")
            self.textCaptured.emit(text, page + 1, self._loc(page, rect))
        elif a["kind"] == "sticky":
            self.textCaptured.emit(a["comment"], page + 1, self._loc(page, rect))
        else:
            self.capture_area(page, rect)

    def refresh_annotation_list(self):
        if not hasattr(self, "annot_list"):
            return
        self.annot_list.clear()
        cat = self.annot_filter.currentData()
        for page in sorted(self.annots):
            for a in self.annots[page]:
                if cat and a["category"] != cat:
                    continue
                label = (a["text"] or a["comment"] or "").replace("\n", " ").strip()
                label = f"{KIND_NAMES[a['kind']]}: {label[:120]}" if label else KIND_NAMES[a["kind"]]
                it = QTreeWidgetItem([str(page + 1), label])
                it.setIcon(1, color_dot(a["color"]))
                it.setToolTip(1, (a["text"] or a["comment"] or "")[:600])
                it.setData(0, Qt.UserRole, a["id"])
                self.annot_list.addTopLevelItem(it)

    def _annot_item_clicked(self, item):
        aid = item.data(0, Qt.UserRole)
        for page, items in self.annots.items():
            for a in items:
                if a["id"] == aid:
                    self.go_to_rect(page, self._annot_bounds(a))
                    return

    # ---------- ir para um trecho (links da nota) ----------
    def go_to_rect(self, page, rect=None, extra=None, _repeat=True, duration=1800):
        """Rola até o retângulo (em pontos do PDF) e o destaca; extra = outros retângulos a destacar."""
        if not self.pages or not (0 <= page < len(self.pages)):
            return
        if _repeat:
            self._flash_timer.setInterval(duration)
            self.flash_search = bool(extra is not None)
        self._link_target = (page, rect, extra)
        if _repeat:
            # o painel pode mudar de tamanho/zoom logo depois (dock aparecendo, ajuste à largura);
            # reposiciona mais algumas vezes enquanto o destaque estiver ativo
            for ms in (150, 450, 900):
                QTimer.singleShot(ms, self._reapply_link_target)
        self.vbox.activate()
        s = self.zoom * PX_PER_PT
        w = self.pages[page]
        if rect:
            def to_px(r):
                return QRect(int(r[0] * s), int(r[1] * s), int((r[2] - r[0]) * s) + 1,
                             int((r[3] - r[1]) * s) + 1).adjusted(-4, -4, 4, 4)
            qr = to_px(rect)
            y = w.y() + qr.top() - self.scroll.viewport().height() // 4
            self.scroll.verticalScrollBar().setValue(max(0, y))
            self.flash = (page, [qr] + [to_px(r) for r in (extra or [])])
            self._flash_timer.start()
            w.update()
        else:
            self.go_to(page)
            self._flash_timer.start()

    def find_terms(self, page, terms):
        """Retângulos (pontos do PDF) de cada ocorrência dos termos na página, sem diferenciar
        maiúsculas nem acentos. Funciona também em páginas com texto do OCR."""
        chars = self.page_chars(page)
        text, index, last = [], [], None
        for n, (*_r, c, line) in enumerate(chars):
            if last is not None and line != last:
                text.append(" "); index.append(None)
            last = line
            text.append(_fold(c)[:1] or " "); index.append(n)
        hay = "".join(text)
        found = []
        for term in terms:
            t = _fold(term)
            if len(t) < 2:
                continue
            start = hay.find(t)
            while start >= 0:
                ids = [i for i in index[start:start + len(t)] if i is not None]
                if ids:
                    found.append((ids[0], ids[-1] + 1))
                start = hay.find(t, start + len(t))
        found.sort()
        rects = []
        for a, b in found:
            rects += self.selection_pdf_rects(page, a, b)
        return rects

    def highlight_terms(self, page, terms):
        """Vai até a página e destaca as palavras buscadas."""
        if not self.doc or not (0 <= page < len(self.pages)):
            return 0
        rects = self.find_terms(page, terms)
        if rects:
            self.go_to_rect(page, rects[0], rects[1:], duration=6000)
        else:
            self.go_to_rect(page, None)
        return len(rects)

    def _reapply_link_target(self):
        if self._link_target and self._flash_timer.isActive():
            self.go_to_rect(*self._link_target, _repeat=False)

    def _clear_flash(self):
        self._link_target = None
        if self.flash and self.flash[0] < len(self.pages):
            page = self.flash[0]
            self.flash = None
            self.pages[page].update()
        self.flash = None

    # ---------- leitura em voz alta ----------
    def _build_tts_tools(self, tb):
        tb.addSeparator()
        self.tts_mark = None          # (página, início, fim) da frase sendo lida
        self.tts_word = None          # (página, início, fim) da palavra sendo lida
        self._tts_spoke = False
        self.reader = speech.SpeechReader(self.settings, self)
        self.reader.stateChanged.connect(self._tts_state)
        self.reader.segmentStarted.connect(self._tts_segment)
        self.reader.wordStarted.connect(self._tts_word)
        self.reader.pageStarted.connect(self._tts_page)
        self.reader.finished.connect(self._tts_finished)
        self.reader.error.connect(self._tts_error)
        self.tts_read_act = QAction(glyph_icon("🔊"), "Ler em voz alta a partir da página atual (F5)", self)
        self.tts_read_act.triggered.connect(self.read_aloud)
        self.tts_read_act.setEnabled(False)
        btn = QToolButton()
        btn.setDefaultAction(self.tts_read_act)
        btn.setPopupMode(QToolButton.MenuButtonPopup)
        menu = QMenu(btn)
        menu.aboutToShow.connect(lambda: self._fill_tts_menu(menu))
        btn.setMenu(menu)
        tb.addWidget(btn)
        self.tts_pause_act = tb.addAction(glyph_icon("❚❚"), "Pausar a leitura (F5)", self.reader.toggle_pause)
        self.tts_pause_act.setEnabled(False)
        self.tts_stop_act = tb.addAction(glyph_icon("■"), "Parar a leitura (Shift+F5)", self.stop_reading)
        self.tts_stop_act.setEnabled(False)
        self.tts_label = QLabel()
        self.tts_label.setStyleSheet("color: #2e7d32; padding: 0 4px;")
        self.tts_label_act = tb.addWidget(self.tts_label)
        self.tts_label_act.setVisible(False)
        for keys, fn in (("F5", self._tts_shortcut), ("Shift+F5", self.stop_reading)):
            sc = QShortcut(QKeySequence(keys), self)
            sc.setContext(Qt.WindowShortcut)
            sc.activated.connect(fn)

    def _fill_tts_menu(self, m):
        m.clear()
        has_doc = self.doc is not None
        a = m.addAction("Ler a partir da página atual", self.read_from_current_page)
        a.setEnabled(has_doc)
        a = m.addAction("Ler só a página atual", self.read_current_page_only)
        a.setEnabled(has_doc)
        a = m.addAction("Ler o trecho selecionado", self.read_selection)
        a.setEnabled(has_doc and bool(self.selection_ranges()))
        m.addSeparator()
        vm = m.addMenu("Voz")
        try:
            groups = self.reader.voice_groups()
            current = (self.reader.engine_name(), self.reader.current_voice_name())
        except Exception:  # noqa: BLE001
            groups, current = [], ("", "")
        if not groups:
            vm.addAction("Nenhuma voz encontrada").setEnabled(False)
        for eng, vs in groups:
            if not vs and eng != "piper":
                continue
            vm.addSection(speech.ENGINE_NAMES.get(eng, eng))
            if not vs:
                vm.addAction("Nenhuma voz na pasta Vozes").setEnabled(False)
            for v in vs:
                loc = v.locale()
                lang = loc.nativeLanguageName() or loc.name()
                terr = loc.nativeTerritoryName()
                act = vm.addAction(f"{v.name()} — {lang}" + (f" ({terr})" if terr else ""),
                                   lambda e=eng, v=v: self.reader.choose(e, v))
                act.setCheckable(True); act.setChecked((eng, v.name()) == current)
        vm.addSeparator()
        vm.addAction("Baixar mais vozes...", self.open_voice_download)
        rm = m.addMenu("Velocidade")
        cur = float(self.settings["tts_rate"])
        best = min(speech.RATES, key=lambda r: abs(r[0] - cur))[0]
        for rate, name in speech.RATES:
            act = rm.addAction(name, lambda r=rate: self.reader.set_rate(r))
            act.setCheckable(True); act.setChecked(rate == best)
        m.addSeparator()
        m.addAction("Baixar mais vozes (Piper, vários idiomas)...", self.open_voice_download)
        m.addAction("Como instalar mais vozes...", self._tts_help)

    def open_voice_download(self):
        from .voice_download import VoiceDownloadDialog
        d = VoiceDownloadDialog(self)
        d.voicesChanged.connect(lambda: self.reader.refresh_voices())
        d.aboutToRemove.connect(lambda key: self.reader.refresh_voices(removing=key))
        d.exec()

    def _tts_help(self):
        QMessageBox.information(
            self, "Vozes para a leitura",
            "A leitura funciona sem internet, com vozes Piper ou com as vozes do Windows.\n\n"
            "Vozes Piper (neurais, mais naturais, em dezenas de idiomas): use \"Baixar mais vozes...\" "
            "no mesmo menu. Elas ficam na pasta Vozes, ao lado do programa (cada voz são dois arquivos, "
            ".onnx e .onnx.json). Também dá para copiar vozes baixadas à mão de "
            "huggingface.co/rhasspy/piper-voices para essa pasta.\n\n"
            "Vozes do Windows: para instalar ou conferir as vozes em português:\n"
            "Configurações do Windows → Hora e idioma → Fala → Vozes → Adicionar vozes "
            "(procure \"Português (Brasil)\").\n\n"
            "Depois de instalar, feche e abra o pdf-explorer e escolha a voz no menu da seta "
            "ao lado do botão 🔊.")

    def _tts_shortcut(self):
        if self.reader.state == "idle":
            if self.doc is not None:
                self.read_aloud()
        else:
            self.reader.toggle_pause()

    def read_aloud(self):
        """Botão 🔊: continua se estiver pausado; senão lê a seleção (se houver) ou a partir da página atual."""
        if self.reader.state == "paused":
            self.reader.resume()
        elif self.selection_ranges():
            self.read_selection()
        else:
            self.read_from_current_page()

    def read_from_current_page(self):
        if self.doc:
            self._start_reading(self.current_page(), 0)

    def read_current_page_only(self):
        if self.doc:
            p = self.current_page()
            self._start_reading(p, 0, p, None)

    def read_selection(self):
        ranges = self.selection_ranges()
        if self.doc and ranges:
            self._start_reading(ranges[0][0], ranges[0][1], ranges[-1][0], ranges[-1][2])

    def read_from(self, page, pos):
        if self.doc:
            self._start_reading(page, self.char_boundary_at(page, pos))

    def read_annotation(self, a):
        if a.get("kind") in ("highlight", "underline") and a.get("geometry") and self.doc:
            # lê o trecho destacado direto da página, para poder acompanhar com o destaque verde
            page, chars = a["page"], self.page_chars(a["page"])
            inside = [n for n, c in enumerate(chars)
                      if any(r[0] - 1 <= (c[0] + c[2]) / 2 <= r[2] + 1 and r[1] - 1 <= (c[1] + c[3]) / 2 <= r[3] + 1
                             for r in a["geometry"])]
            if inside:
                self._start_reading(page, inside[0], page, inside[-1] + 1)
                return
        self._tts_spoke = True
        self.reader.start_text(a.get("text") or "")

    def _add_read_actions(self, m, page, pos):
        has_text = bool(self.page_chars(page))
        a = m.addAction(glyph_icon("🔊"), "Ler em voz alta a partir daqui", lambda: self.read_from(page, pos))
        a.setEnabled(has_text)
        if self.selection_ranges():
            m.addAction("Ler o trecho selecionado", self.read_selection)
        if self.reader.state != "idle":
            m.addAction("Parar a leitura", self.stop_reading)
        if not has_text:
            m.addAction("Esta página não tem texto: use o OCR primeiro").setEnabled(False)

    def _start_reading(self, first_page, first_char, last_page=None, last_char=None):
        n = self.doc.page_count

        def source(p):
            if p >= n or (last_page is not None and p > last_page):
                return None
            start = first_char if p == first_page else 0
            end = last_char if p == last_page else None
            return speech.segments_from_chars(self.page_chars(p), start, end)

        self._tts_spoke = False
        self.reader.start(source, first_page, last_page)

    def stop_reading(self):
        if getattr(self, "reader", None) is not None and self.reader.state != "idle":
            self.reader.stop()
        self._tts_clear()

    def _tts_clear(self):
        old = self.tts_mark
        self.tts_mark = self.tts_word = None
        if old and old[0] < len(self.pages):
            self.pages[old[0]].update()

    def _tts_state(self, st):
        reading = st != "idle"
        self.tts_pause_act.setEnabled(reading)
        self.tts_stop_act.setEnabled(reading)
        if st == "paused":
            self.tts_pause_act.setIcon(glyph_icon("▶"))
            self.tts_pause_act.setToolTip("Continuar a leitura (F5)")
            self.tts_label.setText("Pausado")
        else:
            self.tts_pause_act.setIcon(glyph_icon("❚❚"))
            self.tts_pause_act.setToolTip("Pausar a leitura (F5)")
        self.tts_label_act.setVisible(reading)

    def _tts_page(self, page):
        self.tts_label.setText(f"Lendo p. {page + 1}")

    def _tts_segment(self, page, a, b):
        self._tts_spoke = True
        old = self.tts_mark
        self.tts_mark, self.tts_word = (page, a, b), None
        if old and old[0] != page and old[0] < len(self.pages):
            self.pages[old[0]].update()
        if page < len(self.pages):
            self.pages[page].update()
            self._tts_follow(page, a, b)

    def _tts_word(self, page, a, b):
        self.tts_word = (page, a, b)
        if page < len(self.pages):
            self.pages[page].update()

    def _tts_follow(self, page, a, b):
        """Rola a página para a frase lida ficar visível (a não ser que o usuário esteja arrastando)."""
        if self._pan_origin is not None or self._drag_page is not None:
            return
        rects = self.selection_pdf_rects(page, a, b)
        if not rects:
            return
        s = self.zoom * PX_PER_PT
        w = self.pages[page]
        top = w.y() + int(min(r[1] for r in rects) * s)
        bottom = w.y() + int(max(r[3] for r in rects) * s)
        bar = self.scroll.verticalScrollBar()
        vh = self.scroll.viewport().height()
        if top < bar.value() + vh * 0.08 or bottom > bar.value() + vh * 0.85:
            bar.setValue(max(0, top - vh // 4))

    def _tts_finished(self, completed):
        self._tts_clear()
        if completed and not self._tts_spoke:
            QMessageBox.information(
                self, "Leitura em voz alta",
                "Não encontrei texto para ler aqui. Se o PDF é escaneado (imagem), rode o OCR "
                "primeiro (botão OCR) e tente de novo.")

    def _tts_error(self, msg):
        self._tts_clear()
        QMessageBox.warning(
            self, "Leitura em voz alta",
            f"Não foi possível ler em voz alta.\n\n{msg}\n\n"
            "Confira se há alguma voz instalada no Windows (menu da seta ao lado do botão 🔊 → "
            "\"Como instalar mais vozes...\") ou escolha outra voz no mesmo menu.")

    # ---------- extrair imagens ----------
    def extract_images(self):
        if not self.doc:
            return
        folder = QFileDialog.getExistingDirectory(self, "Pasta para salvar as imagens do PDF")
        if not folder:
            return
        stem = Path(self.doc.name).stem[:60]
        seen, saved = set(), 0
        prog = QProgressDialog("Extraindo imagens...", "Cancelar", 0, self.doc.page_count, self)
        prog.setWindowTitle("Extrair imagens"); prog.setMinimumDuration(300)
        for i in range(self.doc.page_count):
            prog.setValue(i)
            QApplication.processEvents()
            if prog.wasCanceled():
                break
            n = 0
            for img in self.doc[i].get_images(full=True):
                xref = img[0]
                if xref in seen:
                    continue
                seen.add(xref)
                try:
                    info = self.doc.extract_image(xref)
                except Exception:  # noqa: BLE001
                    continue
                if not info or info.get("width", 0) < 40 or info.get("height", 0) < 40:
                    continue
                n += 1
                ext = info.get("ext", "png")
                (Path(folder) / f"{stem}_p{i + 1:03d}_{n:02d}.{ext}").write_bytes(info["image"])
                saved += 1
        prog.setValue(self.doc.page_count)
        QMessageBox.information(self, "Extrair imagens", f"{saved} imagem(ns) salva(s) em:\n{folder}")


def _union(rects):
    return [min(r[0] for r in rects), min(r[1] for r in rects),
            max(r[2] for r in rects), max(r[3] for r in rects)]


class OcrDialog(QDialog):
    def __init__(self, langs, default_lang, n_without_text, total, parent=None):
        super().__init__(parent)
        self.setWindowTitle("OCR — reconhecer texto")
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("O texto reconhecido fica guardado no pdf-explorer. O PDF não é alterado."))
        self.group = QButtonGroup(self)
        self.r_missing = QRadioButton(f"Só páginas sem texto ({n_without_text} de {total}) — recomendado")
        self.r_current = QRadioButton("Só a página atual")
        self.r_all = QRadioButton(f"Todas as páginas ({total}), refazendo as já reconhecidas")
        for r in (self.r_missing, self.r_current, self.r_all):
            self.group.addButton(r); lay.addWidget(r)
        (self.r_missing if n_without_text else self.r_current).setChecked(True)
        f = QFormLayout()
        self.lang = QComboBox(); self.lang.setEditable(True)
        options = [default_lang] + [l for l in ("por+eng", "por", "eng") if l != default_lang]
        options += [l for l in langs if l not in options]
        self.lang.addItems(options)
        f.addRow("Idioma(s):", self.lang)
        self.dpi = QSpinBox(); self.dpi.setRange(150, 600); self.dpi.setSingleStep(50); self.dpi.setValue(300)
        f.addRow("Resolução (dpi):", self.dpi)
        lay.addLayout(f)
        lay.addWidget(QLabel("<small>Idiomas instalados: " + (", ".join(langs) or "nenhum") +
                             ". Para outros, copie o arquivo .traineddata para a pasta OCR\\tessdata.</small>"))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Iniciar OCR"); bb.button(QDialogButtonBox.Cancel).setText("Cancelar")
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def choice(self):
        return "missing" if self.r_missing.isChecked() else "current" if self.r_current.isChecked() else "all"


def _ocr_methods():
    """Métodos de OCR do ViewerPanel (separados aqui só para organizar o arquivo)."""

    def start_ocr(self):
        from .ocr import OcrJob, available_languages
        if not self.doc or self.ocr_job:
            return
        langs = available_languages()
        if not langs:
            QMessageBox.warning(self, "OCR", "Nenhum idioma do OCR encontrado na pasta OCR\\tessdata.")
            return
        if not (self.db and self.pdf_id):
            QMessageBox.information(self, "OCR", "Adicione o PDF à biblioteca antes de fazer o OCR.")
            return
        without = [i for i in range(self.doc.page_count)
                   if not self.doc[i].get_text("text").strip() and i not in self.ocr]
        dlg = OcrDialog(langs, self.settings["ocr_lang"], len(without), self.doc.page_count, self)
        if dlg.exec() != QDialog.Accepted:
            return
        choice = dlg.choice()
        pages = without if choice == "missing" else [self.current_page()] if choice == "current" \
            else list(range(self.doc.page_count))
        if not pages:
            QMessageBox.information(self, "OCR", "Todas as páginas já têm texto.")
            return
        lang = dlg.lang.currentText().strip() or "por+eng"
        missing = [l for l in lang.split("+") if l not in langs]
        if missing:
            QMessageBox.warning(self, "OCR", "Idioma não instalado: " + ", ".join(missing))
            return
        self.settings["ocr_lang"] = lang
        self.ocr_pdf_id = self.pdf_id
        self.ocr_job = OcrJob(self.doc.name, pages, lang, dlg.dpi.value(), self)
        self.ocr_job.pageDone.connect(self._ocr_page_done)
        self.ocr_job.progress.connect(lambda d, t: (self.ocr_progress.setMaximum(t), self.ocr_progress.setValue(d)))
        self.ocr_job.finished.connect(self._ocr_finished)
        self.ocr_progress.setMaximum(len(pages)); self.ocr_progress.setValue(0)
        self.ocr_progress_act.setVisible(True); self.ocr_progress.setVisible(True)
        self.ocr_cancel.setVisible(True)
        self.ocr_act.setEnabled(False)
        self.ocr_job.start()

    def cancel_ocr(self):
        if self.ocr_job:
            self.ocr_job.cancel()

    def _ocr_page_done(self, page, chars):
        self.db.save_ocr_page(self.ocr_pdf_id, page, chars)
        if self.pdf_id == self.ocr_pdf_id:
            self.ocr[page] = chars
            self.chars.pop(page, None)

    def _ocr_finished(self, ok, msg):
        done = self.ocr_job.done if self.ocr_job else 0
        self.ocr_job = None
        self.ocrDone.emit(self.ocr_pdf_id)
        self.ocr_progress_act.setVisible(False); self.ocr_cancel.setVisible(False)
        self.ocr_act.setEnabled(self.doc is not None)
        if ok:
            QMessageBox.information(self, "OCR", f"OCR concluído: {done} página(s) reconhecida(s).\n"
                                    "Agora é possível selecionar, copiar e destacar o texto dessas páginas.")
        else:
            QMessageBox.warning(self, "OCR", f"O OCR parou ({msg}). {done} página(s) foram salvas.")

    return start_ocr, cancel_ocr, _ocr_page_done, _ocr_finished


(ViewerPanel.start_ocr, ViewerPanel.cancel_ocr,
 ViewerPanel._ocr_page_done, ViewerPanel._ocr_finished) = _ocr_methods()
