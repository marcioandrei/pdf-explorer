"""Metadados pela internet: acha o DOI no PDF e consulta o Crossref (api.crossref.org).

Só o DOI (ou o título, na busca por título) é enviado ao Crossref; nada do conteúdo do PDF sai do computador.
A consulta roda numa thread separada para a janela não travar.
"""
import html
import json
import re
import urllib.parse
import urllib.request

from PySide6.QtCore import QThread, Signal

USER_AGENT = "pdf-explorer/1.0 (gerenciador pessoal de PDFs)"
API = "https://api.crossref.org/works"
DOI_RE = re.compile(r"\b(10\.\d{4,9}/[^\s\"<>{}|\\^`]+)", re.I)

CROSSREF_TYPES = {"journal-article": "article", "book": "book", "monograph": "book", "edited-book": "book",
                  "reference-book": "book", "book-chapter": "chapter", "book-section": "chapter",
                  "book-part": "chapter", "proceedings-article": "conference", "dissertation": "thesis",
                  "report": "report", "posted-content": "other"}


def clean_doi(text):
    """Extrai um DOI de um texto, link (doi.org/...) ou campo."""
    if not text:
        return ""
    text = urllib.parse.unquote(str(text))
    m = DOI_RE.search(text)
    if not m:
        return ""
    doi = m.group(1).rstrip(".,;:)]}'\"")
    # parênteses só ficam se estiverem equilibrados (há DOIs com parênteses)
    while doi.count("(") < doi.count(")") and doi.endswith(")"):
        doi = doi[:-1]
    return doi


def find_doi(texts):
    """Procura o primeiro DOI nos textos dados (primeiras páginas, metadados do PDF)."""
    for t in texts:
        if not t:
            continue
        # junta DOIs quebrados no fim da linha ("10.1016/j.\nxyz.2020")
        joined = re.sub(r"(10\.\d{4,9}/\S*?)-?\n(\S)", r"\1\2", t)
        doi = clean_doi(re.sub(r"(?i)doi\s*:\s*", " ", joined))
        if doi:
            return doi
    return ""


def doi_from_pdf(path, first_pages=2):
    import pymupdf
    try:
        with pymupdf.open(str(path)) as doc:
            m = doc.metadata or {}
            texts = [m.get("subject", ""), m.get("keywords", ""), m.get("title", "")]
            texts += [doc[i].get_text("text") for i in range(min(first_pages, doc.page_count))]
    except Exception:  # noqa: BLE001
        return ""
    return find_doi(texts)


def _get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _strip_tags(text):
    text = re.sub(r"<jats:title>.*?</jats:title>", "", text or "", flags=re.S)
    return html.unescape(re.sub(r"<[^>]+>", " ", text)).strip()


def parse_work(msg):
    """Converte um registro do Crossref para os campos do pdf-explorer."""
    def first(key):
        v = msg.get(key) or []
        return (v[0] if isinstance(v, list) and v else v if isinstance(v, str) else "") or ""

    authors = []
    for a in msg.get("author", []) or []:
        fam, giv = a.get("family", ""), a.get("given", "")
        if fam:
            authors.append(f"{fam}, {giv}".rstrip(", "))
        elif a.get("name"):
            authors.append(a["name"])
    year = ""
    for key in ("published-print", "issued", "published-online", "published", "created"):
        parts = ((msg.get(key) or {}).get("date-parts") or [[None]])[0]
        if parts and parts[0]:
            year = str(parts[0])
            break
    container = first("container-title")
    title = " ".join(first("title").split())
    sub = first("subtitle")
    if sub and sub.lower() not in title.lower():
        title = f"{title}: {sub}"
    return {
        "title": title,
        "authors": "; ".join(authors),
        "journal": container,
        "year": year,
        "doi": msg.get("DOI", ""),
        "abstract": " ".join(_strip_tags(msg.get("abstract", "")).split()),
        "volume": msg.get("volume", "") or "",
        "issue": msg.get("issue", "") or "",
        "page_range": (msg.get("page", "") or "").replace("--", "-"),
        "publisher": msg.get("publisher", "") or "",
        "item_type": CROSSREF_TYPES.get(msg.get("type", ""), "other"),
        "url": msg.get("URL", "") or "",
    }


def fetch_doi(doi):
    data = _get(f"{API}/{urllib.parse.quote(doi, safe='/')}")
    return parse_work(data.get("message") or {})


def search_title(title, author="", rows=5):
    q = {"query.bibliographic": " ".join(x for x in (title, author) if x), "rows": rows}
    data = _get(f"{API}?{urllib.parse.urlencode(q)}")
    return [parse_work(it) for it in (data.get("message") or {}).get("items", [])]


class LookupThread(QThread):
    """Consulta vários DOIs em sequência. jobs: [(id do PDF, doi)]."""
    found = Signal(int, dict)        # id do PDF, metadados
    failed = Signal(int, str)        # id do PDF, motivo
    progress = Signal(int, int)

    def __init__(self, jobs, parent=None):
        super().__init__(parent)
        self.jobs = list(jobs)
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        for n, (pdf_id, doi) in enumerate(self.jobs):
            if self._stop:
                break
            try:
                self.found.emit(pdf_id, fetch_doi(doi))
            except Exception as e:  # noqa: BLE001
                self.failed.emit(pdf_id, _reason(e))
            self.progress.emit(n + 1, len(self.jobs))


class TitleSearchThread(QThread):
    done = Signal(list, str)          # candidatos, erro

    def __init__(self, title, author, parent=None):
        super().__init__(parent)
        self.title, self.author = title, author

    def run(self):
        try:
            self.done.emit(search_title(self.title, self.author), "")
        except Exception as e:  # noqa: BLE001
            self.done.emit([], _reason(e))


def _reason(e):
    import urllib.error
    if isinstance(e, urllib.error.HTTPError):
        return "DOI não encontrado no Crossref" if e.code == 404 else f"o Crossref respondeu com erro {e.code}"
    if isinstance(e, (urllib.error.URLError, TimeoutError, OSError)):
        return "sem conexão com a internet (ou o Crossref não respondeu)"
    return str(e)
