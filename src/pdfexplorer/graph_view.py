"""Mapa de ligações (no estilo do gráfico do Obsidian).

Cada PDF é um ponto. Uma linha cheia liga dois PDFs quando a nota de um tem link para o outro
(callout de outro PDF, link para outra nota ou [[nome da nota]]). Além disso, os PDFs podem ser
agrupados por tags, pastas, autores ou ano: cada grupo vira um ponto de outra cor, ligado por
linhas tracejadas aos PDFs dele.

O desenho é calculado antes de aparecer (e a posição de cada ponto é guardada), então o mapa
abre parado, sem tremer.
"""
import math
import random
import re
import unicodedata
from pathlib import Path
from urllib.parse import unquote

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen, QPixmap, QIcon
from PySide6.QtWidgets import (QApplication, QCheckBox, QColorDialog, QComboBox, QGraphicsEllipseItem,
                               QGraphicsItem, QGraphicsLineItem, QGraphicsScene, QGraphicsSimpleTextItem,
                               QGraphicsView, QHBoxLayout, QLabel, QPushButton, QToolButton, QVBoxLayout,
                               QWidget)

from . import paths
from .cite import split_authors
from .topics import PALETTE as TOPIC_PALETTE

PDF_LINK = re.compile(r"pdfexplorer://open\?pdf=(\d+)")
MD_LINK = re.compile(r"\]\(([^)\s]+\.md)\)", re.I)
WIKI_LINK = re.compile(r"\[\[([^\]|#]+)")

COLOR_PDF = QColor("#1f5fbf")
COLOR_CUR = QColor("#c0392b")
COLOR_LINK = QColor(60, 60, 60, 210)
GROUPS = {  # modo -> (rótulo no menu, nome do grupo na legenda, cor)
    "tags": ("Tags", "tag", QColor("#d35400")),
    "folders": ("Pastas virtuais", "pasta", QColor("#1e8449")),
    "authors": ("Autores", "autor", QColor("#7d3c98")),
    "year": ("Ano", "ano", QColor("#7f6000")),
    "topics": ("Assunto (IA)", "assunto", QColor("#0e7c7b")),
    "none": ("Só os links entre notas", "", QColor("#888888")),
}
DEFAULT_BG = "#f4f4f4"


