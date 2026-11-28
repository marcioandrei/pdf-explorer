"""Exportação da nota para .pdf, .docx e .txt.

O Markdown é desenhado pelo mesmo motor do editor visual (Vditor), então callouts, imagens,
tabelas e diagramas saem como na tela. <break> numa linha vira quebra de página.
"""
import base64
import io
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote

from PySide6.QtCore import QMarginsF, QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QImage, QPageLayout, QPageSize

from . import paths
from .notes_extra import callout_colors

EDITOR_DIR = Path(__file__).resolve().parent / "editor"
FRONTMATTER_RE = re.compile(r"\A---\n.*?\n---\n?", re.S)
PAPERS = {"A4": (QPageSize.A4, 210, 297), "Letter": (QPageSize.Letter, 215.9, 279.4),
          "Legal": (QPageSize.Legal, 215.9, 355.6)}


def prepare_markdown(text, meta, settings, for_docx=False):
    body = FRONTMATTER_RE.sub("", text, count=1).lstrip("\n")
    # links para o PDF viram texto simples
    body = re.sub(r"\[([^\]]*)\]\(pdfexplorer://[^)]*\)", r"\1", body)
    body = re.sub(r"^\s*<break>\s*$", "\nPDFEXPLORER_PAGE_BREAK\n", body, flags=re.M)
    lines = body.split("\n")
    for i, line in enumerate(lines[:-1]):
        nxt = lines[i + 1]
        if re.match(r"^> \[![\w-]+\]", line) and nxt.startswith(">") and nxt.strip() != ">":
            lines[i] = line.rstrip() + "\\"
    body = "\n".join(lines)
    if for_docx:
        body = re.sub(r"^```mermaid\s*$", "```mermaid-diagrama", body, flags=re.M)
    if settings["export_include_title"]:
        info = " · ".join(x for x in (meta.get("authors"), meta.get("journal"), meta.get("year")) if x)
        m = re.match(r"\A# .*\n", body)
        if m:
            body = body[:m.end()] + (f"\n*{info}*\n" if info else "") + body[m.end():]
        elif meta.get("title"):
            body = f"# {meta['title']}\n\n" + (f"*{info}*\n\n" if info else "") + body
    return body


def render_config(settings):
    st = settings
    return {
        "cdn": QUrl.fromLocalFile(str(EDITOR_DIR / "vditor")).toString(),
        "base": QUrl.fromLocalFile(str(paths.NOTAS)).toString() + "/",
        "font": st["note_font"], "fontSize": st["note_font_size"],
        "h1": st["h1_size"], "h2": st["h2_size"], "h3": st["h3_size"],
        "calloutColors": callout_colors(st),
        "calloutDefault": st["callout_text_color"],
    }


class NoteExporter(QObject):
    """Exporta uma nota. Uso: NoteExporter(settings).export(texto, meta, 'pdf'|'docx', destino)."""
    finished = Signal(bool, str)

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.page = None

    def export(self, text, meta, fmt, out_path):
        import json
        from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
        self.fmt, self.out = fmt, str(out_path)
        md = prepare_markdown(text, meta, self.settings, for_docx=(fmt == "docx"))
        self.page = QWebEnginePage(self)
        self.page.settings().setAttribute(QWebEngineSettings.LocalContentCanAccessFileUrls, True)
        self.page.pdfPrintingFinished.connect(self._printed)
        js = f"render({json.dumps(md)}, {json.dumps(render_config(self.settings))})"
        self.page.loadFinished.connect(lambda ok: self.page.runJavaScript(js) if ok else
                                       self.finished.emit(False, "falha ao carregar o motor de exportação"))
        self._tries = 0
        self.poll = QTimer(self, interval=200, timeout=self._check_ready)
        self.page.loadFinished.connect(lambda ok: self.poll.start() if ok else None)
        self.page.setUrl(QUrl.fromLocalFile(str(EDITOR_DIR / "export.html")))

    def _check_ready(self):
        self._tries += 1
        if self._tries > 100:
            self.poll.stop()
            self.finished.emit(False, "tempo esgotado ao montar o documento")
            return
        self.page.runJavaScript("window.exportReady === true", 0, self._ready_answer)

    def _ready_answer(self, ready):
        if not ready or not self.poll.isActive():
            return
        self.poll.stop()
        if self.fmt == "pdf":
            self.page.printToPdf(self.out, self.page_layout())
        else:
            self.page.runJavaScript("document.getElementById('out').innerHTML", 0, self._got_html)

    def page_layout(self):
        st = self.settings
        size = PAPERS.get(st["export_paper"], PAPERS["A4"])[0]
        orient = QPageLayout.Landscape if st["export_orientation"] == "landscape" else QPageLayout.Portrait
        margins = QMarginsF(st["export_margin_left"], st["export_margin_top"],
                            st["export_margin_right"], st["export_margin_bottom"])
        return QPageLayout(QPageSize(size), orient, margins, QPageLayout.Millimeter)

    def _printed(self, path, ok):
        self.finished.emit(ok, "" if ok else "não foi possível gravar o PDF")

    def _got_html(self, html):
        try:
            html_to_docx(html or "", self.out, self.settings)
            self.finished.emit(True, "")
        except Exception as e:  # noqa: BLE001
            self.finished.emit(False, str(e))


