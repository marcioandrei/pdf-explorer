"""Importação e exportação de referências: .ris e .csv (painel D)."""
import csv
import io
import os
import re
from pathlib import Path
from urllib.parse import unquote, urlparse

from . import paths

FIELDS = ("title", "authors", "journal", "year", "doi", "abstract",
          "volume", "issue", "page_range", "publisher", "item_type", "url")

# Tipo do documento: RIS <-> interno <-> BibTeX
RIS_TYPES = {"JOUR": "article", "JFULL": "article", "EJOUR": "article", "MGZN": "article", "NEWS": "article",
             "BOOK": "book", "EBOOK": "book", "EDBOOK": "book", "CHAP": "chapter", "ECHAP": "chapter",
             "THES": "thesis", "CONF": "conference", "CPAPER": "conference", "RPRT": "report"}
TYPE_TO_RIS = {"article": "JOUR", "book": "BOOK", "chapter": "CHAP", "thesis": "THES",
               "conference": "CPAPER", "report": "RPRT", "other": "GEN"}
TYPE_LABELS = [("article", "Artigo"), ("book", "Livro"), ("chapter", "Capítulo de livro"),
               ("thesis", "Tese ou dissertação"), ("conference", "Trabalho em evento"),
               ("report", "Relatório"), ("other", "Outro")]

# ---------------------------------------------------------------------------
# RIS
# ---------------------------------------------------------------------------
RIS_LINE = re.compile(r"^([A-Z][A-Z0-9])  -\s?(.*)$")


def parse_ris(text):
    records, cur = [], None
    for raw in text.splitlines():
        line = raw.rstrip("\r")
        m = RIS_LINE.match(line)
        if not m:
            if cur is not None and line.strip() and cur.get("_last"):
                cur[cur["_last"]][-1] += " " + line.strip()
            continue
        tag, value = m.group(1), m.group(2).strip()
        if tag == "TY":
            cur = {"_last": None, "TY": [value]}
            continue
        if cur is None:
            continue
        if tag == "ER":
            records.append(_ris_to_record(cur))
            cur = None
            continue
        cur.setdefault(tag, []).append(value)
        cur["_last"] = tag
    if cur:
        records.append(_ris_to_record(cur))
    return records


def _first(d, *tags):
    for t in tags:
        if d.get(t):
            return d[t][0]
    return ""


def _ris_to_record(d):
    year = _first(d, "PY", "Y1", "DA")
    m = re.search(r"(1[5-9]\d\d|20\d\d)", year)
    files = []
    for t in ("L1", "L2", "L4", "UR", "LK", "M1"):
        for v in d.get(t, []):
            for part in re.split(r";\s*", v):
                if part.lower().split("?")[0].endswith(".pdf"):
                    files.append(part)
    return {
        "title": _first(d, "TI", "T1", "CT", "BT"),
        "authors": "; ".join(d.get("AU", []) or d.get("A1", []) or d.get("A2", [])),
        "journal": _first(d, "JO", "JF", "T2", "JA", "J2", "PB"),
        "year": m.group(1) if m else "",
        "doi": re.sub(r"^https?://(dx\.)?doi\.org/", "", _first(d, "DO")),
        "abstract": _first(d, "AB", "N2"),
        "volume": _first(d, "VL"),
        "issue": _first(d, "IS"),
        "page_range": "-".join(x for x in (_first(d, "SP"), _first(d, "EP")) if x),
        "publisher": _first(d, "PB"),
        "item_type": RIS_TYPES.get(_first(d, "TY").upper(), "other" if _first(d, "TY") else ""),
        "url": next((u for u in d.get("UR", []) if u.lower().startswith("http") and not u.lower().endswith(".pdf")), ""),
        "tags": [k for v in d.get("KW", []) for k in re.split(r"[;,]\s*", v) if k.strip()],
        "files": files,
    }


def resolve_file(ref, base_dir):
    """Encontra no disco o PDF citado no .ris/.csv (caminho absoluto, file://, relativo, internal-pdf://)."""
    if not ref:
        return None
    ref = ref.strip().strip('"')
    if ref.lower().startswith("file:"):
        u = urlparse(ref)
        p = unquote(u.path)
        if re.match(r"^/[A-Za-z]:", p):
            p = p[1:]
        ref = (u.netloc and f"//{u.netloc}{p}") or p
    elif ref.lower().startswith("internal-pdf://"):
        ref = unquote(ref[len("internal-pdf://"):])
        cands = list(Path(base_dir).glob("*.Data/PDF/" + ref)) + list(Path(base_dir).glob("*.Data/PDF/*/" + Path(ref).name))
        return str(cands[0]) if cands else None
    elif ref.lower().startswith(("http://", "https://")):
        return None
    p = Path(unquote(ref))
    if not p.is_absolute():
        p = Path(base_dir) / p
    return str(p) if p.is_file() else None


