"""Pastas do pdf-explorer.

Todas as pastas ficam ao lado do executável, para que o programa rode a partir
de um pendrive. Caminhos de arquivos dentro dessa pasta são gravados no banco
de forma relativa, porque a letra da unidade muda de um PC para outro.
"""
import sys
from pathlib import Path


def _base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    # Em desenvolvimento: <projeto>/runtime
    return Path(__file__).resolve().parents[2] / "runtime"


BASE = _base_dir()
PDFS = BASE / "PDFS"
NOTAS = BASE / "Notas"
ANEXOS = NOTAS / "Anexos"
SQLITE = BASE / "Sqlite"
OCR = BASE / "OCR"
VOZES = BASE / "Vozes"     # vozes Piper (.onnx + .onnx.json)
DB_FILE = SQLITE / "pdf-explorer.db"


def app_icon() -> Path:
    """Ícone do programa (fica junto do código, dentro de Sistema no .exe)."""
    return Path(__file__).resolve().parent / "icons" / "app.ico"


def ensure_dirs() -> None:
    for d in (PDFS, NOTAS, ANEXOS, SQLITE, OCR, VOZES):
        d.mkdir(parents=True, exist_ok=True)


def to_store(path) -> str:
    """Converte um caminho para o formato gravado no banco."""
    p = Path(path).resolve()
    try:
        return p.relative_to(BASE.resolve()).as_posix()
    except ValueError:
        return str(p)


def from_store(value: str) -> Path:
    p = Path(value)
    return p if p.is_absolute() else BASE / p


def is_inside_base(path) -> bool:
    try:
        Path(path).resolve().relative_to(BASE.resolve())
        return True
    except ValueError:
        return False
