"""Janela "Assistente de IA": resumo e perguntas sobre o PDF aberto, pelo Ollama local."""
import re
import time

from PySide6.QtCore import QThread, QTimer, Qt, Signal
from PySide6.QtGui import QDesktopServices, QGuiApplication, QTextCursor
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox,
                               QTextBrowser, QToolButton, QVBoxLayout, QWidget)

from . import ai


class AiWorker(QThread):
    """Roda uma tarefa (função que recebe o próprio worker) fora da janela."""
    chunk = Signal(str)            # pedaço da resposta
    status = Signal(str)           # o que está fazendo agora
    finishedJob = Signal(str, str)  # texto final, erro ("" = ok; "parado" = interrompido)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self.fn = fn
        self._stop = False
        self.ctx, self.ctx_reduced, self.gpu, self.measured, self.truncated = None, False, None, None, False
        self.model = ""

    def stop(self):
        self._stop = True

    def stopped(self):
        return self._stop

    def prepare(self, s):
        """Carrega o modelo (ajustando o contexto à memória) e mede o espaço para o texto."""
        self.model, self.host = s["ai_model"], s["ai_host"]
        want = int(min(int(s["ai_ctx"]), int((s.get("ai_ctx_model") or {}).get(self.model, 10 ** 9))))
        self.ctx = ai.prepare(self.host, self.model, want, self.status.emit, self.stopped)
        self.ctx_reduced = self.ctx < want
        share = ai.gpu_share(self.host, self.model)
        self.gpu = share
        ratio = (s.get("ai_ratio") or {}).get(self.model) or 2.6
        self.ratio = min(4.0, max(2.0, float(ratio)))
        self.budget = ai.budget_chars(self.ctx, self.ratio)
        return self.ctx

    def stream(self, s, messages, label="Escrevendo", visible=True, num_predict=None, hint=""):
        """Conversa com o modelo mostrando a resposta enquanto ela chega. Devolve o texto completo."""
        text, thinking = [], 0
        sent = sum(len(m["content"]) for m in messages)
        self.status.emit(f"{label}: lendo o texto ({sent // 1000} mil caracteres)…{hint}")
        for kind, piece in ai.chat_stream(self.host, self.model, messages, self.ctx, s["ai_temperature"],
                                          self.stopped, num_predict=num_predict):
            if kind == "thinking":
                thinking += len(piece)
                self.status.emit(f"{label}: o modelo está raciocinando ({thinking} caracteres)…{hint}")
            elif kind == "stats":
                n = piece.get("prompt_eval_count") or 0
                if n > 200:
                    self.measured = sent / n
                    if n >= self.ctx - 64:
                        self.truncated = True
            else:
                if not text:
                    self.status.emit(f"{label}: escrevendo…{hint}")
                text.append(piece)
                if visible:
                    self.chunk.emit(piece)
        return "".join(text)

    def note(self, text):
        """Mostra um texto na janela sem fazer parte da resposta (ex.: título de cada parte)."""
        self.chunk.emit(text)

    def run(self):
        try:
            result = self.fn(self)
            self.finishedJob.emit(result or "", "")
        except ai.Stopped:
            self.finishedJob.emit("", "parado")
        except ai.OllamaError as e:
            self.finishedJob.emit("", str(e))
        except Exception as e:  # noqa: BLE001
            self.finishedJob.emit("", f"{e.__class__.__name__}: {e}")


class OllamaStarter(QThread):
    """Inicia o Ollama junto com o programa (opção nas Configurações › IA), sem travar a janela."""
    message = Signal(str, int)        # texto para a barra de status, duração (ms)

    def __init__(self, host, custom_path="", parent=None):
        super().__init__(parent)
        self.host, self.custom = host, custom_path

    def run(self):
        try:
            ai.list_models(self.host)
            return                                   # já está rodando
        except ai.OllamaError:
            pass
        if not ai.is_local(self.host):
            return
        exe = ai.find_ollama(self.custom)
        if not exe:
            self.message.emit("Não achei o Ollama neste computador. Instale em ollama.com ou indique o "
                              "caminho em Configurações › IA.", 10000)
            return
        if not ai.start_ollama(exe):
            self.message.emit("Não foi possível iniciar o Ollama.", 8000)
            return
        self.message.emit("Iniciando o Ollama…", 0)
        for _ in range(60):
            if self.isInterruptionRequested():
                return
            time.sleep(1)
            try:
                ai.list_models(self.host)
                self.message.emit("Ollama pronto.", 5000)
                return
            except ai.OllamaError:
                continue
        self.message.emit("O Ollama foi aberto, mas ainda não respondeu.", 8000)