# ---------------------------------------------------------------------------
# CSV
# ---------------------------------------------------------------------------
CSV_ALIASES = {
    "title": ("title", "titulo", "título", "ti"),
    "authors": ("authors", "author", "autor", "autores", "autor(es)", "au"),
    "journal": ("journal", "revista", "publication title", "periódico", "periodico", "source", "jo"),
    "year": ("year", "ano", "publication year", "py", "date"),
    "doi": ("doi",),
    "abstract": ("abstract", "resumo", "abstract note"),
    "volume": ("volume", "vol", "vl"),
    "issue": ("issue", "número", "numero", "n.", "is"),
    "page_range": ("pages", "páginas", "paginas", "pp", "sp"),
    "publisher": ("publisher", "editora", "pb"),
    "item_type": ("item type", "tipo", "type", "ty"),
    "url": ("url", "link", "ur"),
    "tags": ("tags", "keywords", "manual tags", "palavras-chave", "kw"),
    "files": ("file", "files", "arquivo", "pdf", "file attachments", "caminho"),
}


def parse_csv(path):
    raw = Path(path).read_bytes()
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    mapping = {}
    for col in reader.fieldnames or []:
        key = col.strip().lower()
        for field, aliases in CSV_ALIASES.items():
            if key in aliases and field not in mapping:
                mapping[field] = col
    records = []
    for row in reader:
        rec = {f: (row.get(mapping[f]) or "").strip() if f in mapping else "" for f in FIELDS}
        m = re.search(r"(1[5-9]\d\d|20\d\d)", rec["year"])
        rec["year"] = m.group(1) if m else ""
        rec["tags"] = [t.strip() for t in re.split(r"[;,]", row.get(mapping.get("tags", ""), "") or "") if t.strip()]
        rec["files"] = [f.strip() for f in re.split(r";\s*", row.get(mapping.get("files", ""), "") or "") if f.strip()]
        if any(rec[f] for f in FIELDS) or rec["files"]:
            records.append(rec)
    return records


# ---------------------------------------------------------------------------
# Aplicar no catálogo
# ---------------------------------------------------------------------------
def apply_metadata(db, pdf_id, rec, overwrite=False):
    """Aplica os metadados do arquivo. PDFs recém-importados recebem tudo (overwrite);
    PDFs que já estavam no catálogo só têm os campos vazios preenchidos."""
    row = db.pdf(pdf_id)
    upd = {}
    for f in FIELDS:
        new = (rec.get(f) or "").strip()
        if not new:
            continue
        old = (row[f] or "").strip()
        if overwrite or not old or (f == "title" and old == Path(row["filename"]).stem) or (f == "authors" and old == "User"):
            upd[f] = new
    if upd:
        db.update_pdf(pdf_id, **upd)
    for t in rec.get("tags", []):
        db.add_tag(pdf_id, t)
    return bool(upd)


def import_records(db, records, base_dir, import_pdfs, pdf_mode, folder_id, parent):
    """Importa referências. Retorna um resumo com contagens e erros."""
    from .importer import StepProgress, import_files
    summary = {"pdfs": 0, "updated": 0, "unmatched": [], "errors": []}
    rec_files = []
    prog = StepProgress(parent, "Procurando os PDFs citados...", len(records))
    for rec in records:
        prog.step(rec.get("title") or "")
        files = [f for f in (resolve_file(ref, base_dir) for ref in rec.get("files", [])) if f]
        rec_files.append(str(Path(files[0])) if files else None)
    prog.close()
    mapping = {}
    to_import = [f for f in dict.fromkeys(rec_files) if f] if import_pdfs else []
    known_before = {r["id"] for r in db.pdfs()}
    if to_import:
        before = db.count_all()
        _ids, _existing, errors = import_files(db, to_import, pdf_mode, folder_id, parent, mapping)
        summary["errors"] += errors
        summary["pdfs"] = db.count_all() - before
    prog = StepProgress(parent, "Gravando os metadados...", len(records))
    with db.transaction():
        for rec, f in zip(records, rec_files):
            prog.step(rec.get("title") or "")
            pdf_id = mapping.get(f) if f else None
            if pdf_id is None:
                row = db.find_by_doi_or_title(rec.get("doi", ""), rec.get("title", ""))
                pdf_id = row["id"] if row else None
                if pdf_id and folder_id is not None:
                    db.add_to_folder(folder_id, [pdf_id])
            if pdf_id is None:
                summary["unmatched"].append(rec.get("title") or "(sem título)")
                continue
            if apply_metadata(db, pdf_id, rec, overwrite=pdf_id not in known_before):
                summary["updated"] += 1
    prog.close()
    return summary


