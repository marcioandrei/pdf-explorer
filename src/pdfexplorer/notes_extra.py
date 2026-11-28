"""Recursos extras das notas: cores dos callouts por categoria, anotações do PDF na nota e modelos."""
import unicodedata
from datetime import datetime

from . import cite

KIND_TITLES = {"highlight": "Destaque", "underline": "Sublinhado", "box": "Área",
               "draw": "Desenho", "sticky": "Nota adesiva"}


def slug(name):
    """'Método' -> 'metodo' (usado como tipo do callout: > [!metodo])."""
    s = unicodedata.normalize("NFD", (name or "").lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = "".join(c if c.isalnum() else "-" for c in s).strip("-")
    while "--" in s:
        s = s.replace("--", "-")
    return s or "nota"


def callout_colors(settings):
    """Cor de cada tipo de callout: os dois tipos das configurações e uma por categoria de anotação."""
    colors = {slug(c["name"]): c["color"] for c in settings["annot_categories"]}
    colors[(settings["callout_text_type"] or "quote").lower()] = settings["callout_text_color"]
    colors[(settings["callout_area_type"] or "figure").lower()] = settings["callout_area_color"]
    return colors


# ---------------------------------------------------------------------------
# Anotações do PDF -> nota
# ---------------------------------------------------------------------------
def _link(pdf_id, page, rect):
    from .note_panel import pdf_link
    return pdf_link({"pdf": pdf_id, "page": page + 1, "rect": rect})


def annotations_markdown(row, annots, group_by, style, bounds, image_for):
    """Monta o bloco de Markdown com as anotações.

    group_by: "page" | "category"; style: citação no título ("none", "abnt", ...);
    bounds(a) -> retângulo da anotação; image_for(a) -> caminho relativo da imagem (áreas) ou "".
    """
    has_authors = bool(cite.split_authors(row["authors"]))

    def title(a):
        where = (cite.in_text(row, style, a["page"] + 1) if style != "none" and has_authors
                 else f"p. {a['page'] + 1}")
        return f"{KIND_TITLES.get(a['kind'], 'Anotação')} ({where})"

    def block(a):
        url = _link(row["id"], a["page"], [round(x, 1) for x in bounds(a)])
        ctype = slug(a["category"]) if a["category"] else "nota"
        lines = [f"> [!{ctype}] [{title(a)}]({url})"]
        body = []
        if a["kind"] == "box":
            img = image_for(a)
            if img:
                body.append(f"![{a['category'] or 'área'}]({img})")
        if a["text"] and a["kind"] != "sticky":
            body += a["text"].split("\n")
        if a["comment"]:
            if body:
                body.append("")
            body += [f"*{line}*" if line.strip() and a["kind"] != "sticky" else line
                     for line in a["comment"].split("\n")]
        lines += [f"> {l}" if l else ">" for l in body]
        return "\n".join(lines)

    out = [f"## Anotações do PDF ({datetime.now().strftime('%d/%m/%Y')})"]
    if group_by == "category":
        cats = []
        for a in annots:
            if a["category"] not in cats:
                cats.append(a["category"])
        for c in cats:
            out.append(f"### {c or 'Sem categoria'}")
            out += [block(a) for a in annots if a["category"] == c]
    else:
        pages = sorted({a["page"] for a in annots})
        for p in pages:
            out.append(f"### Página {p + 1}")
            out += [block(a) for a in annots if a["page"] == p]
    return "\n\n".join(out)


# ---------------------------------------------------------------------------
# Modelos de nota
# ---------------------------------------------------------------------------
DEFAULT_TEMPLATES = [
    {"name": "Livre", "body": ""},
    {"name": "Fichamento", "body": (
        "## Referência\n\n{referencia}\n\n"
        "## Objetivo do texto\n\n\n\n"
        "## Metodologia\n\n\n\n"
        "## Principais ideias\n\n- \n\n"
        "## Citações relevantes\n\n\n\n"
        "## Comentários pessoais\n\n")},
    {"name": "Resenha", "body": (
        "## Referência\n\n{referencia}\n\n"
        "## Sobre o(s) autor(es)\n\n\n\n"
        "## Resumo da obra\n\n\n\n"
        "## Análise crítica\n\n\n\n"
        "## Conclusão e indicação\n\n")},
]

PLACEHOLDERS = [("{titulo}", "título"), ("{autores}", "autores"), ("{ano}", "ano"), ("{revista}", "revista ou livro"),
                ("{doi}", "DOI"), ("{referencia}", "referência ABNT"), ("{referencia_apa}", "referência APA"),
                ("{citacao}", "citação curta, ex.: (Silva, 2020)"), ("{data}", "data de hoje")]


def render_template(body, row):
    if not body:
        return ""
    values = {
        "{titulo}": row["title"] or row["filename"], "{autores}": row["authors"] or "",
        "{ano}": row["year"] or "", "{revista}": row["journal"] or "", "{doi}": row["doi"] or "",
        "{data}": datetime.now().strftime("%d/%m/%Y"),
    }
    if "{referencia}" in body:
        values["{referencia}"] = cite.reference(row, "abnt")[0]
    if "{referencia_apa}" in body:
        values["{referencia_apa}"] = cite.reference(row, "apa")[0]
    if "{citacao}" in body:
        values["{citacao}"] = f"({cite.in_text(row, 'abnt')})" if cite.split_authors(row["authors"]) else ""
    for k, v in values.items():
        body = body.replace(k, v)
    return body


def templates(settings):
    return settings["note_templates"] or DEFAULT_TEMPLATES
