"""Agrupamento dos PDFs por assunto, com um modelo de embeddings do Ollama (ex.: multilingual-e5-large).

1. Cada PDF vira um vetor ("impressão digital" do assunto): média dos embeddings do título com o
   resumo, do começo do texto e de um trecho do meio. Os embeddings ficam guardados no banco
   (tabela ai_vectors), então recalcular é rápido.
2. Os vetores são separados em grupos com k-means (os PDFs de assunto parecido caem juntos).
3. Cada grupo recebe um nome com as palavras mais típicas dele (as que aparecem muito nele e pouco
   nos outros).
"""
import math
import random
import re
import sqlite3

from PySide6.QtCore import QThread, Signal

from . import ai

PALETTE = ["#0e7c7b", "#1f618d", "#9a7d0a", "#6c3483", "#1e8449", "#ca6f1e", "#5d6d7e", "#2e86c1",
           "#117a65", "#884ea0", "#b9770e", "#7d6608", "#148f77", "#5b2c6f", "#a04000"]   # sem vermelho:
# o vermelho é do "PDF aberto agora"

EXTRA_STOP = set("""também ainda sobre entre através assim pode podem forma partir cada mesmo outros outras
outro outra muito muitos maior menor apenas desde onde quando como sendo seja sejam está estão foram será
foram tem têm tinha pela pelo pelas pelos nesta neste nessa nesse dessa desse deste desta isso isto aquele
estudo estudos trabalho artigo pesquisa resultados resultado análise dados autor autores revista volume
número página páginas universidade programa sobre também figura tabela capítulo introdução conclusão
conclusões referências resumo abstract keywords palavras chave journal university http https www doi org
using used based study results paper research analysis data from with this that these those were have
been their which also into within between among about other such more most than they them there where
when while however therefore table figure chapter introduction conclusion references available license
copyright""".split())


_FOLDED_STOP = None
_SPELLING = {}          # palavra sem acento -> {grafia original: vezes}


def _words(text):
    global _FOLDED_STOP
    if _FOLDED_STOP is None:
        _FOLDED_STOP = {ai._fold(w) for w in ai.STOP | EXTRA_STOP}
    for orig in re.findall(r"[^\W\d_]{4,}", (text or "").lower()):
        w = ai._fold(orig)
        if w not in _FOLDED_STOP:
            sp = _SPELLING.setdefault(w, {})
            sp[orig] = sp.get(orig, 0) + 1
            yield w


def _pretty(w):
    sp = _SPELLING.get(w)
    return max(sp, key=sp.get) if sp else w


def passages(con, row, size=1800):
    """Até 3 trechos que representam o PDF: título + resumo, começo do texto e um trecho do meio."""
    head = " ".join(x for x in (row["title"] or row["filename"], row["abstract"] or "") if x).strip()
    pages = [r[0] for r in con.execute(
        "SELECT text FROM search_fts WHERE pdf_id=? AND page>=0 ORDER BY page", (row["id"],))] \
        if _has_fts(con) else []
    if not pages:
        pages = _read_pages(row)
    text = ai._clean("\n".join(pages))
    out = [head[:size]] if head else []
    if text:
        out.append(text[:size])
        if len(text) > size * 3:
            mid = len(text) // 2
            out.append(text[mid:mid + size])
    return [p for p in out if len(p.strip()) > 20] or [row["filename"]]


def _has_fts(con):
    try:
        con.execute("SELECT 1 FROM search_fts LIMIT 1")
        return True
    except sqlite3.OperationalError:
        return False


