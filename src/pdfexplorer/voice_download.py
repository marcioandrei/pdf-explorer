"""Janela "Baixar mais vozes": catálogo de vozes Piper por idioma, com download e remoção.

O catálogo (voices.json) e as vozes vêm do repositório oficial rhasspy/piper-voices no Hugging Face.
Cada voz são dois arquivos (.onnx e .onnx.json), gravados na pasta Vozes ao lado do programa.
Só esta janela usa a internet; a leitura em si continua offline.
"""
import hashlib
import json
import threading
import urllib.request
from pathlib import Path

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QHBoxLayout, QHeaderView, QLabel,
                               QMessageBox, QProgressBar, QPushButton, QTableWidget, QTableWidgetItem,
                               QVBoxLayout)

from . import paths

BASE_URL = "https://huggingface.co/rhasspy/piper-voices/resolve/main/"
USER_AGENT = "pdf-explorer/1.0 (leitura em voz alta)"
QUALITY = {"x_low": "muito baixa", "low": "baixa", "medium": "média", "high": "alta"}
QUALITY_ORDER = {"x_low": 0, "low": 1, "medium": 2, "high": 3}


def vozes_dir() -> Path:
    return paths.VOZES


def _open(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    return urllib.request.urlopen(req, timeout=timeout)


def voice_files(key, info):
    """[(caminho no repositório, nome local, tamanho, md5)] do modelo e da configuração."""
    out = []
    for path, meta in (info.get("files") or {}).items():
        name = path.rsplit("/", 1)[-1]
        if name.endswith(".onnx") or name.endswith(".onnx.json"):
            out.append((path, name, int(meta.get("size_bytes") or 0), meta.get("md5_digest") or ""))
    if len(out) < 2:
        # catálogo sem a lista de arquivos: monta o caminho pelo padrão do repositório
        lang = info.get("language") or {}
        code = lang.get("code") or key.split("-")[0]
        family = lang.get("family") or code.split("_")[0]
        folder = f"{family}/{code}/{info.get('name')}/{info.get('quality')}/"
        out = [(folder + key + ".onnx", key + ".onnx", 0, ""),
               (folder + key + ".onnx.json", key + ".onnx.json", 0, "")]
    out.sort(key=lambda f: f[1].endswith(".json"))   # modelo primeiro, configuração por último
    return out


def installed(key):
    d = vozes_dir()
    return (d / f"{key}.onnx").exists() and (d / f"{key}.onnx.json").exists()


def human_size(n):
    return f"{n / 1_000_000:.0f} MB" if n >= 1_000_000 else f"{max(1, n // 1000)} kB"


class _Worker(QObject):
    catalog = Signal(object)            # dict ou exceção
    progress = Signal(int, int)         # bytes baixados, total
    done = Signal(str, object)          # chave da voz, None ou exceção

    def __init__(self):
        super().__init__()
        self.cancel = threading.Event()

    def load_catalog(self):
        def run():
            try:
                with _open(BASE_URL + "voices.json?download=true") as r:
                    self.catalog.emit(json.loads(r.read().decode("utf-8")))
            except Exception as e:  # noqa: BLE001
                self.catalog.emit(e)
        threading.Thread(target=run, daemon=True).start()

    def download(self, key, files):
        self.cancel.clear()

        def run():
            dest = vozes_dir()
            dest.mkdir(parents=True, exist_ok=True)
            total = sum(f[2] for f in files) or 0
            got = 0
            parts = []
            try:
                for path, name, size, md5 in files:
                    part = dest / (name + ".part")
                    parts.append((part, dest / name))
                    h = hashlib.md5()
                    with _open(BASE_URL + path + "?download=true", timeout=60) as r, open(part, "wb") as f:
                        if not total:
                            total = int(r.headers.get("Content-Length") or 0)
                        while True:
                            if self.cancel.is_set():
                                raise InterruptedError("cancelado")
                            chunk = r.read(256 * 1024)
                            if not chunk:
                                break
                            f.write(chunk); h.update(chunk)
                            got += len(chunk)
                            self.progress.emit(got, total)
                    if size and part.stat().st_size != size:
                        raise IOError(f"{name}: o download veio incompleto")
                    if md5 and h.hexdigest() != md5:
                        raise IOError(f"{name}: o arquivo baixado está corrompido")
                # só passa a valer quando os dois arquivos chegaram inteiros (a configuração por último)
                for part, final in parts:
                    part.replace(final)
                self.done.emit(key, None)
            except Exception as e:  # noqa: BLE001
                for part, _final in parts:
                    try:
                        part.unlink()
                    except OSError:
                        pass
                self.done.emit(key, e)
        threading.Thread(target=run, daemon=True).start()


class VoiceDownloadDialog(QDialog):
    """Lista as vozes Piper de um idioma; baixa ou remove a voz escolhida."""
    voicesChanged = Signal()
    aboutToRemove = Signal(str)       # avisa antes de apagar (para soltar a voz se estiver em uso)

    def __init__(self, parent=None, language="pt_BR"):
        super().__init__(parent)
        self.setWindowTitle("Baixar mais vozes (Piper)")
        self.resize(640, 460)
        self.catalog = {}
        self._busy = None
        self._want_lang = language
        self.worker = _Worker()
        self.worker.catalog.connect(self._on_catalog)
        self.worker.progress.connect(self._on_progress)
        self.worker.done.connect(self._on_done)

        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(QLabel("Idioma:"))
        self.lang = QComboBox()
        self.lang.setMinimumWidth(260)
        self.lang.currentIndexChanged.connect(self._fill_table)
        top.addWidget(self.lang, 1)
        lay.addLayout(top)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Voz", "Qualidade", "Tamanho", "Situação"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        for c in (1, 2, 3):
            hh.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        self.table.itemSelectionChanged.connect(self._update_buttons)
        self.table.itemDoubleClicked.connect(lambda _it: self._download())
        lay.addWidget(self.table, 1)
        self.status = QLabel("Carregando a lista de vozes da internet...")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        self.bar = QProgressBar(); self.bar.setVisible(False)
        lay.addWidget(self.bar)
        btns = QHBoxLayout()
        self.get_btn = QPushButton("Baixar")
        self.get_btn.clicked.connect(self._download)
        self.rm_btn = QPushButton("Remover")
        self.rm_btn.clicked.connect(self._remove)
        self.cancel_btn = QPushButton("Cancelar download")
        self.cancel_btn.clicked.connect(self.worker.cancel.set)
        self.cancel_btn.setVisible(False)
        folder_btn = QPushButton("Abrir a pasta Vozes")
        folder_btn.clicked.connect(self._open_folder)
        close = QPushButton("Fechar")
        close.clicked.connect(self.close)
        for b in (self.get_btn, self.rm_btn, self.cancel_btn):
            btns.addWidget(b)
        btns.addStretch(1)
        btns.addWidget(folder_btn); btns.addWidget(close)
        lay.addLayout(btns)
        self._update_buttons()
        self.worker.load_catalog()

    # ---------- catálogo ----------
    def _on_catalog(self, data):
        if isinstance(data, Exception) or not isinstance(data, dict):
            self.status.setText("Não consegui baixar a lista de vozes. Confira a conexão com a internet "
                                f"e abra esta janela de novo.\n({data})")
            return
        self.catalog = data
        langs = {}
        for key, info in data.items():
            lang = info.get("language") or {}
            code = lang.get("code") or key.split("-")[0]
            native = lang.get("name_native") or lang.get("name_english") or code
            country = lang.get("country_english") or lang.get("region") or ""
            langs[code] = f"{native} — {lang.get('name_english', '')} ({country})".replace(" — ()", "")
        self.lang.blockSignals(True)
        self.lang.clear()
        for code, label in sorted(langs.items(), key=lambda kv: kv[1].lower()):
            self.lang.addItem(f"{label} · {code}", code)
        i = self.lang.findData(self._want_lang)
        self.lang.setCurrentIndex(max(0, i))
        self.lang.blockSignals(False)
        self._fill_table()
        self.status.setText(f"{len(data)} vozes em {len(langs)} idiomas. Escolha uma voz e clique em Baixar. "
                            "Qualidade média é um bom equilíbrio entre naturalidade e tamanho.")

    def _fill_table(self):
        code = self.lang.currentData()
        rows = [(k, v) for k, v in self.catalog.items()
                if ((v.get("language") or {}).get("code") or k.split("-")[0]) == code]
        rows.sort(key=lambda kv: (kv[1].get("name", ""), QUALITY_ORDER.get(kv[1].get("quality"), 9)))
        self.table.setRowCount(len(rows))
        for r, (key, info) in enumerate(rows):
            files = voice_files(key, info)
            size = sum(f[2] for f in files)
            name = (info.get("name") or key).replace("_", " ").capitalize()
            if (info.get("num_speakers") or 1) > 1:
                name += f" ({info['num_speakers']} vozes, usa a primeira)"
            cells = [name, QUALITY.get(info.get("quality"), info.get("quality") or ""),
                     human_size(size) if size else "?", "Instalada" if installed(key) else ""]
            for c, text in enumerate(cells):
                it = QTableWidgetItem(text)
                if c == 0:
                    it.setData(Qt.UserRole, key)
                    it.setToolTip(key)
                self.table.setItem(r, c, it)
        self._update_buttons()

    def _selected_key(self):
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        if not rows:
            return None
        return self.table.item(rows[0].row(), 0).data(Qt.UserRole)

    def _update_buttons(self):
        key = self._selected_key()
        busy = self._busy is not None
        self.get_btn.setEnabled(bool(key) and not busy and not installed(key))
        self.rm_btn.setEnabled(bool(key) and not busy and installed(key))
        self.cancel_btn.setVisible(busy)
        self.lang.setEnabled(not busy)

    # ---------- baixar e remover ----------
    def _download(self):
        key = self._selected_key()
        if not key or self._busy or installed(key):
            return
        self._busy = key
        self.bar.setVisible(True); self.bar.setRange(0, 0)
        self.status.setText(f"Baixando {key}...")
        self._update_buttons()
        self.worker.download(key, voice_files(key, self.catalog[key]))

    def _on_progress(self, got, total):
        if total:
            self.bar.setRange(0, 1000)
            self.bar.setValue(int(got * 1000 / total))
            self.bar.setFormat(f"{human_size(got)} de {human_size(total)}")
        else:
            self.bar.setFormat(human_size(got))

    def _on_done(self, key, err):
        self._busy = None
        self.bar.setVisible(False)
        if err is None:
            self.status.setText(f"Voz {key} instalada. Ela já aparece no menu Voz (setinha ao lado do 🔊).")
            self.voicesChanged.emit()
        elif isinstance(err, InterruptedError):
            self.status.setText("Download cancelado.")
        else:
            self.status.setText(f"Não consegui baixar {key}: {err}")
        self._fill_table()

    def _remove(self):
        key = self._selected_key()
        if not key or not installed(key):
            return
        if QMessageBox.question(self, "Remover voz", f"Apagar a voz {key} da pasta Vozes?") != QMessageBox.Yes:
            return
        self.aboutToRemove.emit(key)
        try:
            for ext in (".onnx.json", ".onnx"):
                (vozes_dir() / (key + ext)).unlink(missing_ok=True)
        except OSError as e:
            QMessageBox.warning(self, "Remover voz", f"Não consegui apagar: {e}\n(A voz pode estar em uso; "
                                "pare a leitura e tente de novo.)")
            return
        self.status.setText(f"Voz {key} removida.")
        self.voicesChanged.emit()
        self._fill_table()

    def _open_folder(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        vozes_dir().mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(vozes_dir())))

    def closeEvent(self, e):
        if self._busy:
            self.worker.cancel.set()
        super().closeEvent(e)
