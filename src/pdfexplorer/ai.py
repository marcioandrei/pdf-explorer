"""IA local pelo Ollama (https://ollama.com): resumo e perguntas sobre o PDF.

Tudo roda no próprio computador: o programa conversa com o Ollama em 127.0.0.1 e o texto do PDF
não sai da máquina. Nenhuma biblioteca extra: só HTTP com urllib.
"""
import array
import hashlib
import json
import math
import re
import socket
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime

DEFAULT_HOST = "http://127.0.0.1:11434"
DEFAULT_MODEL = "gemma4:12b"
CTX_CHOICES = [(8192, "8 mil tokens (pouca memória)"), (16384, "16 mil tokens (recomendado)"),
               (32768, "32 mil tokens"), (65536, "64 mil tokens"), (131072, "128 mil tokens (muita memória)")]

# sem proxy: o Ollama está no próprio computador (um proxy do sistema poderia desviar o 127.0.0.1)
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class OllamaError(Exception):
    pass


class OllamaMemoryError(OllamaError):
    """O modelo não coube na memória (placa de vídeo ou RAM)."""


class Stopped(Exception):
    pass


MEMORY_WORDS = ("memory", "alloc", "cuda", "terminated", "oom", "insufficient")


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
def _host(host):
    host = (host or DEFAULT_HOST).strip().rstrip("/")
    if not re.match(r"^https?://", host):
        host = "http://" + host
    return host.replace("://localhost", "://127.0.0.1")


def _request(host, path, payload=None, timeout=10):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(_host(host) + path, data=data,
                                 headers={"Content-Type": "application/json"} if data else {})
    try:
        return _OPENER.open(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read().decode("utf-8", "replace")).get("error", "")
        except (ValueError, AttributeError):
            msg = ""
        raise _error(msg or f"erro {e.code}", payload) from None
    except (urllib.error.URLError, ConnectionError, socket.timeout, TimeoutError, OSError) as e:
        raise OllamaError("O Ollama não respondeu. Confira se ele está aberto (ícone da lhama perto do relógio) "
                          f"e se o endereço nas Configurações › IA está certo ({_host(host)}).\n\nDetalhe: "
                          f"{getattr(e, 'reason', e)}") from None


def _error(msg, payload):
    low = msg.lower()
    cls = OllamaMemoryError if any(w in low for w in MEMORY_WORDS) else OllamaError
    return cls(_explain(msg, payload))


def _explain(msg, payload):
    model = (payload or {}).get("model", "")
    low = msg.lower()
    if "not found" in low and model:
        return (f"O modelo \"{model}\" não está instalado no Ollama. Escolha outro nas Configurações › IA "
                f"ou instale com o comando:  ollama pull {model}")
    if "does not support" in low and "embed" in low:
        return f"O modelo \"{model}\" não gera embeddings. Escolha um modelo de embeddings (ex.: multilingual-e5-large)."
    if any(w in low for w in MEMORY_WORDS):
        return (f"O modelo \"{model}\" não coube na memória do computador (placa de vídeo + RAM), mesmo com o "
                "contexto menor. Feche programas pesados (jogos, editores de vídeo, muitas abas do navegador) "
                "ou use um modelo menor.\n\nDetalhe do Ollama: " + msg.strip()[:300])
    return f"O Ollama respondeu com erro: {msg}"


def is_local(host):
    h = _host(host)
    return "://127.0.0.1" in h or "://[::1]" in h or "://0.0.0.0" in h


def find_ollama(custom=""):
    """Acha o Ollama no Windows. Prefere o aplicativo da bandeja ("ollama app.exe"), que é como o
    instalador oficial roda; senão usa o ollama.exe (comando "ollama serve")."""
    import os
    import shutil
    from pathlib import Path
    cands = []
    if custom:
        c = Path(custom)
        cands += [c / "ollama app.exe", c / "ollama.exe"] if c.is_dir() else [c]
    for base in (os.environ.get("LOCALAPPDATA", ""), os.environ.get("ProgramFiles", ""),
                 os.environ.get("ProgramW6432", "")):
        if base:
            for sub in ("Programs/Ollama", "Ollama"):
                cands += [Path(base) / sub / "ollama app.exe", Path(base) / sub / "ollama.exe"]
    w = shutil.which("ollama")
    if w:
        cands += [Path(w).with_name("ollama app.exe"), Path(w)]
    for c in cands:
        if c.is_file():
            return str(c)
    return ""


