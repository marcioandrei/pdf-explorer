"""Importação de PDFs: arquivos avulsos, pastas e varredura do PC."""
import os
import shutil
import string
import time
from pathlib import Path

import pymupdf
from PySide6.QtCore import QEventLoop, QObject, Qt, QThread, Signal, Slot
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QDialog, QDialogButtonBox, QLabel,
                               QProgressDialog, QRadioButton, QVBoxLayout)

from . import paths
from .db import file_hash

SKIP_DIRS = {"windows", "program files", "program files (x86)", "programdata", "appdata",
             "$recycle.bin", "system volume information", "node_modules", ".git", "__pycache__",
             "recovery", "msocache", "$windows.~bt", "$windows.~ws", ".venv", "venv"}


def pdf_metadata(path):
    """Lê título, autor, ano e número de páginas do próprio PDF."""
    meta = {}
    try:
        with pymupdf.open(path) as doc:
            meta["pages"] = doc.page_count
            m = doc.metadata or {}
            if (m.get("title") or "").strip() and len(m["title"].strip()) > 3:
                meta["title"] = m["title"].strip()
            meta["authors"] = (m.get("author") or "").strip()
            date = m.get("creationDate") or ""
            if date.startswith("D:") and date[2:6].isdigit():
                meta["year"] = date[2:6]
    except Exception:
        pass
    return meta


def unique_path(folder: Path, name: str) -> Path:
    target = folder / name
    stem, suffix, i = target.stem, target.suffix, 1
    while target.exists():
        target = folder / f"{stem} ({i}){suffix}"
        i += 1
    return target


class ImportModeDialog(QDialog):
    """Pergunta se os PDFs ficam onde estão, são copiados ou movidos para a pasta PDFS."""

    def __init__(self, count, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Importar PDFs")
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(f"<b>{count} PDF(s)</b> para importar. O que fazer com os arquivos?"))
        self.group = QButtonGroup(self)
        self.buttons = {}
        for key, label in (("keep", "Manter no local original (só catalogar)"),
                           ("copy", "Copiar para a pasta PDFS do pdf-explorer"),
                           ("move", "Mover para a pasta PDFS do pdf-explorer")):
            rb = QRadioButton(label)
            self.group.addButton(rb)
            self.buttons[key] = rb
            lay.addWidget(rb)
        self.buttons["copy"].setChecked(True)
        hint = QLabel("<small>Dica: copiar garante que os PDFs vão junto no pendrive.</small>")
        lay.addWidget(hint)
        self.remember = QCheckBox("Lembrar minha escolha (pode mudar nas configurações)")
        lay.addWidget(self.remember)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Cancel).setText("Cancelar")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def mode(self):
        return next(k for k, b in self.buttons.items() if b.isChecked())


def ask_import_mode(settings, count, parent):
    mode = settings["import_mode"]
    if mode != "ask":
        return mode
    dlg = ImportModeDialog(count, parent)
    if dlg.exec() != QDialog.Accepted:
        return None
    if dlg.remember.isChecked():
        settings["import_mode"] = dlg.mode()
    return dlg.mode()


def _copy_with_progress(src, dst, report, stop):
    """Copia em blocos para poder mostrar progresso e cancelar (arquivos grandes, pendrive, rede)."""
    total = max(1, os.path.getsize(src))
    done = 0
    with open(src, "rb") as fi, open(dst, "wb") as fo:
        while True:
            if stop():
                raise InterruptedError("cancelado")
            buf = fi.read(4 * 1024 * 1024)
            if not buf:
                break
            fo.write(buf)
            done += len(buf)
            report(done / total)
    shutil.copystat(src, dst)


