"""Ícones desenhados a partir de símbolos Unicode (sem arquivos externos).

As cores acompanham o tema atual (claro/escuro) porque o ícone é desenhado na hora.
"""
from PySide6.QtCore import QPointF, QRect, QSize, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QIconEngine, QPainter, QPalette, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QApplication


class GlyphEngine(QIconEngine):
    def __init__(self, glyph, color=None):
        super().__init__()
        self.glyph, self.color = glyph, color

    def clone(self):
        return GlyphEngine(self.glyph, self.color)

    def paint(self, p: QPainter, rect: QRect, mode, state):
        pal = QApplication.palette()
        if mode == QIcon.Disabled:
            color = pal.color(QPalette.Disabled, QPalette.WindowText)
        else:
            color = QColor(self.color) if self.color else pal.color(QPalette.WindowText)
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        f = QFont("Segoe UI Symbol")
        f.setPixelSize(int(rect.height() * (0.8 if len(self.glyph) == 1 else 0.55)))
        p.setFont(f)
        p.setPen(color)
        p.drawText(rect, Qt.AlignCenter, self.glyph)
        p.restore()

    def pixmap(self, size: QSize, mode, state):
        pm = QPixmap(size)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        self.paint(p, QRect(0, 0, size.width(), size.height()), mode, state)
        p.end()
        return pm


def glyph_icon(glyph: str, color: str = None) -> QIcon:
    return QIcon(GlyphEngine(glyph, color))


def color_dot(color: str, size: int = 14) -> QIcon:
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor(color))
    p.setPen(QColor(color).darker(140))
    p.drawRoundedRect(1, 2, size - 2, size - 4, 2, 2)
    p.end()
    return QIcon(pm)


class ExitEngine(GlyphEngine):
    """Porta entreaberta com seta saindo: fechar o PDF."""

    def __init__(self):
        super().__init__("")

    def clone(self):
        return ExitEngine()

    def paint(self, p: QPainter, rect: QRect, mode, state):
        pal = QApplication.palette()
        color = pal.color(QPalette.Disabled if mode == QIcon.Disabled else QPalette.Active,
                          QPalette.WindowText)
        s = min(rect.width(), rect.height()) / 24.0
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(rect.x() + (rect.width() - 24 * s) / 2, rect.y() + (rect.height() - 24 * s) / 2)
        p.scale(s, s)
        pen = QPen(color, 1.8)
        pen.setJoinStyle(Qt.RoundJoin); pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        # batente da porta
        p.drawPolyline([QPointF(12, 3), QPointF(4, 3), QPointF(4, 21), QPointF(12, 21)])
        # folha da porta entreaberta
        door = QPolygonF([QPointF(4, 3), QPointF(10, 5.5), QPointF(10, 22.5), QPointF(4, 21)])
        fill = QColor(color); fill.setAlpha(60)
        p.setBrush(fill)
        p.drawPolygon(door)
        p.setBrush(Qt.NoBrush)
        # seta saindo
        p.drawLine(QPointF(13, 12), QPointF(21, 12))
        p.drawPolyline([QPointF(18, 9), QPointF(21, 12), QPointF(18, 15)])
        p.restore()


def exit_icon() -> QIcon:
    return QIcon(ExitEngine())