def start_ollama(exe):
    """Abre o Ollama sem janela de console. Devolve True se conseguiu iniciar o processo."""
    import os
    import subprocess
    flags = 0
    if os.name == "nt":
        flags = subprocess.CREATE_NO_WINDOW | subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    args = [exe] if exe.lower().endswith("ollama app.exe") else [exe, "serve"]
    try:
        subprocess.Popen(args, creationflags=flags, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, close_fds=True)
        return True
    except OSError:
        return False


def list_models(host):
    with _request(host, "/api/tags", timeout=5) as r:
        data = json.loads(r.read().decode("utf-8"))
    return sorted(m.get("name") or m.get("model") for m in data.get("models", []))


def is_embedding_model(name):
    n = (name or "").lower()
    return any(k in n for k in ("embed", "e5", "bge", "minilm", "gte", "nomic", "mxbai", "arctic"))


def running(host):
    """Modelos carregados agora: [{name, size, size_vram}]."""
    try:
        with _request(host, "/api/ps", timeout=5) as r:
            return json.loads(r.read().decode("utf-8")).get("models", []) or []
    except OllamaError:
        return []


def unload(host, model):
    try:
        _request(host, "/api/generate", {"model": model, "keep_alive": 0}, timeout=60).close()
    except OllamaError:
        pass


def gpu_share(host, model):
    """Quanto do modelo está na placa de vídeo (0 a 1), ou None se não souber."""
    for m in running(host):
        if m.get("name") == model or m.get("model") == model:
            size = m.get("size") or 0
            return (m.get("size_vram") or 0) / size if size else None
    return None


def prepare(host, model, num_ctx, status=lambda t: None, should_stop=lambda: False):
    """Carrega o modelo antes de mandar o texto. Tira da memória os outros modelos (o Ollama deixa o
    último usado carregado por alguns minutos) e, se faltar memória, tenta de novo com metade do
    contexto, até 4 mil tokens. Devolve o contexto que funcionou."""
    for m in running(host):
        name = m.get("name") or m.get("model")
        if name and name != model:
            status(f"Liberando a memória usada pelo modelo {name}…")
            unload(host, name)
    ctx = int(num_ctx)
    while True:
        if should_stop():
            raise Stopped()
        status(f"Carregando o modelo {model} na memória (contexto de {ctx // 1024} mil tokens)… "
               "Na primeira vez pode levar um ou dois minutos.")
        try:
            _request(host, "/api/generate", {"model": model, "prompt": "", "keep_alive": "15m",
                                             "options": {"num_ctx": ctx}}, timeout=900).close()
            return ctx
        except OllamaMemoryError:
            if ctx <= 4096:
                raise
            unload(host, model)
            ctx //= 2
            status(f"Faltou memória; tentando de novo com contexto de {ctx // 1024} mil tokens…")