# ---------------------------------------------------------------------------
# Exportação
# ---------------------------------------------------------------------------
def export_csv(db, rows, out):
    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Título", "Autor(es)", "Revista", "Ano", "DOI", "Resumo", "Volume", "Número", "Páginas",
                    "Editora", "Tipo", "URL", "Tags", "Pastas", "Arquivo", "Nota"])
        for r in rows:
            w.writerow([r["title"], r["authors"], r["journal"], r["year"], r["doi"], r["abstract"],
                        r["volume"], r["issue"], r["page_range"], r["publisher"], r["item_type"], r["url"],
                        "; ".join(db.tags_of(r["id"])),
                        "; ".join(x["name"] for x in db.folders_of(r["id"])),
                        str(paths.from_store(r["path"])),
                        str(paths.from_store(r["note_file"])) if r["note_file"] else ""])


def export_ris(db, rows, out):
    lines = []
    for r in rows:
        lines.append(f"TY  - {TYPE_TO_RIS.get(r['item_type'] or 'article', 'GEN')}")
        if r["title"]:
            lines.append(f"TI  - {r['title']}")
        for a in re.split(r";\s*", r["authors"] or ""):
            if a.strip():
                lines.append(f"AU  - {a.strip()}")
        for tag, key in (("JO", "journal"), ("PY", "year"), ("DO", "doi"), ("AB", "abstract"),
                         ("VL", "volume"), ("IS", "issue"), ("PB", "publisher"), ("UR", "url")):
            if r[key]:
                lines.append(f"{tag}  - {str(r[key]).replace(chr(10), ' ')}")
        if r["page_range"]:
            sp, _, ep = r["page_range"].partition("-")
            lines.append(f"SP  - {sp.strip()}")
            if ep.strip():
                lines.append(f"EP  - {ep.strip()}")
        for t in db.tags_of(r["id"]):
            lines.append(f"KW  - {t}")
        lines.append(f"L1  - {paths.from_store(r['path'])}")
        lines.append("ER  - ")
        lines.append("")
    Path(out).write_text("\n".join(lines), encoding="utf-8")


# ---------------------------------------------------------------------------
# BibTeX (LaTeX; também importado por Zotero, Mendeley e pelo Word via JabRef)
# ---------------------------------------------------------------------------
BIB_TYPES = {"article": "article", "book": "book", "chapter": "incollection", "thesis": "phdthesis",
             "conference": "inproceedings", "report": "techreport"}


def _bib_escape(text):
    text = " ".join(str(text).split())
    for a, b in (("\\", r"\textbackslash{}"), ("{", r"\{"), ("}", r"\}"), ("&", r"\&"), ("%", r"\%"),
                 ("$", r"\$"), ("#", r"\#"), ("_", r"\_")):
        text = text.replace(a, b)
    return text


def bib_key(r, used):
    from .cite import split_authors
    import unicodedata
    authors = split_authors(r["authors"])
    base = (authors[0][0] if authors else (r["title"] or "ref").split()[0]) + (r["year"] or "")
    base = unicodedata.normalize("NFD", base)
    base = re.sub(r"[^A-Za-z0-9]", "", "".join(c for c in base if not unicodedata.combining(c))).lower() or "ref"
    key, n = base, 0
    while key in used:
        n += 1
        key = base + "abcdefghijklmnopqrstuvwxyz"[(n - 1) % 26] * ((n - 1) // 26 + 1)
    used.add(key)
    return key


def export_bib(db, rows, out):
    from .cite import split_authors
    used, parts = set(), []
    for r in rows:
        kind = BIB_TYPES.get(r["item_type"] or "article", "misc")
        fields = []
        authors = split_authors(r["authors"])
        if authors:
            fields.append(("author", " and ".join(f"{f}, {g}" if g else f for f, g in authors)))
        fields.append(("title", "{" + _bib_escape(r["title"] or r["filename"]) + "}"))
        container = {"article": "journal", "chapter": "booktitle", "conference": "booktitle"}.get(r["item_type"] or "article")
        if container and r["journal"]:
            fields.append((container, r["journal"]))
        if kind == "phdthesis" and r["publisher"]:
            fields.append(("school", r["publisher"]))
        elif kind == "techreport" and r["publisher"]:
            fields.append(("institution", r["publisher"]))
        elif r["publisher"]:
            fields.append(("publisher", r["publisher"]))
        for name, key in (("year", "year"), ("volume", "volume"), ("number", "issue"), ("doi", "doi"), ("url", "url")):
            if r[key]:
                fields.append((name, r[key]))
        if r["page_range"]:
            fields.append(("pages", r["page_range"].replace("-", "--")))
        if r["abstract"]:
            fields.append(("abstract", r["abstract"]))
        tags = db.tags_of(r["id"])
        if tags:
            fields.append(("keywords", ", ".join(tags)))
        fields.append(("file", str(paths.from_store(r["path"]))))
        body = ",\n".join(f"  {k} = {{{v if k == 'title' else _bib_escape(v) if k not in ('url', 'doi', 'file') else v}}}"
                           for k, v in fields)
        parts.append(f"@{kind}{{{bib_key(r, used)},\n{body}\n}}\n")
    Path(out).write_text("\n".join(parts), encoding="utf-8")
