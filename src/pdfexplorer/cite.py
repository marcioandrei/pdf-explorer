"""Referências e citações nos estilos ABNT (NBR 6023:2018 / NBR 10520:2023) e APA (7ª edição).

Cada função devolve o texto com marcação simples: **negrito** e *itálico* em Markdown
(para a nota) e a versão em HTML (para colar no Word com a formatação).
"""
import html
import re

PARTICLES = {"da", "de", "do", "das", "dos", "di", "du", "del", "della", "van", "von", "der", "le", "la", "e"}
SUFFIXES = {"junior", "júnior", "jr", "jr.", "filho", "neto", "sobrinho"}


def split_authors(text):
    """'Silva, João; Maria Souza' -> [('Silva', 'João'), ('Souza', 'Maria')]."""
    out = []
    for a in re.split(r"\s*;\s*|\s+and\s+|\s*\n\s*", text or ""):
        a = a.strip().strip(",")
        if not a:
            continue
        if "," in a:
            family, given = (x.strip() for x in a.split(",", 1))
        else:
            parts = a.split()
            if len(parts) == 1:
                family, given = parts[0], ""
            else:
                # "João Silva Filho" -> família "Silva Filho"
                k = len(parts) - 1
                if parts[k].lower() in SUFFIXES and k > 1:
                    k -= 1
                family, given = " ".join(parts[k:]), " ".join(parts[:k])
        out.append((family, given))
    return out


def _initials(given, sep=". "):
    names = [n for n in re.split(r"[\s.]+", given or "") if n]
    out = []
    for n in names:
        if n.lower() in PARTICLES:
            continue
        pieces = n.split("-")
        out.append("-".join(p[0].upper() + "." for p in pieces if p))
    return " ".join(out)


def _family_upper(family):
    return family.upper()


def _pages(r):
    return (r["page_range"] or "").replace("--", "-").strip()


def _clean(text):
    return " ".join(str(text or "").split()).rstrip(".")


# ---------------------------------------------------------------------------
# Citação no texto (usada no título dos callouts)
# ---------------------------------------------------------------------------
def in_text(r, style, page=None):
    """Sem parênteses. style:
    abnt     -> Silva; Souza, 2020, p. 5   (NBR 10520:2023, nomes em maiúsculas e minúsculas)
    abnt2002 -> SILVA; SOUZA, 2020, p. 5   (norma antiga, ainda pedida por muitas instituições)
    apa      -> Silva & Souza, 2020, p. 5"""
    authors = split_authors(r["authors"])
    year = r["year"] or "s.d."
    if not authors:
        word = _clean(r["title"] or "").split(" ")[0]
        who = word.upper() if style == "abnt2002" else word
        if not who:
            return f"p. {page}" if page else ""
    elif style in ("abnt", "abnt2002"):
        fams = [_family_upper(f) if style == "abnt2002" else f for f, _ in authors]
        who = "; ".join(fams) if len(fams) <= 3 else f"{fams[0]} et al."
    else:
        fams = [f for f, _ in authors]
        who = fams[0] if len(fams) == 1 else f"{fams[0]} & {fams[1]}" if len(fams) == 2 else f"{fams[0]} et al."
    s = f"{who}, {year}"
    if page:
        s += f", p. {page}"
    return s


# ---------------------------------------------------------------------------
# Referência completa
# ---------------------------------------------------------------------------
def _abnt_authors(authors):
    names = [f"{_family_upper(f)}, {g}".rstrip(", ") for f, g in authors]
    if len(names) > 3:
        return f"{names[0]} et al."
    return "; ".join(names)


