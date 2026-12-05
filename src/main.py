"""Ponto de entrada do pdf-explorer."""
import multiprocessing
import os
import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication
try:
    from PySide6 import QtWebEngineWidgets  # noqa: F401  (precisa ser importado antes do QApplication)
except ImportError:
    pass

from pdfexplorer import __author__, __version__, paths
from pdfexplorer.db import Database
from pdfexplorer.main_window import MainWindow
from pdfexplorer.settings import Settings
from pdfexplorer.theme import apply_theme


def _windows_taskbar_id():
    """No Windows, faz a barra de tarefas mostrar o ícone do programa (e não o do Python)."""
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("pdfexplorer.app")
        except Exception:  # noqa: BLE001
            pass


def main():
    multiprocessing.freeze_support()   # necessário para o OCR em processo separado no .exe
    if sys.platform == "win32":
        # som das vozes Piper pelo áudio do próprio Windows (o FFmpeg não vai no pacote)
        os.environ.setdefault("QT_MEDIA_BACKEND", "windows")
    paths.ensure_dirs()
    _windows_taskbar_id()
    app = QApplication(sys.argv)
    app.setApplicationName("pdf-explorer")
    app.setApplicationVersion(__version__)
    app.setOrganizationName(__author__)
    app.setWindowIcon(QIcon(str(paths.app_icon())))
    db = Database()
    apply_theme(app, Settings(db)["theme"])
    win = MainWindow(db)
    win.show()
    code = app.exec()
    db.close()
    return code


if __name__ == "__main__":
    sys.exit(main())