def chat_stream(host, model, messages, num_ctx=16384, temperature=0.3, should_stop=lambda: False,
                num_predict=None, think=False):
    """Gera ("thinking" | "content", pedaço) e, no fim, ("stats", {prompt_eval_count, eval_count, ...}).
    Modelos que "pensam" (deepseek-r1, qwen3) mandam o raciocínio à parte ou entre <think>...</think>;
    isso é separado do texto. Por padrão o raciocínio é desligado (think=False): fica bem mais rápido."""
    payload = {"model": model, "messages": messages, "stream": True, "keep_alive": "15m",
               "options": {"num_ctx": int(num_ctx), "temperature": float(temperature)}}
    if num_predict:
        payload["options"]["num_predict"] = int(num_predict)
    if think is not None:
        payload["think"] = bool(think)
    try:
        resp = _request(host, "/api/chat", payload, timeout=900)
    except OllamaError as e:
        if "think" in str(e).lower() and "think" in payload:     # versão do Ollama sem essa opção
            payload.pop("think")
            resp = _request(host, "/api/chat", payload, timeout=900)
        else:
            raise
    in_think = False
    buf = ""
    try:
        for raw in resp:
            if should_stop():
                raise Stopped()
            line = raw.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except ValueError:
                continue
            if obj.get("error"):
                raise _error(obj["error"], payload)
            msg = obj.get("message") or {}
            if msg.get("thinking"):
                yield "thinking", msg["thinking"]
            text = msg.get("content") or ""
            buf += text
            # separa <think>...</think> (modelos antigos mandam o raciocínio junto com o texto)
            while buf:
                if in_think:
                    end = buf.find("</think>")
                    if end < 0:
                        keep = _partial_tag(buf, "</think>")
                        if len(buf) > keep:
                            yield "thinking", buf[:len(buf) - keep]
                        buf = buf[len(buf) - keep:]
                        break
                    yield "thinking", buf[:end]
                    buf = buf[end + len("</think>"):]
                    in_think = False
                else:
                    start = buf.find("<think>")
                    if start < 0:
                        keep = _partial_tag(buf, "<think>")
                        if len(buf) > keep:
                            yield "content", buf[:len(buf) - keep]
                        buf = buf[len(buf) - keep:]
                        break
                    if start:
                        yield "content", buf[:start]
                    buf = buf[start + len("<think>"):]
                    in_think = True
            if obj.get("done"):
                if buf:
                    yield ("thinking" if in_think else "content"), buf
                    buf = ""
                yield "stats", {k: obj.get(k) for k in ("prompt_eval_count", "eval_count", "total_duration",
                                                       "done_reason")}
                break
        if buf:
            yield ("thinking" if in_think else "content"), buf
    finally:
        resp.close()


def _partial_tag(text, tag):
    """Quantos caracteres do fim de `text` podem ser o começo de `tag` (para não cortar a tag ao meio)."""
    for n in range(min(len(tag) - 1, len(text)), 0, -1):
        if text.endswith(tag[:n]):
            return n
    return 0


def embed(host, model, texts, batch=16, should_stop=lambda: False, progress=None):
    out = []
    for i in range(0, len(texts), batch):
        if should_stop():
            raise Stopped()
        with _request(host, "/api/embed", {"model": model, "input": texts[i:i + batch]}, timeout=300) as r:
            data = json.loads(r.read().decode("utf-8"))
        vecs = data.get("embeddings") or []
        if len(vecs) != len(texts[i:i + batch]):
            raise OllamaError("O Ollama não devolveu os embeddings esperados.")
        out += vecs
        if progress:
            progress(min(i + batch, len(texts)), len(texts))
    return out


# ---------------------------------------------------------------------------
# Texto do PDF
# ---------------------------------------------------------------------------
def page_texts(db, row):
    """Texto de cada página (índice 0 = página 1). Usa o índice da busca (que já inclui o OCR);
    se o PDF ainda não foi indexado, lê direto do arquivo."""
    pages = {}
    if getattr(db, "has_fts", False):
        for r in db.con.execute("SELECT page, text FROM search_fts WHERE pdf_id=? AND page>=0", (row["id"],)):
            pages[int(r["page"])] = r["text"]
    if pages:
        n = max(pages) + 1
        try:
            n = max(n, int(row["pages"] or 0))
        except (KeyError, IndexError, TypeError, ValueError):
            pass
        return [pages.get(i, "") for i in range(n)]
    import pymupdf
    from . import paths
    from .search import ocr_text
    ocr = db.ocr_pages(row["id"])
    out = []
    with pymupdf.open(str(paths.from_store(row["path"]))) as doc:
        for i, page in enumerate(doc):
            t = page.get_text("text")
            if len(t.strip()) < 20 and i in ocr:
                t = ocr_text(ocr[i])
            out.append(t)
    return out


def _clean(text):
    text = re.sub(r"-\n(\w)", r"\1", text or "")          # palavra hifenizada no fim da linha
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def with_pages(pages, first, last):
    """Texto das páginas first..last (1 = primeira), cada uma marcada com [p. N]."""
    parts = []
    for n in range(first, last + 1):
        t = _clean(pages[n - 1]) if 0 < n <= len(pages) else ""
        if t:
            parts.append(f"[p. {n}]\n{t}")
    return "\n\n".join(parts)