class FileWorker(QObject):
    """Calcula o hash e copia/move os arquivos fora da thread da janela."""
    progress = Signal(str, int)          # texto, porcentagem geral
    finished = Signal(list, list)        # [(origem, destino, hash, id_existente)], erros

    def __init__(self, files, mode, known):
        super().__init__()
        self.files, self.mode, self.known = files, mode, known   # known: hash -> id
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        results, errors, n = [], [], len(self.files)
        for i, f in enumerate(self.files):
            if self._stop:
                break
            src = Path(f)

            def report(frac, i=i, name=src.name):
                self.progress.emit(f"{name}\n({i + 1} de {n})", int((i + frac) * 100 / n))
            try:
                report(0)
                fh = file_hash(src)
                if fh in self.known:
                    results.append((str(src), str(src), fh, self.known[fh]))
                    continue
                target = src
                if self.mode in ("copy", "move") and not paths.is_inside_base(src):
                    target = unique_path(paths.PDFS, src.name)
                    if self.mode == "move":
                        try:
                            os.replace(src, target)          # mesma unidade: instantâneo
                        except OSError:
                            _copy_with_progress(src, target, report, lambda: self._stop)
                            os.remove(src)
                    else:
                        _copy_with_progress(src, target, report, lambda: self._stop)
                self.known[fh] = None
                results.append((str(src), str(target), fh, None))
            except Exception as e:  # noqa: BLE001
                if isinstance(e, InterruptedError):
                    try:
                        os.remove(target)
                    except Exception:  # noqa: BLE001
                        pass
                    break
                errors.append(f"{src.name}: {e}")
        self.finished.emit(results, errors)


class _FileBridge(QObject):
    def __init__(self, dlg, thread):
        super().__init__()
        self.dlg, self.thread, self.result = dlg, thread, None

    @Slot(str, int)
    def on_progress(self, text, pct):
        self.dlg.setLabelText(f"Importando PDFs...\n{text}")
        self.dlg.setValue(pct)

    @Slot(list, list)
    def on_finished(self, results, errors):
        self.result = (results, errors)
        self.thread.quit()


def _process_files(db, files, mode, parent):
    known = {r["file_hash"]: r["id"] for r in db.con.execute("SELECT id, file_hash FROM pdfs")}
    # PDFs já catalogados pelo mesmo caminho também contam como existentes
    for f in files:
        row = db.find_pdf(f)
        if row:
            known.setdefault(row["file_hash"], row["id"])
    worker = FileWorker(files, mode, known)
    if parent is None:
        out = {}
        worker.finished.connect(lambda r, e: out.update(r=r, e=e))
        worker.run()
        return out["r"], out["e"]
    dlg = QProgressDialog("Importando PDFs...", "Cancelar", 0, 100, parent)
    dlg.setWindowTitle("Importar")
    dlg.setMinimumWidth(460)
    dlg.setMinimumDuration(0)
    dlg.setAutoClose(False); dlg.setAutoReset(False)
    dlg.setWindowModality(Qt.WindowModal)
    thread = QThread()
    worker.moveToThread(thread)
    bridge = _FileBridge(dlg, thread)
    loop = QEventLoop()
    worker.progress.connect(bridge.on_progress)
    worker.finished.connect(bridge.on_finished)
    thread.started.connect(worker.run)
    thread.finished.connect(loop.quit)
    dlg.canceled.connect(worker.stop)
    thread.start()
    dlg.show()
    if not thread.isFinished():
        loop.exec()
    thread.wait()
    dlg.close(); dlg.deleteLater()
    return bridge.result or ([], [])


class StepProgress:
    """Barra de progresso para trabalho feito na thread principal (banco de dados).
    Entre um item e outro a janela é redesenhada, então ela não parece travada."""

    def __init__(self, parent, label, total, minimum=8):
        self.dlg = None
        self.n, self.total = 0, total
        self._last = 0.0
        if parent is not None and total >= minimum:
            self.dlg = QProgressDialog(label, None, 0, total, parent)
            self.dlg.setWindowTitle("Importar")
            self.dlg.setMinimumWidth(460)
            self.dlg.setMinimumDuration(0)
            self.dlg.setWindowModality(Qt.WindowModal)
            self.dlg.setAutoClose(False); self.dlg.setAutoReset(False)
            self.label = label
            self.dlg.show()
            QApplication.processEvents()

    def step(self, text=""):
        self.n += 1
        if self.dlg is None:
            return
        t = time.monotonic()
        if t - self._last < 0.05 and self.n < self.total:
            return
        self._last = t
        self.dlg.setValue(self.n)
        self.dlg.setLabelText(f"{self.label}\n{text[:70]}\n({self.n} de {self.total})")
        QApplication.processEvents()

    def close(self):
        if self.dlg is not None:
            self.dlg.close(); self.dlg.deleteLater(); self.dlg = None


