"""Gera MANUAL.pdf a partir de MANUAL.md, com capa, sumário com páginas e diagramação própria.

Precisa de pandoc e WeasyPrint (pip install weasyprint). Rode na raiz do projeto:

    python tools/manual/gerar_pdf.py
"""
import html
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from pdfexplorer import __copyright__, __url__, __version__  # noqa: E402


def md_to_html(md):
    out = subprocess.run(["pandoc", "-f", "gfm", "-t", "html5", "--no-highlight"], input=md.encode("utf-8"),
                         capture_output=True, check=True)
    return out.stdout.decode("utf-8")


def figures(h):
    """<p><img></p> + <p class="legenda"> viram <figure> com legenda; menus e diálogos pequenos ficam menores."""
    def fig(m):
        src, cap = m.group(1), m.group(2)
        try:
            from PySide6.QtGui import QImageReader
            w = QImageReader(str(ROOT / html.unescape(src))).size().width()
        except Exception:  # noqa: BLE001
            w = 1000
        cls = "pequena" if w < 420 else "media" if w < 800 else ""
        cap = re.sub(r"^(Figura \d+\.)", r"<b>\1</b>", cap)
        return f'<figure class="{cls}"><img src="{src}" alt=""/><figcaption>{cap}</figcaption></figure>'
    return re.sub(r'<p><img src="([^"]+)"[^>]*/?></p>\s*<p class="legenda">(.*?)</p>', fig, h, flags=re.S)


def number_chapters(h):
    def rep(m):
        attrs, text = m.group(1), m.group(2)
        n = re.match(r"(\d+)\.\s+(.*)", text, re.S)
        if not n:
            return m.group(0)
        titulo = html.escape(re.sub(r"<[^>]+>", "", n.group(2)).strip(), quote=True)
        return (f'<h2{attrs} data-cab="Capítulo {n.group(1)} · {titulo}" data-marca="{n.group(1)}. {titulo}">'
                f'<span class="num">Capítulo {n.group(1)}</span>{n.group(2)}</h2>')
    return re.sub(r"<h2([^>]*)>(.*?)</h2>", rep, h, flags=re.S)


def toc(h):
    items = []
    for lvl, hid, text in re.findall(r'<h([23]) id="([^"]+)"[^>]*>(.*?)</h\1>', h, flags=re.S):
        text = re.sub(r'<span class="num">Capítulo (\d+)</span>', r"\1. ", text)
        text = re.sub(r"<[^>]+>", "", text).strip()
        items.append(f'<li class="n{lvl}"><a href="#{hid}">{text}</a></li>')
    items.insert(0, '<li class="n2"><a href="#apresentacao">Apresentação</a></li>')
    return '<section class="sumario"><h1>Sumário</h1><ol>' + "".join(items) + "</ol></section>"


def main():
    md = (ROOT / "MANUAL.md").read_text(encoding="utf-8")
    # o começo do .md (título, versão, apresentação e sumário em links) é refeito na capa e no sumário do PDF
    head, rest = md.split("\n## Sumário", 1)
    body_md = rest.split("\n---\n", 1)[1]
    intro_md = head.split("\n", 1)[1]
    intro_md = "\n".join(l for l in intro_md.split("\n") if not l.startswith("**Versão") and
                         not l.startswith("Direitos autorais") and not l.startswith("Código e downloads"))
    body = number_chapters(figures(md_to_html(body_md)))
    intro = figures(md_to_html(intro_md.replace("\n---\n", "\n")))
    year = __copyright__.split()[1]
    doc = f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Manual de uso do pdf-explorer {__version__}</title>
<meta name="author" content="Prof. Dr Márcio Andrei Guimarães">
<meta name="description" content="Manual de uso do pdf-explorer, versão {__version__}">
<meta name="keywords" content="pdf-explorer, manual, PDF, Zotero, anotações, OCR, ABNT">
<link rel="stylesheet" href="{(HERE / 'manual.css').as_uri()}"></head><body>
<section class="capa">
  <div class="faixa"></div>
  <div class="topo">
    <div class="marca"><img src="src/pdfexplorer/icons/app.png"> pdf-explorer</div>
    <h1>Manual<br>de uso</h1>
    <p class="sub">Gerenciador portátil de PDFs acadêmicos para Windows: biblioteca, leitura, anotações, notas,
    citações, voz e IA local.</p>
  </div>
  <div class="tela"><img src="manual/imagens/visao-geral.png"></div>
  <div class="rodape"><span class="versao">Versão {__version__}</span><br>
    <b>Prof. Dr Márcio Andrei Guimarães</b><br>
    {__copyright__} · Licença GNU AGPL-3.0<br>{__url__.removeprefix('https://')}</div>
</section>
<section class="rosto">
  <h3>pdf-explorer · Manual de uso · versão {__version__}</h3>
  <p>Direitos autorais {__copyright__}.</p>
  <p>O pdf-explorer é software livre, distribuído sob a GNU Affero General Public License, versão 3
  (AGPL-3.0). Você pode usar, copiar, estudar, modificar e redistribuir o programa, mantendo este aviso de
  direitos autorais e a mesma licença. O programa é distribuído sem nenhuma garantia.</p>
  <p>Código-fonte, versões e este manual: {__url__}</p>
  <p>As capturas de tela usam uma biblioteca de exemplo, com artigos e autores fictícios. Os nomes de outros
  programas citados pertencem aos seus donos.</p>
  <p>Dezembro de {year}.</p>
</section>
{toc(body)}
<section class="apresentacao"><h2 id="apresentacao" data-cab="Apresentação" data-marca="Apresentação">Apresentação</h2>{intro}
<div class="caixa-versao"><b>Versão deste manual:</b> {__version__} · <b>Direitos autorais:</b> {__copyright__} ·
<b>Licença:</b> AGPL-3.0 · <b>Download:</b> {__url__.removeprefix('https://')}/releases</div></section>
{body}
</body></html>"""
    (HERE / "_manual.html").write_text(doc, encoding="utf-8")
    from weasyprint import HTML
    HTML(string=doc, base_url=str(ROOT) + "/").write_pdf(str(ROOT / "MANUAL.pdf"))
    (HERE / "_manual.html").unlink()
    print("MANUAL.pdf gerado")


if __name__ == "__main__":
    main()