def budget_chars(num_ctx, chars_per_token=2.6, reserve=3500):
    """Quanto texto cabe no contexto, deixando espaço para as instruções e a resposta (reserve tokens).
    O padrão de 2,6 caracteres por token é conservador; depois da primeira resposta o programa mede o
    valor real do modelo. Se o texto passasse do contexto, o Ollama cortaria o começo sem avisar."""
    return max(4000, int((int(num_ctx) - reserve) * chars_per_token))


def page_groups(pages, first, last, budget):
    """Divide as páginas em partes que cabem no contexto: [(primeira, última)]."""
    groups, start, size = [], None, 0
    for n in range(first, last + 1):
        ln = len(_clean(pages[n - 1])) + 12 if 0 < n <= len(pages) else 0
        if start is None:
            start, size = n, ln
        elif size + ln > budget:
            groups.append((start, n - 1)); start, size = n, ln
        else:
            size += ln
    if start is not None:
        groups.append((start, last))
    return groups


def chunks(pages, first, last, size=1400):
    """Trechos de ~size caracteres, sem atravessar páginas: [(página, texto)]."""
    out = []
    for n in range(first, last + 1):
        t = _clean(pages[n - 1]) if 0 < n <= len(pages) else ""
        if not t:
            continue
        paras = [p.strip() for p in re.split(r"\n\s*\n|\n(?=[A-Z0-9•\-–])", t) if p.strip()]
        cur = ""
        for p in paras:
            while len(p) > size:                # parágrafo enorme: corta no espaço
                cut = p.rfind(" ", 0, size) if p.rfind(" ", 0, size) > size // 2 else size
                if cur:
                    out.append((n, cur)); cur = ""
                out.append((n, p[:cut].strip())); p = p[cut:].strip()
            if len(cur) + len(p) + 1 > size and cur:
                out.append((n, cur)); cur = p
            else:
                cur = f"{cur}\n{p}" if cur else p
        if cur:
            out.append((n, cur))
    return out


# ---------------------------------------------------------------------------
# Busca dos trechos relevantes para uma pergunta
# ---------------------------------------------------------------------------
STOP = set("""a o e as os de da do das dos em no na nos nas um uma uns umas que se por para com como mais
mas ou ao aos à às é são foi ser ter há qual quais quem onde quando porque sobre entre sua seu suas seus
isso este esta esse essa texto autor autores artigo the of and in to is are what which how why does do for
on with by from that this was were be an as at it its""".split())


def _fold(text):
    s = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def _terms(text):
    return [w for w in re.findall(r"\w+", _fold(text)) if len(w) > 2 and w not in STOP]


def rank_keywords(question, items):
    """BM25 simples sobre os trechos. items: [(página, texto)] -> índices do mais para o menos relevante."""
    q = _terms(question)
    if not q:
        return list(range(len(items)))
    docs = [_terms(t) for _, t in items]
    n = len(docs)
    avg = sum(len(d) for d in docs) / max(1, n)
    df = {w: sum(1 for d in docs if w in d) for w in set(q)}
    scores = []
    for i, d in enumerate(docs):
        s = 0.0
        for w in set(q):
            tf = d.count(w)
            if not tf:
                # aceita variações (plural, gênero): mesma raiz de 5+ letras
                tf = sum(1 for x in d if len(w) >= 5 and x[:5] == w[:5]) * 0.5
            if tf:
                idf = math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5))
                s += idf * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * len(d) / max(1, avg)))
        scores.append(s)
    return sorted(range(n), key=lambda i: -scores[i])


class ThreadDb:
    """Conexão própria para usar o banco dentro de uma thread."""
    def __init__(self, path):
        import sqlite3
        self.con = sqlite3.connect(path, timeout=30)

    def close(self):
        self.con.close()


def _vec_table(db):
    db.con.execute("CREATE TABLE IF NOT EXISTS ai_vectors (model TEXT, hash TEXT, vec BLOB, PRIMARY KEY (model, hash))")


def _pack(v):
    return array.array("f", v).tobytes()


def _unpack(b):
    a = array.array("f"); a.frombytes(b); return list(a)


