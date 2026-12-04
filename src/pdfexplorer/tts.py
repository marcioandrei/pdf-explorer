"""Leitura em voz alta (texto para fala), sem internet.

Mecanismos: "piper" (vozes neurais Piper, modelos na pasta Vozes; ver piper_engine.py) e, pelo
QtTextToSpeech, "winrt" (vozes modernas do Windows 10/11, como Microsoft Maria e Microsoft Daniel
em português do Brasil) e "sapi" (vozes clássicas do Windows).
O texto é lido frase por frase; cada frase guarda de onde veio na página (índices de caracteres
do leitor), para o painel do PDF poder destacar o que está sendo lido.
"""
import re

from PySide6.QtCore import QLocale, QObject, QTimer, Signal
from PySide6.QtTextToSpeech import QTextToSpeech

from . import piper_engine

ENGINE_NAMES = {"piper": "Piper (vozes neurais)", "winrt": "Windows (vozes modernas)", "sapi": "Windows SAPI (vozes clássicas)",
                "speechd": "Speech Dispatcher", "mock": "Teste (sem som)"}
RATES = [(-0.6, "Muito lenta"), (-0.3, "Lenta"), (0.0, "Normal"), (0.25, "Rápida"),
         (0.5, "Muito rápida"), (0.8, "Máxima")]
MAX_SEGMENT = 280          # frases muito longas são cortadas numa vírgula ou espaço
_SENTENCE_END = re.compile(r"[.!?…]['\"”’)\]]*\s")


def engines():
    """Mecanismos disponíveis, o preferido primeiro (o de teste fica de fora)."""
    found = [e for e in QTextToSpeech.availableEngines() if e != "mock"]
    if piper_engine.available():
        found.append("piper")
    order = {"piper": 0, "winrt": 1, "sapi": 2}
    return sorted(found, key=lambda e: order.get(e, 2))


def segments_from_chars(chars, start=0, end=None):
    """Divide os caracteres de uma página (x0, y0, x1, y1, letra, linha) em frases.

    Devolve [(texto, início, fim, mapa)], onde início/fim são índices em chars e mapa[k] é o
    índice em chars da k-ésima letra do texto (ou None para espaços inseridos)."""
    end = len(chars) if end is None else min(end, len(chars))
    text, index, last_line = [], [], None
    for n in range(start, end):
        c, line = chars[n][4], chars[n][5]
        if last_line is not None and line != last_line:
            # quebra de linha: junta palavra hifenizada ("conhe-" + "cimento"), senão vira espaço
            if text and text[-1] == "-" and len(text) > 1 and text[-2].isalpha() and c.islower():
                text.pop(); index.pop()
            elif text and not text[-1].isspace():
                text.append(" "); index.append(None)
        last_line = line
        if c.isspace():
            if text and text[-1].isspace():
                continue
            c = " "
        text.append(c); index.append(n)
    s = "".join(text)
    out, pos = [], 0
    while pos < len(s):
        while pos < len(s) and s[pos].isspace():
            pos += 1
        if pos >= len(s):
            break
        m = _SENTENCE_END.search(s, pos)
        stop = m.end() if m else len(s)
        if stop - pos > MAX_SEGMENT:
            cut = max(s.rfind(", ", pos, pos + MAX_SEGMENT), s.rfind("; ", pos, pos + MAX_SEGMENT))
            if cut <= pos + 40:
                cut = s.rfind(" ", pos, pos + MAX_SEGMENT)
            stop = cut + 1 if cut > pos else pos + MAX_SEGMENT
        piece = s[pos:stop].rstrip()
        ids = [i for i in index[pos:pos + len(piece)] if i is not None]
        if ids and any(ch.isalnum() for ch in piece):
            out.append((piece, ids[0], ids[-1] + 1, index[pos:pos + len(piece)]))
        pos = stop
    return out


def segments_from_text(text):
    """Frases de um texto solto (sem posição na página)."""
    chars = [(0, 0, 0, 0, c, 0) for c in " ".join(text.split())]
    return [(t, None, None, None) for t, *_ in segments_from_chars(chars)]