def _read_pages(row, n=4):
    try:
        import pymupdf
        from . import paths
        with pymupdf.open(str(paths.from_store(row["path"]))) as doc:
            k = doc.page_count
            idx = list(range(min(n, k))) + ([k // 2] if k > n * 2 else [])
            return [doc[i].get_text("text") for i in idx]
    except Exception:  # noqa: BLE001
        return []


def _normalize(v):
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def project(vectors, dims=128, seed=11):
    """Reduz os vetores (1024 números no e5-large) para `dims`, mantendo as semelhanças
    (projeção aleatória esparsa). Deixa o agrupamento muitas vezes mais rápido, sem numpy."""
    d = len(vectors[0])
    if d <= dims:
        return [_normalize(v) for v in vectors]
    rnd = random.Random(seed)
    plan = []
    for _ in range(dims):
        plus, minus = [], []
        for i in range(d):
            x = rnd.random()
            if x < 1 / 6:
                plus.append(i)
            elif x < 1 / 3:
                minus.append(i)
        plan.append((plus, minus))
    return [_normalize([sum(v[i] for i in p) - sum(v[i] for i in m) for p, m in plan]) for v in vectors]


def silhouette(vectors, assign, sims):
    """Quão bem separados ficaram os grupos (de -1 a 1; maior = melhor). Distância = 1 - cosseno."""
    n = len(vectors)
    groups = set(assign)
    if len(groups) < 2:
        return -1.0
    total = 0.0
    for i in range(n):
        dist = {}
        cnt = {}
        for j in range(n):
            if i != j:
                g = assign[j]
                dist[g] = dist.get(g, 0.0) + 1 - sims[i][j]
                cnt[g] = cnt.get(g, 0) + 1
        own = assign[i]
        if cnt.get(own, 0) == 0:
            continue                                  # grupo de um PDF só: conta 0
        a = dist[own] / cnt[own]
        b = min(dist[g] / cnt[g] for g in dist if g != own)
        total += (b - a) / max(a, b) if max(a, b) > 0 else 0.0
    return total / n


def best_k(vectors, kmax=12, progress=None):
    """Escolhe o número de assuntos que separa melhor os PDFs (maior silhueta)."""
    n = len(vectors)
    if n < 4:
        return 1, None
    sims = [[_dot(a, b) for b in vectors] for a in vectors]
    best = (-2.0, 2, None)
    for k in range(2, min(kmax, n - 1) + 1):
        if progress:
            progress(f"Testando {k} assuntos…")
        assign, _c = kmeans(vectors, k)
        score = silhouette(vectors, assign, sims) - 0.004 * k     # leve preferência por menos grupos
        if score > best[0]:
            best = (score, k, assign)
    return best[1], best[2]


def kmeans(vectors, k, seed=7, iters=40):
    """k-means esférico (similaridade do cosseno) com início k-means++. Devolve (grupo de cada vetor, centros)."""
    n = len(vectors)
    k = max(1, min(k, n))
    rnd = random.Random(seed)
    centers = [vectors[rnd.randrange(n)]]
    while len(centers) < k:                    # k-means++: longe dos centros já escolhidos
        d = [1 - max(_dot(v, c) for c in centers) for v in vectors]
        total = sum(max(0.0, x) ** 2 for x in d)
        if total <= 0:
            break
        r, acc = rnd.random() * total, 0.0
        for v, x in zip(vectors, d):
            acc += max(0.0, x) ** 2
            if acc >= r:
                centers.append(v)
                break
    assign = [0] * n
    for _ in range(iters):
        new = [max(range(len(centers)), key=lambda c: _dot(v, centers[c])) for v in vectors]
        moved = new != assign
        assign = new
        for c in range(len(centers)):
            members = [vectors[i] for i in range(n) if assign[i] == c]
            if members:
                centers[c] = _normalize([sum(col) for col in zip(*members)])
            else:                              # grupo vazio: pega o vetor mais distante do seu centro
                far = min(range(n), key=lambda i: _dot(vectors[i], centers[assign[i]]))
                centers[c] = vectors[far]; assign[far] = c
        if not moved:
            break
    return assign, centers


def labels(texts_by_pdf, assign_by_pdf, top=3):
    """Nome de cada grupo: as palavras que mais o distinguem dos outros (c-TF-IDF)."""
    groups = sorted(set(assign_by_pdf.values()))
    counts = {g: {} for g in groups}
    for pid, g in assign_by_pdf.items():
        seen = set()
        for w in _words(texts_by_pdf.get(pid, "")):
            if w in seen:                       # conta em quantos PDFs do grupo a palavra aparece
                continue
            seen.add(w)
            counts[g][w] = counts[g].get(w, 0) + 1
    df = {}
    for g in groups:
        for w in counts[g]:
            df[w] = df.get(w, 0) + 1
    size = {g: sum(1 for x in assign_by_pdf.values() if x == g) for g in groups}
    out = {}
    for g in groups:
        scored = sorted(((c / size[g]) * math.log(1 + len(groups) / df[w]), w)
                        for w, c in counts[g].items() if c >= min(2, size[g]))
        words = [_pretty(w) for _s, w in reversed(scored)][:top]
        out[g] = " · ".join(words) if words else f"Assunto {g + 1}"
    return out


class TopicThread(QThread):
    """Calcula os assuntos fora da janela. rows: [dict com id, title, filename, abstract, path]."""
    progress = Signal(str)
    done = Signal(dict, str)

    def __init__(self, db_path, host, model, rows, k=0, parent=None):
        super().__init__(parent)
        self.db_path, self.host, self.model, self.rows, self.k = db_path, host, model, rows, k
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        tdb = ai.ThreadDb(self.db_path)
        try:
            tdb.con.row_factory = sqlite3.Row
            texts, plist = {}, []
            for i, row in enumerate(self.rows):
                if self._stop:
                    raise ai.Stopped()
                ps = passages(tdb.con, row)
                texts[row["id"]] = " ".join([row["title"] or ""] * 3 + ps)   # título pesa mais no nome do grupo
                plist.append(ps)
                if i % 20 == 0:
                    self.progress.emit(f"Lendo os PDFs: {i + 1} de {len(self.rows)}…")
            flat = [p for ps in plist for p in ps]
            tdb.con.row_factory = None
            vecs = ai.vectors_for(tdb, self.host, self.model, flat, lambda: self._stop,
                                  lambda n, t: self.progress.emit(
                                      f"Calculando a impressão digital dos PDFs: {n} de {t} trechos "
                                      "(só na primeira vez; depois fica guardado)…"))
            doc_vecs, pos = [], 0
            for ps in plist:
                part = vecs[pos:pos + len(ps)]; pos += len(ps)
                doc_vecs.append(_normalize([sum(col) / len(part) for col in zip(*part)]))
            self.progress.emit("Separando os assuntos…")
            small = project(doc_vecs)
            if self.k:
                assign, _centers = kmeans(small, min(self.k, len(small)))
            else:
                _k, assign = best_k(small, progress=self.progress.emit)
                if assign is None:
                    assign = [0] * len(small)
            by_pdf = {row["id"]: a for row, a in zip(self.rows, assign)}
            names = labels(texts, by_pdf)
            # ordena os grupos do maior para o menor (assunto 1 = o maior)
            order = sorted(set(assign), key=lambda g: -assign.count(g))
            remap = {g: i for i, g in enumerate(order)}
            result = {"model": self.model, "k": self.k,
                      "assign": {str(pid): remap[g] for pid, g in by_pdf.items()},
                      "labels": {str(remap[g]): names[g] for g in order}}
            self.done.emit(result, "")
        except ai.Stopped:
            self.done.emit({}, "parado")
        except ai.OllamaError as e:
            self.done.emit({}, str(e))
        except Exception as e:  # noqa: BLE001
            self.done.emit({}, f"{e.__class__.__name__}: {e}")
        finally:
            tdb.close()