def _dur(sec):
    sec = int(sec)
    return f"{sec // 60} min {sec % 60:02d} s" if sec >= 60 else f"{sec} s"


class AiWindow(QWidget):
    insertToNote = Signal(int, str)       # id do PDF, markdown
    abstractSaved = Signal(int)
    linkClicked = Signal(str)

    def __init__(self, db, settings, parent=None):
        super().__init__(parent, Qt.Window)
        self.db, self.s = db, settings
        self.setWindowTitle("Assistente de IA")
        self.resize(760, 820)
        self.pdf_id, self.row, self.pages = None, None, None
        self.current_page = lambda: 1
        self.worker = None
        self.history = {}          # pdf_id -> [(pergunta, resposta)]
        self.transcript = {}       # pdf_id -> [(título, markdown)]  conversa mostrada
        self._live = ""            # resposta chegando
        self._live_title = ""
        self.last = None           # (tipo, título, texto) do último resultado completo

        lay = QVBoxLayout(self)
        self.pdf_label = QLabel(); self.pdf_label.setWordWrap(True)
        self.pdf_label.setStyleSheet("font-weight: 600; font-size: 13px;")
        lay.addWidget(self.pdf_label)

        row = QHBoxLayout()
        row.addWidget(QLabel("Modelo:"))
        self.model = QComboBox(); self.model.setEditable(True); self.model.setMinimumWidth(200)
        self.model.setToolTip("Modelo do Ollama usado para resumir e responder")
        row.addWidget(self.model)
        ref = QToolButton(); ref.setText("↻"); ref.setToolTip("Buscar os modelos instalados no Ollama")
        ref.clicked.connect(self.load_models)
        row.addWidget(ref)
        row.addSpacing(16)
        row.addWidget(QLabel("Páginas:"))
        self.scope = QComboBox()
        self.scope.addItem("Todas", "all"); self.scope.addItem("Página atual", "current")
        self.scope.addItem("Intervalo", "range")
        row.addWidget(self.scope)
        self.p_from = QSpinBox(); self.p_to = QSpinBox()
        for sp in (self.p_from, self.p_to):
            sp.setRange(1, 99999); sp.setVisible(False)
        self.p_sep = QLabel("a"); self.p_sep.setVisible(False)
        row.addWidget(self.p_from); row.addWidget(self.p_sep); row.addWidget(self.p_to)
        row.addStretch(1)
        lay.addLayout(row)
        self.scope.currentIndexChanged.connect(self._scope_changed)

        row = QHBoxLayout()
        self.kind = QComboBox()
        for key, label, _ in ai.SUMMARY_KINDS:
            self.kind.addItem(label, key)
        row.addWidget(self.kind, 1)
        self.sum_btn = QPushButton("Resumir"); self.sum_btn.clicked.connect(self.summarize)
        row.addWidget(self.sum_btn)
        lay.addLayout(row)

        row = QHBoxLayout()
        self.question = QLineEdit()
        self.question.setPlaceholderText("Pergunte algo sobre o PDF (ex.: Qual é a amostra do estudo?) e tecle Enter")
        self.question.returnPressed.connect(self.ask)
        row.addWidget(self.question, 1)
        self.ask_btn = QPushButton("Perguntar"); self.ask_btn.clicked.connect(self.ask)
        row.addWidget(self.ask_btn)
        lay.addLayout(row)

        self.out = QTextBrowser()
        self.out.setOpenLinks(False)
        self.out.anchorClicked.connect(self._anchor)
        self.out.setStyleSheet("QTextBrowser { background: white; color: #1e1e1e; font-size: 13px; padding: 6px; }")
        lay.addWidget(self.out, 1)

        self.status = QLabel(); self.status.setStyleSheet("color: #666;"); self.status.setWordWrap(True)
        lay.addWidget(self.status)

        row = QHBoxLayout()
        self.stop_btn = QPushButton("Parar"); self.stop_btn.clicked.connect(self.stop)
        self.note_btn = QPushButton("Inserir na nota"); self.note_btn.clicked.connect(self.to_note)
        self.abs_btn = QPushButton("Salvar no campo Resumo"); self.abs_btn.clicked.connect(self.to_abstract)
        self.abs_btn.setToolTip("Grava o último resumo no campo Resumo das informações do PDF")
        self.copy_btn = QPushButton("Copiar"); self.copy_btn.clicked.connect(self.copy)
        self.clear_btn = QPushButton("Limpar conversa"); self.clear_btn.clicked.connect(self.clear)
        for b in (self.stop_btn, self.note_btn, self.abs_btn, self.copy_btn):
            row.addWidget(b)
        row.addStretch(1); row.addWidget(self.clear_btn)
        lay.addLayout(row)
        foot = QLabel("<small>Tudo roda no seu computador pelo Ollama: o texto do PDF não sai da máquina. "
                      "A IA pode errar; confira nas páginas citadas (clique nelas para abrir o PDF).</small>")
        foot.setWordWrap(True); foot.setStyleSheet("color: #777;")
        lay.addWidget(foot)

        self._render_timer = QTimer(self, singleShot=True, interval=120, timeout=self._render)
        self._clock = QTimer(self, interval=1000, timeout=self._tick)
        self._phase_text, self._t_start = "", time.time()
        self._fill_model_combo([])
        self._update_buttons()

    # ---------- PDF e modelos ----------
    def set_pdf(self, pdf_id, current_page=None):
        if current_page:
            self.current_page = current_page
        if pdf_id == self.pdf_id and self.row is not None:
            return
        if self.busy():
            self._pending_pdf = pdf_id    # troca quando a tarefa do PDF anterior terminar
            return
        self._pending_pdf = None
        self.pdf_id = pdf_id
        self.row = self.db.pdf(pdf_id) if pdf_id else None
        self.pages = None
        self.last = None
        if self.row is None:
            self.pdf_label.setText("Abra um PDF para usar o assistente.")
        else:
            self.pdf_label.setText(self.row["title"] or self.row["filename"])
            n = int(self.row["pages"] or 0) or 1
            for sp in (self.p_from, self.p_to):
                sp.setMaximum(max(1, n))
            self.p_from.setValue(1); self.p_to.setValue(max(1, n))
        self._render()
        self._update_buttons()

    def _fill_model_combo(self, names):
        cur = self.s["ai_model"] or ai.DEFAULT_MODEL
        self.model.blockSignals(True)
        self.model.clear()
        chat = [n for n in names if not ai.is_embedding_model(n)]
        for n in chat or [cur]:
            self.model.addItem(n)
        if self.model.findText(cur) < 0:
            self.model.insertItem(0, cur)
        self.model.setCurrentText(cur)
        self.model.blockSignals(False)

    def load_models(self, quiet=False):
        try:
            names = ai.list_models(self.s["ai_host"])
        except ai.OllamaError as e:
            if not quiet:
                QMessageBox.warning(self, "Assistente de IA", str(e))
            self.status.setText("Ollama não encontrado. Abra o Ollama e clique em ↻.")
            return
        self._fill_model_combo(names)
        self.status.setText(f"Ollama conectado: {len(names)} modelo(s) instalado(s).")

    def showEvent(self, e):
        super().showEvent(e)
        QTimer.singleShot(50, lambda: self.load_models(quiet=True))

    def _scope_changed(self):
        rng = self.scope.currentData() == "range"
        for w in (self.p_from, self.p_sep, self.p_to):
            w.setVisible(rng)

    def _range(self):
        n = len(self.pages)
        mode = self.scope.currentData()
        if mode == "current":
            p = min(max(1, int(self.current_page() or 1)), n)
            return p, p
        if mode == "range":
            a, b = sorted((self.p_from.value(), self.p_to.value()))
            return max(1, min(a, n)), max(1, min(b, n))
        return 1, n

    def _settings(self):
        model = self.model.currentText().strip() or ai.DEFAULT_MODEL
        if model != self.s["ai_model"]:
            self.s["ai_model"] = model
        return {"ai_host": self.s["ai_host"], "ai_model": model, "ai_ctx": int(self.s["ai_ctx"]),
                "ai_temperature": float(self.s["ai_temperature"]), "ai_embed_model": self.s["ai_embed_model"],
                "ai_ctx_model": dict(self.s["ai_ctx_model"] or {}), "ai_ratio": dict(self.s["ai_ratio"] or {})}

    def _load_pages(self):
        if self.pages is None:
            self.pages = ai.page_texts(self.db, self.row)
        if not any(p.strip() for p in self.pages):
            raise ai.OllamaError("Este PDF não tem texto para a IA ler. Se for digitalizado, faça o OCR antes "
                                 "(botão OCR no leitor).")

    # ---------- tarefas ----------
    def busy(self):
        return self.worker is not None and self.worker.isRunning()

    def _ready(self):
        """Carrega o texto do PDF (na janela, antes de começar). False se não der."""
        if self.row is None or self.busy():
            return False
        try:
            self._load_pages()
            return True
        except ai.OllamaError as e:
            QMessageBox.information(self, "Assistente de IA", str(e))
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "Assistente de IA", f"Não foi possível ler o texto do PDF: {e}")
        return False

    def _start(self, title, fn, kind):
        s = self._settings()
        self._live, self._live_title = "", title
        w = AiWorker(lambda wk: fn(wk, s), self)
        w.chunk.connect(self._on_chunk)
        w.status.connect(self._phase)
        w.finishedJob.connect(lambda text, err, s=s, w=w: self._done(title, kind, text, err, s, w))
        self.worker = w
        self._t_start = time.time()
        self._phase("Começando…")
        self._clock.start()
        self._render()
        self._update_buttons()
        w.start()

    def _phase(self, text):
        self._phase_text, self._phase_t = text, time.time()
        self._tick()

    def _tick(self):
        if self.busy():
            self.status.setText(f"{self._phase_text}  ⏱ {_dur(time.time() - self._t_start)}")

    def summarize(self):
        if not self._ready():
            return
        key = self.kind.currentData()
        label = ai.SUMMARY_BY_KEY[key][0]
        row, pdf_id, pages = self.row, self.pdf_id, self.pages
        first, last = self._range()

        out_tokens = 700 if key == "abstract" else 2000

        def job(wk, s):
            wk.prepare(s)
            budget = wk.budget
            groups = ai.page_groups(pages, first, last, budget)
            if len(groups) <= 1:
                text = ai.with_pages(pages, first, last)
                return wk.stream(s, ai.summary_messages(row, text, key, first, last), "Resumindo",
                                 num_predict=out_tokens)
            notes = []
            t0 = time.time()
            for i, (a, b) in enumerate(groups):
                if wk.stopped():
                    raise ai.Stopped()
                took = time.time() - t0
                left = f" Faltam cerca de {_dur(took / i * (len(groups) - i + 1))}." if i else ""
                wk.note(f"\n\n#### Lendo as páginas {a} a {b} (parte {i + 1} de {len(groups)})\n\n")
                part = wk.stream(s, ai.partial_messages(row, ai.with_pages(pages, a, b), a, b),
                                 f"Parte {i + 1} de {len(groups)} (páginas {a} a {b})", num_predict=900, hint=left)
                notes.append(f"### Páginas {a} a {b}\n{part.strip()}")
            joined = "\n\n".join(notes)
            if len(joined) > budget:
                joined = joined[:budget]
            wk.note(f"\n\n#### {label}\n\n")
            return wk.stream(s, ai.summary_messages(row, joined, key, first, last, partial_notes=True),
                             "Juntando as partes", num_predict=out_tokens)

        scope = self._scope_text()
        self._start(f"{label}{scope}", job, ("summary", key, pdf_id))

    def ask(self):
        q = self.question.text().strip()
        if not q or not self._ready():
            return
        row, pdf_id, pages = self.row, self.pdf_id, self.pages
        hist = list(self.history.get(pdf_id, []))
        first, last = self._range()
        db_path = self.db.con.execute("PRAGMA database_list").fetchone()[2]

        def job(wk, s):
            wk.prepare(s)
            budget = wk.budget - sum(len(a) + len(b) for a, b in hist[-3:])
            budget = max(4000, budget)
            whole = ai.with_pages(pages, first, last)
            if len(whole) <= budget:
                text, used, full = whole, [], True
            else:
                items = ai.chunks(pages, first, last)
                order = None
                emb = s["ai_embed_model"]
                if emb:
                    try:
                        wk.status.emit("Procurando os trechos ligados à pergunta…")
                        search = q + " " + " ".join(x for x, _ in hist[-1:])
                        tdb = ai.ThreadDb(db_path)      # o sqlite3 não pode ser usado entre threads
                        try:
                            order = ai.rank_embeddings(tdb, s["ai_host"], emb, search, items, wk.stopped,
                                                       lambda n, t: wk.status.emit(
                                                           f"Preparando a busca por sentido: {n} de {t} trechos "
                                                           "(só na primeira vez)…"))
                        finally:
                            tdb.close()
                    except ai.OllamaError as e:
                        wk.status.emit(f"Busca por sentido indisponível ({str(e)[:80]}…); usando palavras-chave.")
                        order = None
                if order is None:
                    order = ai.rank_keywords(q + " " + " ".join(x for x, _ in hist[-1:]), items)
                text, used = ai.pick_passages(order, items, budget)
                full = False
            return wk.stream(s, ai.question_messages(row, text, q, hist, full, used), "Respondendo",
                             num_predict=1500)

        self.question.clear()
        self._pending_q = q
        self._start(f"Pergunta: {q}{self._scope_text()}", job, ("question", q, pdf_id))

    def _scope_text(self):
        mode = self.scope.currentData()
        if mode == "current":
            return f" (p. {self.current_page()})"
        if mode == "range":
            a, b = sorted((self.p_from.value(), self.p_to.value()))
            return f" (p. {a}–{b})"
        return ""

    def stop(self):
        if self.busy():
            self.worker.stop()
            self.status.setText("Parando…")

    def _on_chunk(self, piece):
        self._live += piece
        if not self._render_timer.isActive():
            self._render_timer.start()

    def _done(self, title, kind, text, err, s, w=None):
        pdf_id = kind[2]
        self._clock.stop()
        extra = self._learn(w) if w is not None else ""
        if err == "parado":
            self.status.setText("Parado.")
            if self._live.strip():
                text = self._live + "\n\n*(interrompido)*"
        elif err:
            self.status.setText("Não deu certo.")
            self._live = ""
            self.worker = None
            self._render(); self._update_buttons()
            QMessageBox.warning(self, "Assistente de IA", err)
            return
        else:
            self.status.setText(f"Pronto ({s['ai_model']}, {_dur(time.time() - self._t_start)}).{extra}")
        self.worker = None
        self._live = ""
        if text.strip():
            self.transcript.setdefault(pdf_id, []).append((title, text.strip(), s["ai_model"]))
            if kind[0] == "question":
                self.history.setdefault(pdf_id, []).append((kind[1], text.strip()))
            self.last = (kind, title, text.strip(), s["ai_model"])
        self._render()
        self._update_buttons()
        if getattr(self, "_pending_pdf", None) not in (None, self.pdf_id):
            self.set_pdf(self._pending_pdf)

    def _learn(self, w):
        """Guarda o que aprendeu sobre o modelo: o contexto que coube na memória e quantos
        caracteres cabem em cada token (para dividir os próximos PDFs na medida certa)."""
        notes = []
        if w.model and w.ctx:
            per = dict(self.s["ai_ctx_model"] or {})
            if w.ctx_reduced:
                per[w.model] = w.ctx
                self.s["ai_ctx_model"] = per
                notes.append(f" Faltou memória com o contexto escolhido; usei {w.ctx // 1024} mil tokens "
                             "e vou lembrar disso para este modelo.")
        if w.model and w.measured:
            ratios = dict(self.s["ai_ratio"] or {})
            old = ratios.get(w.model)
            ratios[w.model] = round(w.measured if old is None else (old + w.measured) / 2, 2)
            self.s["ai_ratio"] = ratios
        if w.truncated:
            notes.append(" Aviso: o texto encheu o contexto inteiro; a próxima vez ele será dividido em mais partes.")
        if w.gpu is not None and w.gpu < 0.95:
            notes.append(f" O modelo ficou {w.gpu:.0%} na placa de vídeo e o resto no processador, por isso fica "
                         "mais lento; um contexto menor ou um modelo menor deixa tudo mais rápido.")
        return "".join(notes)

    # ---------- exibição ----------
    def _render(self):
        max_page = len(self.pages) if self.pages else None
        parts = []
        shift = lambda md: re.sub(r"^(#{1,4}) ", lambda m: "#" * min(6, len(m.group(1)) + 2) + " ", md, flags=re.M)
        for title, body, model in self.transcript.get(self.pdf_id, []):
            parts.append(f"## {title}\n\n{shift(ai.link_pages(body, self.pdf_id, max_page))}\n\n"
                         f"<small>({model})</small>")
        if self.busy():
            parts.append(f"## {self._live_title}\n\n{shift(ai.link_pages(self._live, self.pdf_id, max_page)) or '…'}")
        if not parts:
            parts.append("Escolha o tipo de resumo e clique em **Resumir**, ou escreva uma pergunta.\n\n"
                         "Para PDFs longos, o assistente lê por partes e depois junta tudo. "
                         "Nas perguntas, ele usa só os trechos mais ligados ao que você perguntou.")
        bar = self.out.verticalScrollBar()
        at_end = bar.value() >= bar.maximum() - 30
        self.out.setMarkdown("\n\n---\n\n".join(parts))
        if at_end or self.busy():
            self.out.moveCursor(QTextCursor.End)
            bar.setValue(bar.maximum())

    def _update_buttons(self):
        busy = self.busy()
        has = self.row is not None
        self.sum_btn.setEnabled(has and not busy)
        self.ask_btn.setEnabled(has and not busy)
        self.question.setEnabled(has)
        self.stop_btn.setEnabled(busy)
        done = self.last is not None and self.last[0][2] == self.pdf_id and not busy
        self.note_btn.setEnabled(done)
        self.copy_btn.setEnabled(done)
        self.abs_btn.setEnabled(done and self.last[0][0] == "summary")
        self.clear_btn.setEnabled(bool(self.transcript.get(self.pdf_id)) and not busy)

    def _anchor(self, url):
        if url.scheme() == "pdfexplorer":
            self.linkClicked.emit(url.toString())
        else:
            QDesktopServices.openUrl(url)

    # ---------- saída ----------
    def to_note(self):
        if not self.last:
            return
        kind, title, text, model = self.last
        if kind[0] == "question":
            title = f"Pergunta à IA: {kind[1]}"
        else:
            title = f"{ai.SUMMARY_BY_KEY[kind[1]][0]} (IA){self._scope_from_title(title)}"
        block = ai.note_block(title, text, model, kind[2], len(self.pages or []) or None)
        self.insertToNote.emit(kind[2], block)
        self.status.setText("Inserido no fim da nota.")

    @staticmethod
    def _scope_from_title(title):
        i = title.rfind(" (p.")
        return title[i:] if i >= 0 else ""

    def to_abstract(self):
        if not self.last or self.last[0][0] != "summary":
            return
        kind, _t, text, _m = self.last
        row = self.db.pdf(kind[2])
        plain = ai.strip_markdown(text)
        if row["abstract"] and row["abstract"].strip():
            if QMessageBox.question(self, "Salvar no campo Resumo",
                                    "Este PDF já tem um resumo. Trocar pelo resumo da IA?") != QMessageBox.Yes:
                return
        self.db.update_pdf(kind[2], abstract=plain)
        self.abstractSaved.emit(kind[2])
        self.status.setText("Resumo gravado nas informações do PDF.")

    def copy(self):
        if self.last:
            QGuiApplication.clipboard().setText(self.last[2])
            self.status.setText("Copiado.")

    def clear(self):
        self.transcript.pop(self.pdf_id, None)
        self.history.pop(self.pdf_id, None)
        self.last = None
        self._render(); self._update_buttons()

    def closeEvent(self, e):
        self.stop()
        super().closeEvent(e)
