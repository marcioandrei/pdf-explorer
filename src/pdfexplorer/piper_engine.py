"""Vozes neurais Piper (offline), com a mesma "cara" do QTextToSpeech usada pelo tts.py.

O Piper (https://github.com/OHF-Voice/piper1-gpl, GPL-3.0) transforma texto em áudio com um modelo
.onnx. Os modelos ficam na pasta Vozes, ao lado do executável (cada voz = arquivo .onnx + .onnx.json).
A síntese roda numa thread separada e o áudio toca pelo Qt Multimedia (QAudioSink).
Enquanto uma frase toca, a seguinte já é preparada, para não haver pausa entre as frases.
"""
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QLocale, QObject, QTimer, Signal
from PySide6.QtTextToSpeech import QTextToSpeech

from . import paths

VOZES = paths.VOZES
State = QTextToSpeech.State


def available():
    """O Piper está instalado (no .exe ele vem junto)?"""
    try:
        import piper_tts  # noqa: F401
        import onnxruntime  # noqa: F401
        return True
    except Exception:  # noqa: BLE001
        return False


class PiperVoiceInfo:
    """Uma voz Piper, com os métodos de QVoice que o tts.py usa (name, locale)."""

    def __init__(self, model: Path):
        self.model = model
        self._locale = QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil)
        self._name = model.stem
        try:
            cfg = json.loads(Path(str(model) + ".json").read_text(encoding="utf-8"))
            code = (cfg.get("language") or {}).get("code") or (cfg.get("espeak") or {}).get("voice", "")
            if code:
                self._locale = QLocale(code.replace("-", "_"))
            ds = cfg.get("dataset")
            quality = (cfg.get("audio") or {}).get("quality")
            if ds:
                self._name = ds.capitalize() + (f" ({quality})" if quality else "")
        except Exception:  # noqa: BLE001
            pass

    def name(self):
        return self._name

    def locale(self):
        return self._locale


def find_voices():
    folders = [VOZES]
    out = []
    for d in folders:
        if d.exists():
            for m in sorted(d.glob("*.onnx")):
                if Path(str(m) + ".json").exists():
                    out.append(PiperVoiceInfo(m))
    return out


