"""Backup da biblioteca: banco (dados, anotações, configurações), notas e, se quiser, os PDFs da pasta PDFS.

Cada backup é um único .zip. O banco é copiado com a API de backup do SQLite, então a cópia é
consistente mesmo com o programa aberto. O .zip é gravado com outro nome e só no fim é renomeado,
para que um backup interrompido (pendrive retirado, falta de luz) nunca pareça completo.
"""
import json
import os
import re
import shutil
import sqlite3
import tempfile
import time
import zipfile
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from . import __version__, paths

NAME_RE = re.compile(r"^pdf-explorer_(\d{4}-\d{2}-\d{2}_\d{2}-\d{2}(?:-\d{2})?)_(auto|manual|antes-de-restaurar)\.zip$")
FREQS = {"daily": 1, "weekly": 7, "off": None}
STORED = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".pdf", ".zip", ".docx"}   # já comprimidos
DB_NAME = "Sqlite/" + paths.DB_FILE.name


def backup_dir(settings):
    d = (settings["backup_dir"] or "").strip()
    return Path(d) if d else paths.BASE / "Backups"


def list_backups(folder):
    """[(caminho, data, tipo)] do mais novo para o mais antigo."""
    out = []
    folder = Path(folder)
    if folder.is_dir():
        for f in folder.iterdir():
            m = NAME_RE.match(f.name)
            if m:
                stamp = m.group(1)
                fmt = "%Y-%m-%d_%H-%M-%S" if stamp.count("-") == 4 else "%Y-%m-%d_%H-%M"
                out.append((f, datetime.strptime(stamp, fmt), m.group(2)))
    out.sort(key=lambda x: x[1], reverse=True)
    return out


def is_due(settings, last):
    days = FREQS.get(settings["backup_freq"])
    if days is None:
        return False
    return not last or time.time() - float(last) >= days * 86400 - 3600   # 1 h de folga


def _files(folder):
    folder = Path(folder)
    if not folder.is_dir():
        return
    for root, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for name in files:
            if name.startswith("~$") or name.endswith((".tmp", ".part")):
                continue
            yield Path(root) / name


def make_backup(dest, kind="auto", include_pdfs=False, db_file=None, progress=None):
    """Cria o .zip e devolve o caminho. kind: auto | manual | antes-de-restaurar."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    final = dest / f"pdf-explorer_{stamp}_{kind}.zip"
    part = final.with_suffix(".zip.part")
    tmpdir = Path(tempfile.mkdtemp(prefix="pdfexp-bkp-"))
    try:
        # 1. cópia consistente do banco
        snap = tmpdir / paths.DB_FILE.name
        src = sqlite3.connect(str(db_file or paths.DB_FILE), timeout=30)
        dst = sqlite3.connect(str(snap))
        try:
            src.backup(dst)
        finally:
            dst.close(); src.close()
        files = [(snap, DB_NAME)]
        for f in _files(paths.NOTAS):
            files.append((f, "Notas/" + f.relative_to(paths.NOTAS).as_posix()))
        n_pdfs = 0
        if include_pdfs:
            for f in _files(paths.PDFS):
                files.append((f, "PDFS/" + f.relative_to(paths.PDFS).as_posix()))
                n_pdfs += 1
        info = {"programa": "pdf-explorer", "versao": __version__, "data": datetime.now().isoformat(timespec="seconds"),
                "tipo": kind, "notas": sum(1 for _, a in files if a.startswith("Notas/")), "pdfs": n_pdfs}
        with zipfile.ZipFile(part, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            z.writestr("backup.json", json.dumps(info, ensure_ascii=False, indent=1))
            for n, (f, arc) in enumerate(files):
                try:
                    comp = zipfile.ZIP_STORED if f.suffix.lower() in STORED else zipfile.ZIP_DEFLATED
                    z.write(f, arc, compress_type=comp)
                except OSError:
                    if arc == DB_NAME:
                        raise
                    continue          # arquivo aberto em outro programa: segue com os demais
                if progress and ((n + 1) % 25 == 0 or n + 1 == len(files)):
                    progress(n + 1, len(files))
        os.replace(part, final)
        return final
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
        if part.exists():
            try:
                part.unlink()
            except OSError:
                pass


def prune(dest, keep):
    """Apaga os backups automáticos mais antigos, deixando os `keep` mais novos.
    Backups manuais e os feitos antes de restaurar nunca são apagados."""
    removed = 0
    autos = [b for b in list_backups(dest) if b[2] == "auto"]
    for f, _d, _k in autos[max(1, keep):]:
        try:
            f.unlink(); removed += 1
        except OSError:
            pass
    return removed


def read_info(zip_path):
    """Lê o backup.json e confere se o .zip é um backup do pdf-explorer. Devolve (info, erro)."""
    try:
        with zipfile.ZipFile(zip_path) as z:
            names = set(z.namelist())
            if DB_NAME not in names:
                return None, "Este arquivo não é um backup do pdf-explorer (não tem o banco de dados)."
            bad = z.testzip()
            if bad:
                return None, f"O backup está danificado (arquivo com erro: {bad})."
            info = json.loads(z.read("backup.json")) if "backup.json" in names else {}
            info["_notas"] = sum(1 for n in names if n.startswith("Notas/") and not n.endswith("/"))
            info["_pdfs"] = sum(1 for n in names if n.startswith("PDFS/") and not n.endswith("/"))
            return info, ""
    except (zipfile.BadZipFile, OSError, ValueError) as e:
        return None, f"Não foi possível ler o backup: {e}"


def restore(zip_path, base=None):
    """Extrai o backup sobre a pasta do programa. O banco precisa estar FECHADO.
    O banco é trocado inteiro; notas e PDFs do backup sobrescrevem os atuais (arquivos que não
    estão no backup ficam onde estão)."""
    base = Path(base or paths.BASE)
    safe_roots = ("Sqlite/", "Notas/", "PDFS/")
    with zipfile.ZipFile(zip_path) as z:
        for m in z.infolist():
            name = m.filename
            if m.is_dir() or not name.startswith(safe_roots) or ".." in Path(name).parts:
                continue
            target = base / name
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_name(target.name + ".restaurando")
            with z.open(m) as src, open(tmp, "wb") as out:
                shutil.copyfileobj(src, out, 1024 * 1024)
            if name == DB_NAME:
                for extra in ("-wal", "-shm", "-journal"):
                    p = target.with_name(target.name + extra)
                    if p.exists():
                        p.unlink()
            os.replace(tmp, target)


class BackupThread(QThread):
    """Faz o backup fora da thread da janela. done(caminho, erro, apagados)."""
    done = Signal(str, str, int)
    progress = Signal(int, int)

    def __init__(self, dest, kind, include_pdfs, keep, parent=None):
        super().__init__(parent)
        self.dest, self.kind, self.include_pdfs, self.keep = dest, kind, include_pdfs, keep

    def run(self):
        try:
            path = make_backup(self.dest, self.kind, self.include_pdfs, progress=self.progress.emit)
            removed = prune(self.dest, self.keep) if self.kind == "auto" else 0
            self.done.emit(str(path), "", removed)
        except Exception as e:  # noqa: BLE001
            self.done.emit("", str(e) or e.__class__.__name__, 0)