def reference_abnt(r):
    """Devolve (markdown, html)."""
    authors = split_authors(r["authors"])
    kind = r["item_type"] or ("article" if r["journal"] else "other")
    title = _clean(r["title"] or r["filename"])
    year = r["year"] or "[s.d.]"
    parts_md, parts_html = [], []

    def add(md, h=None):
        parts_md.append(md)
        parts_html.append(h if h is not None else html.escape(md))

    who = _abnt_authors(authors)
    if who:
        add(who.rstrip(".") + ".")
    if kind in ("book", "thesis", "report"):
        add(f"**{title}**.", f"<b>{html.escape(title)}</b>.")
        tail = ", ".join(x for x in (_clean(r["publisher"]), year) if x)
        add(tail + ".")
    elif kind in ("chapter", "conference"):
        add(f"{title}.")
        if r["journal"]:
            prefix = "In: " if kind == "chapter" else "In: "
            add(f"{prefix}**{_clean(r['journal'])}**.", f"{prefix}<b>{html.escape(_clean(r['journal']))}</b>.")
        tail = ", ".join(x for x in (_clean(r["publisher"]), year, f"p. {_pages(r)}" if _pages(r) else "") if x)
        add(tail + ".")
    else:   # artigo e demais
        add(f"{title}.")
        bits = []
        if r["volume"]:
            bits.append(f"v. {r['volume']}")
        if r["issue"]:
            bits.append(f"n. {r['issue']}")
        if _pages(r):
            bits.append(f"p. {_pages(r)}")
        bits.append(year)
        if r["journal"]:
            j = _clean(r["journal"])
            add(f"**{j}**, " + ", ".join(bits) + ".", f"<b>{html.escape(j)}</b>, " + html.escape(", ".join(bits)) + ".")
        else:
            add(", ".join(bits) + ".")
    if r["doi"]:
        add(f"DOI: {r['doi']}.")
    elif r["url"]:
        add(f"Disponível em: {r['url']}.")
    return " ".join(parts_md), " ".join(parts_html)


def _apa_authors(authors):
    names = []
    for f, g in authors:
        ini = _initials(g)
        names.append(f"{f}, {ini}" if ini else f)
    if not names:
        return ""
    if len(names) == 1:
        return names[0]
    if len(names) <= 20:
        return ", ".join(names[:-1]) + ", & " + names[-1]
    return ", ".join(names[:19]) + ", . . . " + names[-1]


def reference_apa(r):
    """Devolve (markdown, html)."""
    authors = split_authors(r["authors"])
    kind = r["item_type"] or ("article" if r["journal"] else "other")
    title = _clean(r["title"] or r["filename"])
    year = r["year"] or "s.d."
    who = _apa_authors(authors)
    md, h = [], []
    if who:
        md.append(f"{who.rstrip('.')}." if not who.endswith(".") else who)
        h.append(html.escape(md[-1]))
        md.append(f"({year}).")
    else:
        md.append(f"({year}).")
    h.append(html.escape(md[-1]))
    if kind in ("book", "thesis", "report"):
        md.append(f"*{title}*.")
        h.append(f"<i>{html.escape(title)}</i>.")
        if r["publisher"]:
            md.append(f"{_clean(r['publisher'])}.")
            h.append(html.escape(md[-1]))
    elif kind in ("chapter", "conference"):
        md.append(f"{title}.")
        h.append(html.escape(md[-1]))
        if r["journal"]:
            pg = f" (pp. {_pages(r)})" if _pages(r) else ""
            md.append(f"In *{_clean(r['journal'])}*{pg}.")
            h.append(f"In <i>{html.escape(_clean(r['journal']))}</i>{html.escape(pg)}.")
        if r["publisher"]:
            md.append(f"{_clean(r['publisher'])}.")
            h.append(html.escape(md[-1]))
    else:
        md.append(f"{title}.")
        h.append(html.escape(md[-1]))
        if r["journal"]:
            j = _clean(r["journal"])
            vol = f", *{r['volume']}*" if r["volume"] else ""
            vol_h = f", <i>{html.escape(r['volume'])}</i>" if r["volume"] else ""
            iss = f"({r['issue']})" if r["issue"] else ""
            pg = f", {_pages(r).replace('-', '–')}" if _pages(r) else ""
            md.append(f"*{j}*{vol}{iss}{pg}.")
            h.append(f"<i>{html.escape(j)}</i>{vol_h}{html.escape(iss + pg)}.")
    if r["doi"]:
        link = f"https://doi.org/{r['doi']}"
        md.append(link); h.append(html.escape(link))
    elif r["url"]:
        md.append(r["url"]); h.append(html.escape(r["url"]))
    return " ".join(md), " ".join(h)


def reference(r, style):
    return reference_apa(r) if style == "apa" else reference_abnt(r)


def sort_key(r):
    authors = split_authors(r["authors"])
    first = authors[0][0] if authors else (r["title"] or "")
    return (first.lower(), r["year"] or "", (r["title"] or "").lower())


def references(rows, style):
    """Lista em ordem alfabética, como pedem a ABNT e a APA. Devolve (markdown, html, texto)."""
    refs = [reference(r, style) for r in sorted(rows, key=sort_key)]
    md = "\n\n".join(m for m, _ in refs)
    h = "".join(f"<p>{x}</p>" for _, x in refs)
    plain = "\n\n".join(re.sub(r"\*\*?([^*]+)\*\*?", r"\1", m) for m, _ in refs)
    return md, h, plain