class PiperSpeech(QObject):
    """Imita o pedaço do QTextToSpeech de que o SpeechReader precisa."""
    stateChanged = Signal(object)
    errorOccurred = Signal(object, str)
    sayingWord = Signal(str, int, int, int)     # palavra, id, início, tamanho (como no Qt)
    _synthesized = Signal(int, object)          # geração, (áudio, taxa) ou exceção

    def __init__(self, parent=None):
        super().__init__(parent)
        self._state = State.Ready
        self._error = ""
        self._rate = 0.0
        self._voices = find_voices()
        self._voice = self._voices[0] if self._voices else None
        self._model = None            # PiperVoice carregado
        self._model_path = None
        self._lock = threading.Lock()
        self._pool = ThreadPoolExecutor(max_workers=1)
        self._cache = {}              # (modelo, escala, texto) -> Future
        self._gen = 0
        self._text = ""
        self._sink = None
        self._buffer = None
        self._total_us = 0
        self._last_word = None
        self._word_timer = QTimer(self, interval=60, timeout=self._tick_word)
        self._synthesized.connect(self._on_synth)

    # ---------- API parecida com a do QTextToSpeech ----------
    def engine(self):
        return "piper"

    def state(self):
        return self._state

    def errorString(self):
        return self._error

    def engineCapabilities(self):
        C = QTextToSpeech.Capability
        return C.Speak | C.PauseResume | C.WordByWordProgress

    def availableLocales(self):
        seen, out = set(), []
        for v in self._voices:
            if v.locale().name() not in seen:
                seen.add(v.locale().name()); out.append(v.locale())
        return out

    def locale(self):
        return self._voice.locale() if self._voice else QLocale()

    def setLocale(self, loc):
        self._loc_filter = loc

    def availableVoices(self):
        loc = getattr(self, "_loc_filter", None)
        return [v for v in self._voices if loc is None or v.locale().name() == loc.name()]

    def voice(self):
        return self._voice if self._voice else _NoVoice()

    def setVoice(self, v):
        if isinstance(v, PiperVoiceInfo):
            self._voice = v

    def setRate(self, r):
        self._rate = float(r)

    def rate(self):
        return self._rate

    def say(self, text):
        self._halt()
        self._gen += 1
        self._text = text
        if self._voice is None:
            self._fail("Nenhuma voz Piper foi encontrada na pasta Vozes.")
            return
        self._set_state(State.Speaking)
        fut = self._future(text)
        gen = self._gen
        fut.add_done_callback(lambda f: self._synthesized.emit(gen, f))

    def prefetch(self, text):
        """Prepara o áudio da próxima frase enquanto a atual toca."""
        if self._voice is not None and text:
            self._future(text)

    def pause(self, _hint=None):
        if self._state == State.Speaking:
            if self._sink is not None:
                self._sink.suspend()
            self._word_timer.stop()
            self._set_state(State.Paused)

    def resume(self):
        if self._state == State.Paused:
            self._set_state(State.Speaking)
            if self._sink is not None:
                self._sink.resume()
                self._word_timer.start()

    def stop(self, _hint=None):
        self._gen += 1
        self._halt()
        if self._state in (State.Speaking, State.Paused):
            self._set_state(State.Ready)

    # ---------- interno ----------
    def _set_state(self, s):
        if s != self._state:
            self._state = s
            self.stateChanged.emit(s)

    def _fail(self, msg):
        self._halt()
        self._error = msg
        self._set_state(State.Error)
        self.errorOccurred.emit(None, msg)
        self._state = State.Ready

    def _scale(self):
        # velocidade -1..1 -> duração dos fonemas (menor = mais rápido)
        return round(2 ** (-1.2 * self._rate), 3)

    def _future(self, text):
        key = (str(self._voice.model), self._scale(), text)
        fut = self._cache.get(key)
        if fut is None:
            if len(self._cache) > 40:
                self._cache = {k: f for k, f in self._cache.items() if not f.done()}
            fut = self._pool.submit(self._synth, self._voice.model, self._scale(), text)
            self._cache[key] = fut
        return fut

    def _synth(self, model, scale, text):
        """Roda na thread de síntese."""
        from piper_tts import PiperVoice, SynthesisConfig
        with self._lock:
            if self._model_path != model:
                self._model = PiperVoice.load(str(model))
                self._model_path = model
            voice = self._model
        chunks = list(voice.synthesize(text, SynthesisConfig(length_scale=scale)))
        if not chunks:
            return b"", voice.config.sample_rate
        audio = b"".join(c.audio_int16_bytes for c in chunks)
        # um respiro curto no fim da frase
        audio += b"\0\0" * int(chunks[0].sample_rate * 0.12)
        return audio, chunks[0].sample_rate

    def _on_synth(self, gen, fut):
        if gen != self._gen or self._state not in (State.Speaking, State.Paused):
            return
        try:
            audio, rate = fut.result()
        except Exception as e:  # noqa: BLE001
            self._fail(f"Erro ao gerar a voz Piper: {e}")
            return
        if not audio:
            self._set_state(State.Ready)
            return
        self._play(audio, rate)

    def _make_sink(self, rate):
        from PySide6.QtMultimedia import QAudioFormat, QAudioSink, QMediaDevices
        fmt = QAudioFormat()
        fmt.setSampleRate(rate)
        fmt.setChannelCount(1)
        fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        dev = QMediaDevices.defaultAudioOutput()
        if dev.isNull():
            raise RuntimeError("Nenhuma saída de som foi encontrada (alto-falante ou fone).")
        return QAudioSink(dev, fmt, self)

    def _play(self, audio, rate):
        try:
            self._sink = self._make_sink(rate)
        except Exception as e:  # noqa: BLE001
            self._fail(str(e))
            return
        self._buffer = QBuffer(self)
        self._buffer.setData(QByteArray(audio))
        self._buffer.open(QIODevice.ReadOnly)
        self._total_us = len(audio) // 2 * 1_000_000 // rate
        self._last_word = None
        self._sink.start(self._buffer)
        if self._state == State.Paused:
            self._sink.suspend()
        else:
            self._word_timer.start()

    def _check_sink(self):
        """Confere se a frase acabou de tocar. (O sinal stateChanged do QAudioSink não chega ao
        Python no PySide6 6.12, por isso o estado é consultado pelo temporizador.)"""
        from PySide6.QtMultimedia import QtAudio
        st = self._sink.state()
        if st == QtAudio.State.IdleState or (st == QtAudio.State.ActiveState and self._buffer is not None
                                              and self._buffer.atEnd() and self._sink.bytesFree() >= self._sink.bufferSize()):
            self._halt()
            self._set_state(State.Ready)
            return True
        if st == QtAudio.State.StoppedState and self._sink.error() not in (QtAudio.Error.NoError,
                                                                           QtAudio.Error.UnderrunError):
            self._fail("Erro ao tocar o som (" + str(self._sink.error()) + ").")
            return True
        return False

    def _halt(self):
        self._word_timer.stop()
        sink, self._sink = self._sink, None
        if sink is not None:
            sink.stop()
            sink.deleteLater()
        if self._buffer is not None:
            self._buffer.close()
            self._buffer.deleteLater()
            self._buffer = None

    def _tick_word(self):
        """O Piper não diz qual palavra está tocando: estima pela fração do áudio já tocada."""
        if self._sink is None or self._state != State.Speaking:
            return
        if self._check_sink() or not self._total_us or not self._text:
            return
        frac = min(1.0, self._sink.processedUSecs() / self._total_us / 0.93)
        pos = min(len(self._text) - 1, int(frac * len(self._text)))
        t = self._text
        if t[pos].isspace():
            pos = min(len(t) - 1, pos + 1)
        a = pos
        while a > 0 and not t[a - 1].isspace():
            a -= 1
        b = pos
        while b < len(t) and not t[b].isspace():
            b += 1
        if b > a and (a, b) != self._last_word:
            self._last_word = (a, b)
            self.sayingWord.emit(t[a:b], self._gen, a, b - a)

    def reload_voices(self, removing=None):
        """Relê a pasta Vozes (depois de baixar ou remover vozes). removing = chave que vai ser apagada."""
        self.stop()
        with self._lock:
            if removing and self._model_path is not None and Path(self._model_path).stem == removing:
                self._model = self._model_path = None
        self._cache = {}
        self._voices = [v for v in find_voices() if v.model.stem != removing]
        cur = self._voice.model if self._voice else None
        self._voice = next((v for v in self._voices if v.model == cur), self._voices[0] if self._voices else None)

    def shutdown(self):
        self.stop()
        self._pool.shutdown(wait=False, cancel_futures=True)


class _NoVoice:
    def name(self):
        return ""

    def locale(self):
        return QLocale()