def _norm(text):
    s = unicodedata.normalize("NFD", (text or "").strip().lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def build_graph(db, folder=None, group="tags", show_isolated=False, topics=None):
    """Devolve (nós, arestas). nó: chave -> {label, kind, pdf, color}; aresta: (a, b, tipo).
    topics: resultado do agrupamento por assunto (topics.py), usado no modo "topics"."""
    rows = db.pdfs(folder)
    ids = {r["id"] for r in rows}
    by_note = {}
    for r in rows:
        if r["note_file"]:
            p = paths.from_store(r["note_file"])
            by_note[p.name.lower()] = r["id"]
            by_note[p.stem.lower()] = r["id"]
    nodes, edges = {}, set()
    for r in rows:
        nodes[("pdf", r["id"])] = {"label": r["title"] or r["filename"], "kind": "pdf", "pdf": r["id"], "color": None}
    for r in rows:
        if not r["note_file"]:
            continue
        try:
            text = paths.from_store(r["note_file"]).read_text(encoding="utf-8")
        except OSError:
            continue
        targets = {int(x) for x in PDF_LINK.findall(text)}
        for link in MD_LINK.findall(text):
            t = by_note.get(Path(unquote(link)).name.lower())
            if t:
                targets.add(t)
        for w in WIKI_LINK.findall(text):
            t = by_note.get(w.strip().lower()) or by_note.get(w.strip().lower() + ".md")
            if t:
                targets.add(t)
        for t in targets:
            if t != r["id"] and t in ids:
                a, b = sorted([r["id"], t])
                edges.add((("pdf", a), ("pdf", b), "link"))

    def add_group(pdf_id, gid, label, color=None):
        key = ("group", gid)
        nodes.setdefault(key, {"label": label, "kind": "group", "pdf": None, "color": color})
        edges.add((("pdf", pdf_id), key, "group"))

    for r in rows:
        if group == "tags":
            for tag in db.tags_of(r["id"]):
                add_group(r["id"], "t:" + _norm(tag), f"#{tag}")
        elif group == "folders":
            for f in db.folders_of(r["id"]):
                add_group(r["id"], f"f:{f['id']}", f["name"], QColor(f["color"]) if f["color"] else None)
        elif group == "authors":
            for fam, giv in split_authors(r["authors"]):
                if fam and fam.lower() != "user":
                    add_group(r["id"], "a:" + _norm(fam) + ":" + _norm(giv)[:1], f"{fam}{', ' + giv[:1] + '.' if giv else ''}")
        elif group == "year" and r["year"]:
            add_group(r["id"], "y:" + r["year"], r["year"])
        elif group == "topics" and topics:
            c = topics.get("assign", {}).get(str(r["id"]))
            if c is not None:
                color = QColor(TOPIC_PALETTE[c % len(TOPIC_PALETTE)])
                add_group(r["id"], f"s:{c}", topics.get("labels", {}).get(str(c), f"Assunto {c + 1}"), color)
                nodes[("pdf", r["id"])]["color"] = color
    if not show_isolated:
        used = {e[0] for e in edges} | {e[1] for e in edges}
        nodes = {k: v for k, v in nodes.items() if k in used}
    return nodes, sorted(edges, key=str)


# ---------------------------------------------------------------------------
# Cálculo da posição dos pontos (Fruchterman-Reingold com resfriamento)
# ---------------------------------------------------------------------------
def compute_layout(keys, edges, start=None, iterations=300, seed=1):
    """keys: lista de nós; edges: [(i, j, tamanho da mola)]; start: {i: (x, y)} posições conhecidas.

    O passo máximo diminui até zero ao longo das iterações, então o resultado fica parado no fim."""
    n = len(keys)
    if n == 0:
        return []
    rnd = random.Random(seed)
    k = 70.0
    spread = k * math.sqrt(n) * 0.8
    start = start or {}
    xs, ys = [0.0] * n, [0.0] * n
    adj = [[] for _ in range(n)]
    for i, j, _ in edges:
        adj[i].append(j); adj[j].append(i)
    for i in range(n):
        if i in start:
            xs[i], ys[i] = start[i]
    for i in range(n):            # pontos novos nascem perto de um vizinho já posicionado
        if i not in start:
            known = [j for j in adj[i] if j in start]
            if known:
                j = known[0]
                xs[i], ys[i] = start[j][0] + rnd.uniform(-k, k), start[j][1] + rnd.uniform(-k, k)
            else:
                a, r = rnd.uniform(0, 2 * math.pi), spread * math.sqrt(rnd.random())
                xs[i], ys[i] = r * math.cos(a), r * math.sin(a)
    warm = len(start) >= n * 0.7
    if len(start) == n:           # tudo já tem lugar: abre exatamente como ficou
        return list(zip(xs, ys))
    fixed = set(start) if warm else set()   # quem já tem lugar não se mexe; só os novos se acomodam
    t0 = k * (0.6 if warm else 3.0)
    iterations = max(40, iterations // 3) if warm else iterations
    cell = 2 * k
    for it in range(iterations):
        t = t0 * (1 - it / iterations)
        dx = [0.0] * n; dy = [0.0] * n
        grid = {}
        for i in range(n):
            grid.setdefault((int(xs[i] // cell), int(ys[i] // cell)), []).append(i)
        for (cx, cy), group in grid.items():
            near = [o for gx in (-1, 0, 1) for gy in (-1, 0, 1) for o in grid.get((cx + gx, cy + gy), ())]
            for i in group:
                xi, yi = xs[i], ys[i]
                for j in near:
                    if j == i:
                        continue
                    ex, ey = xi - xs[j], yi - ys[j]
                    d2 = ex * ex + ey * ey
                    if d2 < 0.01:
                        ex, ey, d2 = rnd.uniform(-1, 1), rnd.uniform(-1, 1), 1.0
                    f = k * k / d2
                    dx[i] += ex * f; dy[i] += ey * f
        for i, j, rest in edges:
            ex, ey = xs[i] - xs[j], ys[i] - ys[j]
            d = math.hypot(ex, ey) or 0.01
            f = d * d / (k * rest) / d
            dx[i] -= ex * f; dy[i] -= ey * f
            dx[j] += ex * f; dy[j] += ey * f
        for i in range(n):
            if i in fixed:
                continue
            dx[i] -= xs[i] * 0.03; dy[i] -= ys[i] * 0.03          # leve atração para o centro
            d = math.hypot(dx[i], dy[i])
            if d > 0:
                step = min(d, t)
                xs[i] += dx[i] / d * step; ys[i] += dy[i] / d * step
    return list(zip(xs, ys))


# ---------------------------------------------------------------------------
# Desenho
# ---------------------------------------------------------------------------
def _luma(c):
    return 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()


class NodeItem(QGraphicsEllipseItem):
    def __init__(self, key, info, degree, graph, color, text_color):
        r = (5 if info["kind"] == "group" else 7) + 2.2 * math.sqrt(degree)
        super().__init__(-r, -r, 2 * r, 2 * r)
        self.key, self.info, self.graph = key, info, graph
        self.setBrush(QBrush(color))
        self.setPen(QPen(color.darker(140), 1.2))
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemSendsGeometryChanges)
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setZValue(2)
        text = info["label"] if len(info["label"]) <= 34 else info["label"][:32] + "…"
        self.label = QGraphicsSimpleTextItem(text, self)
        f = QFont(); f.setPointSizeF(7.5 if info["kind"] == "group" else 8.5)
        if info["kind"] == "group":
            f.setItalic(True)
        self.label.setFont(f)
        self.label.setBrush(QBrush(text_color))
        br = self.label.boundingRect()
        self.label.setPos(-br.width() / 2, r + 2)
        self.setToolTip(info["label"] + ("\nClique para abrir o PDF" if info["pdf"] else ""))
        self._press = None

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged:
            self.graph.update_lines(self)
        return super().itemChange(change, value)

    def mousePressEvent(self, e):
        self._press = e.scenePos()
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        moved = self._press is not None and (e.scenePos() - self._press).manhattanLength() > 4
        super().mouseReleaseEvent(e)
        if moved:
            self.graph.save_positions()
        elif self.info["pdf"]:
            self.graph.pdfClicked.emit(self.info["pdf"])

    def hoverEnterEvent(self, e):
        self.graph.highlight(self)

    def hoverLeaveEvent(self, e):
        self.graph.highlight(None)


class GraphView(QGraphicsView):
    def __init__(self, scene):
        super().__init__(scene)
        self.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)

    def wheelEvent(self, e):
        f = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15
        self.scale(f, f)


def _dot(color, dashed=False, line=False, bg=None):
    """Ícone da legenda, desenhado sobre a cor do fundo do mapa (assim fica igual ao que se vê no mapa)."""
    pm = QPixmap(24, 16); pm.fill(Qt.transparent)
    p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
    if bg is not None:
        p.setPen(QPen(QColor(0, 0, 0, 60), 1)); p.setBrush(bg); p.drawRoundedRect(0.5, 0.5, 23, 15, 3, 3)
    if line:
        pen = QPen(color, 2); pen.setStyle(Qt.DashLine if dashed else Qt.SolidLine)
        p.setPen(pen); p.drawLine(3, 8, 21, 8)
    else:
        p.setBrush(color); p.setPen(QPen(color.darker(140), 1)); p.drawEllipse(6, 2, 12, 12)
    p.end()
    return pm


class GraphWindow(QWidget):
    pdfClicked = Signal(int)

    def __init__(self, db, parent=None):
        super().__init__(parent, Qt.Window)
        self.db = db
        self.setWindowTitle("Mapa de ligações — pdf-explorer")
        self.resize(1050, 740)
        self.current_pdf = None
        self.bg = QColor(db.get_setting("graph_bg") or DEFAULT_BG)

        top = QHBoxLayout()
        self.folder = QComboBox()
        self.group = QComboBox()
        for key, (label, _n, _c) in GROUPS.items():
            self.group.addItem(label, key)
        self.group.setCurrentIndex(max(0, self.group.findData(db.get_setting("graph_group") or "tags")))
        self.group.setToolTip("Além dos links entre as notas, os PDFs podem ser agrupados por tags, pastas, autores ou ano")
        self.iso_cb = QCheckBox("Mostrar PDFs sem ligações")
        top.addWidget(QLabel("Pasta:")); top.addWidget(self.folder)
        top.addWidget(QLabel("Agrupar por:")); top.addWidget(self.group)
        top.addWidget(self.iso_cb)
        self.topic_k = QComboBox()
        self.topic_k.addItem("Nº de assuntos: automático", 0)
        for n in range(2, 16):
            self.topic_k.addItem(f"{n} assuntos", n)
        self.topic_k.setCurrentIndex(max(0, self.topic_k.findData(db.get_setting("graph_topic_k") or 0)))
        self.topic_k.setToolTip("Em quantos assuntos separar os PDFs")
        self.topic_btn = QPushButton("Recalcular assuntos")
        self.topic_btn.setToolTip("Separa de novo os PDFs por assunto (use depois de importar muitos PDFs)")
        self.topic_btn.clicked.connect(lambda: self._start_topics(force=True))
        top.addWidget(self.topic_k); top.addWidget(self.topic_btn)
        top.addStretch(1)
        self.bg_btn = QToolButton(); self.bg_btn.setText("Cor do fundo")
        self.bg_btn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.bg_btn.clicked.connect(self._choose_bg)
        top.addWidget(self.bg_btn)
        b = QPushButton("Reorganizar"); b.clicked.connect(lambda: self.rebuild(fresh=True))
        b.setToolTip("Calcula de novo a posição de todos os pontos")
        top.addWidget(b)
        b2 = QPushButton("Centralizar"); b2.clicked.connect(self.fit)
        top.addWidget(b2)

        # legenda
        self.legend = QHBoxLayout()
        self.legend_box = QWidget(); self.legend_box.setLayout(self.legend)
        self.legend.setContentsMargins(4, 0, 4, 0)

        self.scene = QGraphicsScene(self)
        self.view = GraphView(self.scene)
        hint = QLabel("Clique num ponto para abrir o PDF · arraste os pontos para arrumar (a posição fica guardada) · "
                      "roda do mouse para zoom · passe o mouse num ponto para ver as ligações dele.")
        hint.setStyleSheet("color: gray;")
        lay = QVBoxLayout(self)
        lay.addLayout(top); lay.addWidget(self.legend_box); lay.addWidget(self.view, 1); lay.addWidget(hint)
        self.iso_cb.toggled.connect(lambda _: self.rebuild())
        self.folder.currentIndexChanged.connect(lambda _: self.rebuild())
        self.group.currentIndexChanged.connect(self._group_changed)
        self.topic_k.currentIndexChanged.connect(self._topic_k_changed)
        self.items, self.edges = {}, []
        self._topic_thread = None
        self._apply_bg()

    # ---------- aparência ----------
    def _choose_bg(self):
        c = QColorDialog.getColor(self.bg, self, "Cor do fundo do mapa")
        if c.isValid():
            self.bg = c
            self.db.set_setting("graph_bg", c.name())
            self._apply_bg()
            self.rebuild()

    def _apply_bg(self):
        self.view.setBackgroundBrush(self.bg)
        pm = QPixmap(14, 14); pm.fill(self.bg)
        p = QPainter(pm); p.setPen(QColor("#888")); p.drawRect(0, 0, 13, 13); p.end()
        self.bg_btn.setIcon(QIcon(pm))

    def _dark(self):
        return _luma(self.bg) < 110

    def _colors(self):
        """Cores ajustadas ao fundo: em fundo escuro, pontos e linhas ficam mais claros."""
        dark = self._dark()
        mode = self.group.currentData()
        group_color = GROUPS[mode][2]
        pdf = QColor("#5dade2") if dark else COLOR_PDF
        grp = group_color.lighter(150) if dark else group_color
        cur = QColor("#ff6b5b") if dark else COLOR_CUR
        link = QColor(230, 230, 230, 220) if dark else COLOR_LINK
        text = QColor("#f0f0f0") if dark else QColor("#222222")
        return pdf, grp, cur, link, text

    def _fill_legend(self):
        while self.legend.count():
            it = self.legend.takeAt(0)
            if it.widget():
                it.widget().hide()
                it.widget().deleteLater()
        pdf, grp, cur, link, _t = self._colors()
        name = GROUPS[self.group.currentData()][1]
        bg = self.bg
        entries = [(_dot(pdf, bg=bg), "PDF"), (_dot(cur, bg=bg), "PDF aberto agora"),
                   (_dot(link, line=True, bg=bg), "link entre notas")]
        if name:
            extra = {"pasta": " (cor da pasta)", "assunto": " (cada assunto tem uma cor; os PDFs ficam na cor do assunto)"}
            entries[2:2] = [(_dot(grp, bg=bg), name.capitalize() + extra.get(name, ""))]
            entries.append((_dot(grp, dashed=True, line=True, bg=bg), f"PDF ↔ {name}"))
        entries.append((None, "Tamanho do ponto = número de ligações"))
        for pm, text in entries:
            if pm is not None:
                l = QLabel(); l.setPixmap(pm); self.legend.addWidget(l)
            t = QLabel(text); t.setStyleSheet("color: #555; margin-right: 12px;")
            self.legend.addWidget(t)
        self.legend.addStretch(1)

    # ---------- dados ----------
    def refresh_folders(self):
        cur = self.folder.currentData()
        self.folder.blockSignals(True)
        self.folder.clear()
        self.folder.addItem("Todos os PDFs", None)
        for f in self.db.folders():
            self.folder.addItem(f["name"], f["id"])
        self.folder.setCurrentIndex(max(0, self.folder.findData(cur)))
        self.folder.blockSignals(False)

    def show_graph(self, current_pdf=None):
        self.current_pdf = current_pdf
        self.refresh_folders()
        self.rebuild()
        self.show(); self.raise_(); self.activateWindow()

    def _group_changed(self, _i):
        self.db.set_setting("graph_group", self.group.currentData())
        self.rebuild()

    def _layout_key(self):
        return f"{self.group.currentData()}"

    def _saved_positions(self):
        return (self.db.get_setting("graph_positions") or {}).get(self._layout_key(), {})

    def save_positions(self):
        allpos = self.db.get_setting("graph_positions") or {}
        cur = allpos.get(self._layout_key(), {})
        for k, it in self.items.items():
            cur[f"{k[0]}|{k[1]}"] = [round(it.pos().x(), 1), round(it.pos().y(), 1)]
        allpos[self._layout_key()] = cur
        self.db.set_setting("graph_positions", allpos)

    # ---------- montagem ----------
    def rebuild(self, fresh=False):
        self.scene.clear()
        self.items, self.edges = {}, []
        self._fill_legend()
        is_topics = self.group.currentData() == "topics"
        for w in (self.topic_k, self.topic_btn):
            w.setVisible(is_topics)
        topics = None
        if is_topics:
            topics = self._topics_ready()
            if topics is None:
                self._start_topics()
                return
        nodes, edges = build_graph(self.db, self.folder.currentData(), self.group.currentData(),
                                   self.iso_cb.isChecked(), topics)
        n_links = sum(1 for e in edges if e[2] == "link")
        self.info_text = f"{sum(1 for k in nodes if k[0] == 'pdf')} PDF(s), {n_links} link(s) entre notas"
        self.setWindowTitle(f"Mapa de ligações — {self.info_text}")
        pdf_c, grp_c, cur_c, link_c, text_c = self._colors()
        if not nodes:
            t = self.scene.addText("Nada para mostrar ainda.\nCrie links entre notas (callouts de outros PDFs), "
                                   "escolha outro agrupamento\nou marque \"Mostrar PDFs sem ligações\".")
            t.setDefaultTextColor(text_c)
            return
        keys = list(nodes)
        index = {k: i for i, k in enumerate(keys)}
        saved = {} if fresh else self._saved_positions()
        start = {}
        for k, i in index.items():
            p = saved.get(f"{k[0]}|{k[1]}")
            if p:
                start[i] = tuple(p)
        springs = [(index[a], index[b], 1.0 if kind == "link" else 1.4) for a, b, kind in edges]
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            pos = compute_layout(keys, springs, start)
        finally:
            QApplication.restoreOverrideCursor()
        deg = {k: 0 for k in nodes}
        for a, b, _ in edges:
            deg[a] += 1; deg[b] += 1
        for k, (x, y) in zip(keys, pos):
            info = nodes[k]
            own = info["color"] is not None and self.group.currentData() in ("folders", "topics")
            if info["kind"] == "group":
                color = info["color"] if own else grp_c
            else:
                color = cur_c if info["pdf"] == self.current_pdf else (info["color"] if own else pdf_c)
            it = NodeItem(k, info, deg[k], self, color, text_c)
            it.setPos(x, y)
            self.scene.addItem(it)
            self.items[k] = it
        for a, b, kind in edges:
            line = QGraphicsLineItem()
            if kind == "link":
                pen = QPen(link_c, 1.8)
            else:
                g = nodes[b] if b[0] == "group" else nodes[a]
                c = QColor(g["color"] if (g["color"] is not None and self.group.currentData() == "topics") else grp_c)
                c.setAlpha(170)
                pen = QPen(c, 1.3); pen.setStyle(Qt.DashLine)
            line.setPen(pen); line.setZValue(0)
            self.scene.addItem(line)
            self.edges.append((self.items[a], self.items[b], line, kind))
        self.update_lines()
        self.save_positions()
        self.fit()

    def fit(self):
        r = self.scene.itemsBoundingRect().adjusted(-60, -60, 60, 60)
        if r.width() < 500:          # poucos pontos: não amplia demais
            r = QRectF(r.center().x() - 250, r.center().y() - r.height() / 2 - 60, 500, r.height() + 120)
        self.view.fitInView(r, Qt.KeepAspectRatio)

    def update_lines(self, moved=None):
        for a, b, line, _ in self.edges:
            if moved is None or a is moved or b is moved:
                line.setLine(a.pos().x(), a.pos().y(), b.pos().x(), b.pos().y())

    def highlight(self, item):
        if item is None:
            for it in self.items.values():
                it.setOpacity(1.0)
            for _a, _b, line, _ in self.edges:
                line.setOpacity(1.0)
            return
        near = {item}
        for a, b, line, _ in self.edges:
            if a is item or b is item:
                near |= {a, b}
        for it in self.items.values():
            it.setOpacity(1.0 if it in near else 0.2)
        for a, b, line, _ in self.edges:
            line.setOpacity(1.0 if (a is item or b is item) else 0.1)

    # ---------- assuntos (IA) ----------
    def _ai_settings(self):
        u = self.db.get_setting("user_settings", {}) or {}
        return u.get("ai_host") or "http://127.0.0.1:11434", (u.get("ai_embed_model") or "").strip()

    def _message(self, text):
        self.scene.clear(); self.items, self.edges = {}, []
        t = self.scene.addText(text)
        t.setDefaultTextColor(self._colors()[4]); t.setTextWidth(620)
        self.view.fitInView(self.scene.itemsBoundingRect().adjusted(-80, -80, 80, 80), Qt.KeepAspectRatio)

    def _topics_ready(self):
        """Resultado guardado, se ele ainda vale para os PDFs atuais e o número de assuntos escolhido."""
        saved = self.db.get_setting("graph_topics") or {}
        ids = {str(r["id"]) for r in self.db.pdfs()}
        if (saved.get("assign") and ids <= set(saved["assign"])
                and int(saved.get("k") or 0) == int(self.topic_k.currentData() or 0)):
            return saved
        return None

    def _topic_k_changed(self, _i):
        self.db.set_setting("graph_topic_k", self.topic_k.currentData())
        if self.group.currentData() == "topics":
            self.rebuild()

    def _start_topics(self, force=False):
        if self._topic_thread is not None and self._topic_thread.isRunning():
            return
        if force:
            self.db.set_setting("graph_topics", {})
        host, model = self._ai_settings()
        from . import ai
        if not model:
            try:
                emb = [n for n in ai.list_models(host) if ai.is_embedding_model(n)]
            except ai.OllamaError as e:
                self._message("Para agrupar por assunto, o Ollama precisa estar aberto.\n\n" + str(e))
                return
            if not emb:
                self._message("Para agrupar por assunto é preciso um modelo de embeddings no Ollama, "
                              "por exemplo o multilingual-e5-large.\n\nInstale com o comando:\n"
                              "ollama pull multilingual-e5-large\n\ne escolha o modelo em Configurações › IA.")
                return
            model = next((n for n in emb if "e5" in n.lower()), emb[0])
        rows = [{k: r[k] for k in ("id", "title", "filename", "abstract", "path")} for r in self.db.pdfs()]
        if len(rows) < 2:
            self._message("É preciso ter pelo menos 2 PDFs na biblioteca para separar por assunto.")
            return
        from .topics import TopicThread
        db_path = self.db.con.execute("PRAGMA database_list").fetchone()[2]
        t = TopicThread(db_path, host, model, rows, int(self.topic_k.currentData() or 0), self)
        t.progress.connect(lambda txt: self._message(f"Separando os {len(rows)} PDFs por assunto com o modelo "
                                                     f"{model}…\n\n{txt}"))
        t.done.connect(self._topics_done)
        self._topic_thread = t
        self._message(f"Separando os {len(rows)} PDFs por assunto com o modelo {model}…")
        t.start()

    def _topics_done(self, result, err):
        self._topic_thread = None
        if err:
            if err != "parado":
                self._message("Não foi possível separar por assunto.\n\n" + err)
            return
        self.db.set_setting("graph_topics", result)
        allpos = self.db.get_setting("graph_positions") or {}
        if allpos.pop("topics", None) is not None:     # os assuntos mudaram: desenha de novo
            self.db.set_setting("graph_positions", allpos)
        if self.group.currentData() == "topics":
            self.rebuild()

    def closeEvent(self, e):
        if self._topic_thread is not None and self._topic_thread.isRunning():
            self._topic_thread.stop()
        if self.items:
            self.save_positions()
        super().closeEvent(e)