def import_files(db, files, mode, folder_id=None, progress_parent=None, mapping=None):
    """Importa a lista de arquivos. Retorna (ids importados, quantos já existiam, erros).

    A parte pesada (hash e cópia) roda em outra thread com barra de progresso,
    para a janela não congelar com PDFs grandes.
    """
    results, errors = _process_files(db, files, mode, progress_parent)
    ids, existing = [], 0
    prog = StepProgress(progress_parent, "Catalogando PDFs...", len(results))
    with db.transaction():
        for src, target, fh, existing_id in results:
            prog.step(Path(src).name)
            try:
                if existing_id is not None:
                    ids.append(existing_id); existing += 1
                else:
                    found = db.find_pdf(target, fh)
                    if found:
                        ids.append(found["id"]); existing += 1
                    else:
                        pdf_id, _ = db.add_pdf(target, fh, **pdf_metadata(target))
                        ids.append(pdf_id)
                if mapping is not None:
                    mapping[src] = ids[-1]
            except Exception as e:  # noqa: BLE001
                errors.append(f"{Path(src).name}: {e}")
        if folder_id is not None and ids:
            db.add_to_folder(folder_id, ids)
    prog.close()
    return ids, existing, errors


def all_drives():
    if os.name == "nt":
        return [f"{d}:\\" for d in string.ascii_uppercase if os.path.exists(f"{d}:\\")]
    return [str(Path.home())]


class ScanWorker(QObject):
    """Procura PDFs em segundo plano."""
    progress = Signal(str, int)
    finished = Signal(list, list)  # arquivos novos, pastas varridas

    def __init__(self, roots, known_paths, skip_dirs_scanned=None):
        super().__init__()
        self.roots = roots
        self.known = known_paths
        self.skip_scanned = skip_dirs_scanned or set()
        self._stop = False
        self.base = str(paths.BASE.resolve()).lower()

    def stop(self):
        self._stop = True

    def run(self):
        found, dirs_with_pdfs, count = [], set(), 0
        for root in self.roots:
            for dirpath, dirnames, filenames in os.walk(root, onerror=lambda e: None):
                if self._stop:
                    break
                low = dirpath.lower()
                dirnames[:] = [d for d in dirnames
                               if d.lower() not in SKIP_DIRS and not d.startswith(".")
                               and os.path.join(low, d.lower()) != self.base]
                count += 1
                if count % 200 == 0:
                    self.progress.emit(dirpath, len(found))
                for name in filenames:
                    if name.lower().endswith(".pdf"):
                        full = os.path.join(dirpath, name)
                        dirs_with_pdfs.add(dirpath)
                        if full.lower() not in self.known:
                            found.append(full)
        self.finished.emit(found, sorted(dirs_with_pdfs))


class _Bridge(QObject):
    """Recebe os sinais da varredura na thread principal (a interface só pode ser tocada aqui)."""

    def __init__(self, dlg, thread):
        super().__init__()
        self.dlg, self.thread, self.result = dlg, thread, {}

    @Slot(str, int)
    def on_progress(self, path, n):
        self.dlg.setLabelText(f"Procurando PDFs... {n} novo(s)\n{path[:90]}")

    @Slot(list, list)
    def on_finished(self, files, dirs):
        self.result["files"], self.result["dirs"] = files, dirs
        self.thread.quit()


def run_scan(parent, roots, known_paths):
    """Executa a varredura com uma janela de progresso. Retorna (novos, pastas) ou None se cancelada."""
    dlg = QProgressDialog("Procurando PDFs...", "Cancelar", 0, 0, parent)
    dlg.setWindowTitle("Procurar PDFs")
    dlg.setMinimumWidth(520)
    dlg.setMinimumDuration(0)
    dlg.setWindowModality(Qt.WindowModal)
    thread = QThread()
    worker = ScanWorker(roots, known_paths)
    worker.moveToThread(thread)
    bridge = _Bridge(dlg, thread)
    canceled = []
    loop = QEventLoop()
    worker.progress.connect(bridge.on_progress)
    worker.finished.connect(bridge.on_finished)
    thread.started.connect(worker.run)
    thread.finished.connect(loop.quit)
    dlg.canceled.connect(lambda: (canceled.append(True), worker.stop()))
    thread.start()
    dlg.show()
    if not thread.isFinished():
        loop.exec()
    thread.wait()
    dlg.reset()
    dlg.deleteLater()
    if canceled or "files" not in bridge.result:
        return None
    return bridge.result["files"], bridge.result["dirs"]