class SpeechReader(QObject):
    """Lê uma sequência de frases. A fonte das frases é uma função que, dada a página, devolve a
    lista de frases daquela página; assim o texto de páginas seguintes só é preparado quando preciso."""
    stateChanged = Signal(str)                 # "idle" | "speaking" | "paused"
    segmentStarted = Signal(int, int, int)     # página, início, fim (índices de caracteres)
    wordStarted = Signal(int, int, int)        # página, início, fim da palavra
    finished = Signal(bool)                    # True se leu até o fim (False se foi parado)
    error = Signal(str)
    pageStarted = Signal(int)

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.tts = None
        self.state = "idle"
        self._queue = []          # frases da página atual: (texto, início, fim, mapa)
        self._pos = 0
        self._page = None
        self._last_page = None
        self._source = None       # função página -> frases
        self._waiting = False     # esperando o fim da frase que foi mandada falar
        self._spoken = False      # a frase atual chegou a começar (estado Speaking)
        self._resume_pos = None   # pausa emulada (mecanismo sem pausa): recomeça a frase
        self._say_id = 0
        self._voices = None
        self._other_voices = {}

    # ---------- mecanismo e vozes ----------
    def engine(self):
        if self.tts is None:
            avail = list(QTextToSpeech.availableEngines()) + (["piper"] if piper_engine.available() else [])
            name = self.settings["tts_engine"]
            if name not in avail:
                # padrão: Piper, se houver alguma voz na pasta Vozes; senão as vozes do Windows
                engs = [e for e in engines() if e != "piper" or piper_engine.find_voices()]
                name = (engs or [""])[0]
            if name == "piper":
                self.tts = piper_engine.PiperSpeech(self)
            else:
                self.tts = QTextToSpeech(name, self) if name else QTextToSpeech(self)
            self.tts.stateChanged.connect(self._on_state)
            self.tts.errorOccurred.connect(lambda _r, msg: self._fail(msg))
            try:
                self.tts.sayingWord.connect(self._on_word)
            except (AttributeError, TypeError):
                pass
            self._apply_voice()
            self.tts.setRate(float(self.settings["tts_rate"]))
        return self.tts

    def engine_name(self):
        return self.engine().engine()

    def set_engine(self, name):
        self.stop()
        self.settings["tts_engine"] = name
        self.settings["tts_voice"] = ""
        if self.tts is not None:
            if hasattr(self.tts, "shutdown"):
                self.tts.shutdown()
            self.tts.deleteLater()
            self.tts = None
        self._voices = None
        self.engine()

    def _all_voices(self):
        """Todas as vozes do mecanismo (o Qt só lista as do idioma atual, então percorre os idiomas)."""
        tts = self.engine()
        if self._voices is None:
            cur_loc, cur_voice = tts.locale(), tts.voice()
            seen, out = set(), []
            for loc in tts.availableLocales():
                tts.setLocale(loc)
                for v in tts.availableVoices():
                    key = (v.name(), v.locale().name())
                    if key not in seen:
                        seen.add(key); out.append(v)
            tts.setLocale(cur_loc)
            if cur_voice.name():
                tts.setVoice(cur_voice)
            self._voices = out
        return self._voices

    def voices(self):
        """Vozes do mecanismo atual, as de português (do Brasil) primeiro."""
        pt = QLocale.Language.Portuguese
        return sorted(self._all_voices(), key=lambda v: (v.locale().language() != pt,
                                                         v.locale().territory() != QLocale.Country.Brazil,
                                                         v.locale().name(), v.name()))

    def _apply_voice(self):
        if self.tts is None:
            return
        vs = self.voices()
        want = self.settings["tts_voice"]
        voice = next((v for v in vs if v.name() == want), None) if want else None
        if voice is None:
            pt = [v for v in vs if v.locale().language() == QLocale.Language.Portuguese]
            voice = next((v for v in pt if "maria" in v.name().lower()), pt[0] if pt else None)
        if voice is None:
            return        # sem voz em português: fica a voz padrão do Windows
        self.tts.setLocale(voice.locale())
        self.tts.setVoice(voice)

    def voice_groups(self):
        """[(mecanismo, [vozes])] de todos os mecanismos, para o menu Voz."""
        groups = []
        cur = self.engine_name()
        for e in engines():
            if e == cur:
                groups.append((e, self.voices()))
            elif e == "piper":
                groups.append((e, piper_engine.find_voices()))
            else:
                if e not in self._other_voices:
                    t = QTextToSpeech(e)
                    seen, vs = set(), []
                    for loc in t.availableLocales():
                        t.setLocale(loc)
                        for v in t.availableVoices():
                            if (v.name(), v.locale().name()) not in seen:
                                seen.add((v.name(), v.locale().name())); vs.append(v)
                    t.deleteLater()
                    self._other_voices[e] = vs
                groups.append((e, self._other_voices[e]))
        return groups

    def choose(self, engine, voice):
        """Escolhe a voz, trocando de mecanismo se for preciso."""
        if engine != self.engine_name():
            # troca de mecanismo no meio da leitura: continua da mesma frase com a voz nova
            snap = None
            if self.state != "idle":
                snap = (self._source, self._page, self._last_page, self._queue, self._pos)
            self.set_engine(engine)
            match = next((v for v in self.voices() if v.name() == voice.name()), None)
            if match is not None:
                self.set_voice(match)
            if snap:
                self._source, self._page, self._last_page, self._queue, self._pos = snap
                self._set_state("speaking")
                self._speak_current()
            return
        self.set_voice(voice)

    def refresh_voices(self, removing=None):
        """A pasta Vozes mudou (voz baixada ou removida)."""
        if self.state != "idle" and removing:
            self.stop()
        self._voices = None
        self._other_voices = {}
        if isinstance(self.tts, piper_engine.PiperSpeech):
            self.tts.reload_voices(removing)
            if removing and self.settings["tts_voice"] and not any(
                    v.name() == self.settings["tts_voice"] for v in self.tts.availableVoices()):
                self.settings["tts_voice"] = ""
            self._apply_voice()

    def current_voice_name(self):
        return self.engine().voice().name()

    def set_voice(self, voice):
        self.settings["tts_voice"] = voice.name()
        tts = self.engine()
        restart = self.state == "speaking"
        if restart:
            self._interrupt()
        tts.setLocale(voice.locale())
        tts.setVoice(voice)
        if restart:
            self._speak_current()

    def set_rate(self, rate):
        self.settings["tts_rate"] = rate
        tts = self.engine()
        tts.setRate(float(rate))
        if self.state == "speaking":
            # a velocidade só vale para a próxima fala: repete a frase atual já na nova velocidade
            self._interrupt()
            self._speak_current()

    # ---------- leitura ----------
    def start(self, source, first_page, last_page=None, first_segments=None):
        """source(página) -> frases; lê de first_page até last_page (None = até o fim do documento,
        que acontece quando source devolve None)."""
        self.stop()
        self.engine()
        self._source = source
        self._page = first_page
        self._last_page = last_page
        self._queue = first_segments if first_segments is not None else (source(first_page) or [])
        self._pos = 0
        self._set_state("speaking")
        if first_page is not None:
            self.pageStarted.emit(first_page)
        self._advance_if_empty()

    def start_text(self, text):
        self.start(lambda _p: None, None, None, segments_from_text(text))

    def toggle_pause(self):
        if self.state == "speaking":
            self.pause()
        elif self.state == "paused":
            self.resume()

    def pause(self):
        if self.state != "speaking":
            return
        tts = self.engine()
        if tts.engineCapabilities() & QTextToSpeech.Capability.PauseResume:
            tts.pause(QTextToSpeech.BoundaryHint.Immediate)
        else:
            self._interrupt()
            self._resume_pos = self._pos
        self._set_state("paused")

    def resume(self):
        if self.state != "paused":
            return
        self._set_state("speaking")
        if self._resume_pos is not None:
            self._pos, self._resume_pos = self._resume_pos, None
            self._speak_current()
        else:
            self.engine().resume()

    def stop(self):
        was = self.state != "idle"
        self._queue, self._source, self._resume_pos = [], None, None
        self._waiting = False
        if self.tts is not None and self.tts.state() in (QTextToSpeech.State.Speaking,
                                                          QTextToSpeech.State.Paused):
            self.tts.stop(QTextToSpeech.BoundaryHint.Immediate)
        self._set_state("idle")
        if was:
            self.finished.emit(False)

    # ---------- interno ----------
    def _set_state(self, s):
        if s != self.state:
            self.state = s
            self.stateChanged.emit(s)

    def _interrupt(self):
        self._waiting = False
        if self.tts is not None:
            self.tts.stop(QTextToSpeech.BoundaryHint.Immediate)

    def _advance_if_empty(self):
        """Passa para as próximas páginas até achar frases, ou termina."""
        guard = 0
        while self._pos >= len(self._queue):
            if self._source is None or self._page is None or (
                    self._last_page is not None and self._page >= self._last_page):
                self._done()
                return
            nxt = self._source(self._page + 1)
            if nxt is None:
                self._done()
                return
            self._page += 1
            self._queue, self._pos = nxt, 0
            self.pageStarted.emit(self._page)
            guard += 1
            if guard > 100000:
                self._done()
                return
        self._speak_current()

    def _speak_current(self):
        if self.state != "speaking" or self._pos >= len(self._queue):
            return
        text, a, b, _map = self._queue[self._pos]
        if a is not None and self._page is not None:
            self.segmentStarted.emit(self._page, a, b)
        self._waiting, self._spoken = True, False
        self._say_id += 1
        tts = self.engine()
        tts.say(text)
        if hasattr(tts, "prefetch") and self._pos + 1 < len(self._queue):
            tts.prefetch(self._queue[self._pos + 1][0])

    def _on_state(self, st):
        if st == QTextToSpeech.State.Speaking:
            self._spoken = True
        elif st == QTextToSpeech.State.Ready and self._waiting and self.state == "speaking":
            if self._spoken:
                self._next()
            else:
                # "pronto" sem ter começado: pode ser o fim de uma fala interrompida há pouco.
                # Se a frase nova não começar logo, considera que já terminou (frase vazia).
                sid = self._say_id
                QTimer.singleShot(600, lambda: self._check_stuck(sid))
        elif st == QTextToSpeech.State.Error:
            self._fail(self.tts.errorString() if self.tts else "")

    def _next(self):
        self._waiting = False
        self._pos += 1
        # devolve o controle ao Qt antes da próxima frase (alguns mecanismos não aceitam say()
        # de dentro do aviso de fim)
        QTimer.singleShot(0, self._advance_if_empty)

    def _check_stuck(self, sid):
        if (sid == self._say_id and self._waiting and not self._spoken and self.state == "speaking"
                and self.tts is not None and self.tts.state() == QTextToSpeech.State.Ready):
            self._next()

    def _on_word(self, _word, _id, start, length):
        if self.state != "speaking" or self._page is None or self._pos >= len(self._queue):
            return
        _text, a, _b, mapping = self._queue[self._pos]
        if mapping is None or a is None:
            return
        ids = [i for i in mapping[start:start + length] if i is not None]
        if ids:
            self.wordStarted.emit(self._page, ids[0], ids[-1] + 1)

    def _done(self):
        self._queue, self._source = [], None
        self._waiting = False
        self._set_state("idle")
        self.finished.emit(True)

    def _fail(self, msg):
        if self.state == "idle":
            return
        self._queue, self._source = [], None
        self._waiting = False
        self._set_state("idle")
        self.error.emit(msg or "O mecanismo de voz do Windows informou um erro.")