def _cos(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


def _e5(model, text, kind):
    """Os modelos E5 pedem o prefixo "query: " / "passage: "."""
    return f"{kind}: {text}" if "e5" in (model or "").lower() else text


def vectors_for(db, host, model, texts, should_stop=lambda: False, progress=None):
    """Embeddings dos textos, guardados no banco para não recalcular (chave = hash do texto)."""
    _vec_table(db)
    keys = [hashlib.sha1(_e5(model, t, "passage").encode("utf-8")).hexdigest() for t in texts]
    have = {}
    for i in range(0, len(keys), 500):
        part = keys[i:i + 500]
        q = "SELECT hash, vec FROM ai_vectors WHERE model=? AND hash IN (%s)" % ",".join("?" * len(part))
        have.update({r[0]: _unpack(r[1]) for r in db.con.execute(q, [model] + part)})
    missing = [i for i, k in enumerate(keys) if k not in have]
    if missing:
        vecs = embed(host, model, [_e5(model, texts[i], "passage") for i in missing],
                     should_stop=should_stop, progress=progress)
        rows = [(model, keys[i], _pack(v)) for i, v in zip(missing, vecs)]
        db.con.executemany("INSERT OR REPLACE INTO ai_vectors(model, hash, vec) VALUES (?,?,?)", rows)
        db.con.commit()
        for i, v in zip(missing, vecs):
            have[keys[i]] = v
    return [have[k] for k in keys]


def rank_embeddings(db, host, model, question, items, should_stop=lambda: False, progress=None):
    vecs = vectors_for(db, host, model, [t for _, t in items], should_stop, progress)
    qv = embed(host, model, [_e5(model, question, "query")])[0]
    sims = [_cos(qv, v) for v in vecs]
    return sorted(range(len(items)), key=lambda i: -sims[i])


def pick_passages(order, items, budget, history_terms=""):
    """Junta os trechos mais relevantes até o limite, em ordem de página."""
    chosen, size = [], 0
    for i in order:
        ln = len(items[i][1]) + 12
        if size + ln > budget:
            if size > budget * 0.6:
                break
            continue
        chosen.append(i); size += ln
    chosen.sort(key=lambda i: (items[i][0], i))
    return "\n\n".join(f"[p. {items[i][0]}]\n{items[i][1]}" for i in chosen), sorted({items[i][0] for i in chosen})


# ---------------------------------------------------------------------------
# Instruções (prompts)
# ---------------------------------------------------------------------------
SYSTEM = (
    "Você é um assistente de pesquisa acadêmica. Trabalhe SOMENTE com o texto do documento fornecido, "
    "que vem marcado com o número da página no formato [p. N]. Responda sempre em português do Brasil, "
    "mesmo que o documento esteja em outro idioma. Ao afirmar algo do documento, indique a página entre "
    "parênteses, assim: (p. 12). Não invente dados, autores, números ou citações; se a informação não estiver "
    "no texto, diga claramente que o documento não traz essa informação. Use Markdown simples (títulos com ##, "
    "listas com -, **negrito**)."
)

SUMMARY_KINDS = [
    ("geral", "Resumo geral",
     "Escreva um resumo acadêmico do documento em 3 a 5 parágrafos: tema e objetivo, abordagem ou método, "
     "principais resultados ou argumentos e conclusões. Indique as páginas."),
    ("topicos", "Principais ideias em tópicos",
     "Liste as principais ideias do documento em tópicos curtos (de 8 a 15), na ordem em que aparecem, "
     "cada uma com a página."),
    ("fichamento", "Fichamento",
     "Faça um fichamento do documento com estas seções (## título): Objetivo do texto; Metodologia; "
     "Principais ideias; Resultados e conclusões; Citações relevantes (de 3 a 6 trechos curtos copiados "
     "literalmente, entre aspas, com a página); Pontos para discussão."),
    ("metodo", "Metodologia e resultados",
     "Descreva em detalhe a metodologia (tipo de estudo, amostra ou corpus, instrumentos, procedimentos, "
     "análise) e os resultados principais, com números quando houver. Se algum item não aparecer, diga isso."),
    ("conceitos", "Conceitos-chave",
     "Liste os conceitos-chave do documento e explique cada um como o autor o define ou usa, com a página."),
    ("abstract", "Resumo curto (para o campo Resumo)",
     "Escreva um resumo no estilo de resumo de artigo científico, em um único parágrafo de até 200 palavras, "
     "sem títulos, sem tópicos e sem indicar páginas."),
]
SUMMARY_BY_KEY = {k: (label, instr) for k, label, instr in SUMMARY_KINDS}

PARTIAL = ("Este é um trecho do documento (páginas {a} a {b}). Faça anotações detalhadas dele em tópicos, "
           "guardando ideias, definições, métodos, números e resultados, sempre com a página (p. N). "
           "Essas anotações serão juntadas com as das outras partes depois.")


def header(row):
    bits = [f"Título: {row['title'] or row['filename']}"]
    if row["authors"]:
        bits.append(f"Autores: {row['authors']}")
    if row["year"]:
        bits.append(f"Ano: {row['year']}")
    return "\n".join(bits)


def summary_messages(row, text, kind, first, last, partial_notes=False):
    label, instr = SUMMARY_BY_KEY.get(kind, SUMMARY_BY_KEY["geral"])
    if partial_notes:
        body = ("A seguir estão anotações feitas parte por parte do documento (o documento é longo demais "
                "para ser lido de uma vez). Use-as como se fossem o documento.\n\n" + text)
    else:
        body = f"Documento (páginas {first} a {last}):\n\n{text}"
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"{header(row)}\n\n{body}\n\nTarefa: {instr}"}]