# ---------------------------------------------------------------------------
# HTML -> .docx
# ---------------------------------------------------------------------------
VOID = {"br", "img", "hr", "input", "meta", "link", "wbr", "source"}


class _Node:
    def __init__(self, tag, attrs=None, parent=None):
        self.tag, self.attrs, self.parent, self.children = tag, dict(attrs or {}), parent, []

    def cls(self):
        return self.attrs.get("class", "") or ""

    def text(self):
        return "".join(c if isinstance(c, str) else c.text() for c in self.children)


class _TreeBuilder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = self.cur = _Node("root")

    def handle_starttag(self, tag, attrs):
        node = _Node(tag, attrs, self.cur)
        self.cur.children.append(node)
        if tag not in VOID:
            self.cur = node

    def handle_endtag(self, tag):
        n = self.cur
        while n is not None and n.tag != tag:
            n = n.parent
        if n is not None and n.parent is not None:
            self.cur = n.parent

    def handle_data(self, data):
        self.cur.children.append(data)


def html_to_docx(html, out_path, settings):
    from docx import Document
    from docx.enum.text import WD_BREAK
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Mm, Pt, RGBColor

    tb = _TreeBuilder(); tb.feed(html)
    doc = Document()
    st = settings
    _, pw, ph = PAPERS.get(st["export_paper"], PAPERS["A4"])
    if st["export_orientation"] == "landscape":
        pw, ph = ph, pw
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Mm(pw), Mm(ph)
    sec.top_margin, sec.bottom_margin = Mm(st["export_margin_top"]), Mm(st["export_margin_bottom"])
    sec.left_margin, sec.right_margin = Mm(st["export_margin_left"]), Mm(st["export_margin_right"])
    usable_mm = pw - st["export_margin_left"] - st["export_margin_right"]
    normal = doc.styles["Normal"]
    normal.font.name = st["note_font"]
    normal.font.size = Pt(st["note_font_size"])
    for lvl, key in ((1, "h1_size"), (2, "h2_size"), (3, "h3_size")):
        hs = doc.styles[f"Heading {lvl}"]
        hs.font.size = Pt(st[key]); hs.font.name = st["note_font"]
        hs.font.color.rgb = RGBColor(0x22, 0x22, 0x22)

    def shade(p, color_hex, border=True):
        ppr = p._p.get_or_add_pPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), color_hex)
        ppr.append(shd)
        if border:
            bdr = OxmlElement("w:pBdr")
            left = OxmlElement("w:left")
            left.set(qn("w:val"), "single"); left.set(qn("w:sz"), "24"); left.set(qn("w:space"), "8")
            left.set(qn("w:color"), border)
            bdr.append(left); ppr.append(bdr)

    def tint(hex_color, a=0.12):
        h = hex_color.lstrip("#")
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
        mix = lambda c: int(255 - (255 - c) * a)
        return f"{mix(r):02X}{mix(g):02X}{mix(b):02X}"

    def image_bytes(src):
        if src.startswith("data:"):
            return base64.b64decode(src.split(",", 1)[1])
        if src.startswith("file:"):
            path = QUrl(src).toLocalFile()
        else:
            path = str(paths.NOTAS / unquote(src))
        return Path(unquote(path)).read_bytes()

    def add_picture(run, src):
        try:
            data = image_bytes(src)
        except Exception:  # noqa: BLE001
            run.add_text(f"[imagem não encontrada: {src}]")
            return
        img = QImage.fromData(data)
        width_mm = usable_mm
        if not img.isNull():
            width_mm = min(usable_mm, img.width() / 96 * 25.4)
        run.add_picture(io.BytesIO(data), width=Mm(width_mm))

    def inline(node, p, fmt):
        for c in node.children:
            if isinstance(c, str):
                if not c:
                    continue
                txt = c if fmt.get("pre") else re.sub(r"\s+", " ", c)
                if not txt:
                    continue
                r = p.add_run(txt)
                r.bold = fmt.get("b"); r.italic = fmt.get("i")
                r.font.strike = fmt.get("s")
                if fmt.get("code"):
                    r.font.name = "Consolas"
                if fmt.get("a"):
                    r.font.color.rgb = RGBColor(0x1A, 0x5C, 0xC8); r.underline = True
                continue
            t, cls = c.tag, c.cls()
            if t == "br":
                p.add_run().add_break()
            elif t == "img":
                add_picture(p.add_run(), c.attrs.get("src", ""))
            elif "katex" in cls.split():
                ann = _find(c, lambda n: n.tag == "annotation")
                p.add_run(f"${ann.text() if ann else c.text()}$").italic = True
            elif t in ("strong", "b") or "callout-title" in cls:
                inline(c, p, {**fmt, "b": True})
            elif t in ("em", "i"):
                inline(c, p, {**fmt, "i": True})
            elif t in ("s", "del", "strike"):
                inline(c, p, {**fmt, "s": True})
            elif t == "code":
                inline(c, p, {**fmt, "code": True})
            elif t == "a":
                inline(c, p, {**fmt, "a": True})
            elif t in ("svg", "script", "style"):
                continue
            else:
                inline(c, p, fmt)

    def para(ctx, style=None):
        p = doc.add_paragraph(style=style)
        if ctx.get("quote"):
            p.paragraph_format.left_indent = Mm(4 + 6 * (ctx["qlevel"] - 1))
            shade(p, tint(ctx["quote"]), border=ctx["quote"].lstrip("#"))
        return p

    def has_block(node):
        return any(not isinstance(c, str) and c.tag in ("p", "ul", "ol", "pre", "blockquote", "table", "div",
                                                         "h1", "h2", "h3", "h4", "h5", "h6")
                   for c in node.children)

    def block(node, ctx):
        for c in node.children:
            if isinstance(c, str):
                if c.strip():
                    para(ctx).add_run(c.strip())
                continue
            t, cls = c.tag, c.cls()
            if t in ("h1", "h2", "h3", "h4", "h5", "h6"):
                p = doc.add_heading(level=int(t[1]))
                inline(c, p, {})
            elif t == "p":
                inline(c, para(ctx), {})
            elif t == "blockquote":
                color = c.attrs.get("data-color") or "#9e9e9e"
                block(c, {**ctx, "quote": color, "qlevel": ctx.get("qlevel", 0) + 1})
            elif t in ("ul", "ol"):
                level = ctx.get("list", 0) + 1
                base = "List Bullet" if t == "ul" else "List Number"
                style = base if level == 1 else f"{base} {min(level, 3)}"
                for li in c.children:
                    if isinstance(li, str) or li.tag != "li":
                        continue
                    p = para(ctx, style)
                    if has_block(li):
                        first = True
                        for sub in li.children:
                            if isinstance(sub, str):
                                if sub.strip():
                                    p.add_run(re.sub(r"\s+", " ", sub).lstrip() if not p.text else
                                              re.sub(r"\s+", " ", sub))
                            elif sub.tag in ("strong", "b", "em", "i", "code", "a", "s", "del", "span", "img", "br"):
                                inline(_wrap(sub), p, {})
                            elif sub.tag in ("ul", "ol"):
                                block(_wrap(sub), {**ctx, "list": level})
                            elif sub.tag == "p" and first:
                                inline(sub, p, {}); first = False
                            elif sub.tag == "p":
                                inline(sub, para(ctx), {})
                            else:
                                inline(sub, p, {})
                    else:
                        inline(li, p, {})
            elif t == "pre":
                p = para(ctx)
                shade(p, "F2F2F2", border=False)
                code = c.text().rstrip("\n")
                lang = _find(c, lambda n: n.tag == "code")
                if lang is not None and "mermaid-diagrama" in lang.cls():
                    p.add_run("Diagrama Mermaid (veja na nota ou no PDF exportado):").italic = True
                    p.add_run().add_break()
                r = p.add_run(code); r.font.name = "Consolas"; r.font.size = Pt(9)
            elif t == "table":
                rows = [r for r in _iter(c) if r.tag == "tr"]
                if not rows:
                    continue
                ncols = max(len([x for x in r.children if not isinstance(x, str) and x.tag in ("td", "th")])
                            for r in rows)
                table = doc.add_table(rows=len(rows), cols=ncols)
                table.style = "Table Grid"
                for ri, r in enumerate(rows):
                    cells = [x for x in r.children if not isinstance(x, str) and x.tag in ("td", "th")]
                    for ci, cell in enumerate(cells):
                        p = table.cell(ri, ci).paragraphs[0]
                        inline(cell, p, {"b": cell.tag == "th"})
            elif t == "hr":
                p = doc.add_paragraph()
                ppr = p._p.get_or_add_pPr()
                bdr = OxmlElement("w:pBdr"); bottom = OxmlElement("w:bottom")
                bottom.set(qn("w:val"), "single"); bottom.set(qn("w:sz"), "6"); bottom.set(qn("w:color"), "999999")
                bdr.append(bottom); ppr.append(bdr)
            elif t == "div" and "page-break" in cls:
                doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
            elif t == "img":
                add_picture(para(ctx).add_run(), c.attrs.get("src", ""))
            elif t in ("script", "style", "svg"):
                continue
            elif has_block(c):
                block(c, ctx)
            elif c.text().strip() or _find(c, lambda n: n.tag == "img"):
                inline(c, para(ctx), {})

    block(tb.root, {})
    doc.save(out_path)


def _wrap(node):
    w = _Node("div"); w.children = [node]; return w


def _iter(node):
    for c in node.children:
        if not isinstance(c, str):
            yield c
            yield from _iter(c)


def _find(node, pred):
    for n in _iter(node):
        if pred(n):
            return n
    return None
