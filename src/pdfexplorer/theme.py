"""Temas claro e escuro (cinza médio, não preto)."""
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication


def apply_theme(app: QApplication, mode: str) -> None:
    app.setStyle("Fusion")
    if mode != "dark":
        app.setPalette(app.style().standardPalette())
        app.setStyleSheet(_common())
        return
    p = QPalette()
    window, base, alt, text = QColor("#4b4b4b"), QColor("#575757"), QColor("#5f5f5f"), QColor("#ececec")
    for role, color in (
        (QPalette.Window, window), (QPalette.WindowText, text), (QPalette.Base, base),
        (QPalette.AlternateBase, alt), (QPalette.ToolTipBase, QColor("#3f3f3f")),
        (QPalette.ToolTipText, text), (QPalette.Text, text), (QPalette.Button, QColor("#5a5a5a")),
        (QPalette.ButtonText, text), (QPalette.BrightText, QColor("#ffffff")),
        (QPalette.Highlight, QColor("#4a86d8")), (QPalette.HighlightedText, QColor("#ffffff")),
        (QPalette.Link, QColor("#9cc3ff")), (QPalette.PlaceholderText, QColor("#b5b5b5")),
        (QPalette.Mid, QColor("#424242")), (QPalette.Dark, QColor("#3a3a3a")),
    ):
        p.setColor(role, color)
    p.setColor(QPalette.Disabled, QPalette.Text, QColor("#9a9a9a"))
    p.setColor(QPalette.Disabled, QPalette.ButtonText, QColor("#9a9a9a"))
    p.setColor(QPalette.Disabled, QPalette.WindowText, QColor("#9a9a9a"))
    app.setPalette(p)
    app.setStyleSheet(_common())


def _common() -> str:
    return """
    QDockWidget::title { padding: 4px 6px; font-weight: bold; }
    QToolBar { spacing: 2px; padding: 1px; }
    QLineEdit[flat="true"] { border: 1px solid transparent; background: transparent; padding: 2px; }
    QLineEdit[flat="true"]:hover { border: 1px dashed palette(mid); }
    QLineEdit[flat="true"]:focus { border: 1px solid palette(highlight); background: palette(base); }
    """