def partial_messages(row, text, a, b):
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"{header(row)}\n\n{text}\n\nTarefa: {PARTIAL.format(a=a, b=b)}"}]


def question_messages(row, text, question, history, whole, pages_used):
    where = ("o documento inteiro (ou as páginas escolhidas)" if whole else
             f"os trechos do documento mais ligados à pergunta (páginas {', '.join(map(str, pages_used))})")
    msgs = [{"role": "system", "content": SYSTEM + f" Abaixo estão {where}."},
            {"role": "user", "content": f"{header(row)}\n\n{text}"},
            {"role": "assistant", "content": "Li o documento. Pode perguntar."}]
    for q, a in history[-3:]:
        msgs += [{"role": "user", "content": q}, {"role": "assistant", "content": a[:3000]}]
    msgs.append({"role": "user", "content": question})
    return msgs


# ---------------------------------------------------------------------------
# Saída
# ---------------------------------------------------------------------------
PAGE_RE = re.compile(r"(?<![\[\w/=])(pp?\.|pág\.|páginas?)\s?(\d{1,4})(?:\s?[-–]\s?(\d{1,4}))?(?!\]\()", re.I)


def link_pages(md, pdf_id, max_page=None):
    """(p. 12) -> ([p. 12](pdfexplorer://open?pdf=ID&page=12)), para abrir o PDF na página citada."""
    def rep(m):
        a = int(m.group(2))
        if max_page and not 0 < a <= max_page:
            return m.group(0)
        label = m.group(0)
        return f"[{label}](pdfexplorer://open?pdf={pdf_id}&page={a})"
    out, last = [], 0
    for m in re.finditer(r"\[[^\]]*\]\([^)]*\)|`[^`]*`", md):      # não mexe em links e código já existentes
        out.append(PAGE_RE.sub(rep, md[last:m.start()])); out.append(m.group(0)); last = m.end()
    out.append(PAGE_RE.sub(rep, md[last:]))
    return "".join(out)


def strip_markdown(md):
    """Texto simples para o campo Resumo."""
    t = re.sub(r"^#+\s*", "", md, flags=re.M)
    t = re.sub(r"\*\*?([^*]+)\*\*?", r"\1", t)
    t = re.sub(r"\s*\((?:p|pp)\.\s?\d+(?:[-–]\d+)?\)", "", t)
    return " ".join(t.split())


def note_block(title, body, model, pdf_id, max_page):
    stamp = datetime.now().strftime("%d/%m/%Y")
    return (f"## {title}\n\n{link_pages(body.strip(), pdf_id, max_page)}\n\n"
            f"*Gerado por IA ({model}, {stamp}). Confira as informações nas páginas citadas.*")
