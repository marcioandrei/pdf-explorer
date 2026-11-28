"""Gera o ícone do pdf-explorer (documento PDF com uma lupa) em src/pdfexplorer/icons/.

Uso: python tools/make_icon.py   -> app.ico (16 a 256 px) e app.png (256 px)
O desenho é feito com o Qt; o .ico guarda cada tamanho como PNG (aceito desde o Windows Vista).
"""
import struct
import sys
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter, QPainterPath, QPen, QPolygonF

OUT = Path(__file__).resolve().parents[1] / "src" / "pdfexplorer" / "icons"
SIZES = [16, 20, 24, 32, 40, 48, 64, 128, 256]

PAGE_LINE = QColor("#37474f")
FOLD = QColor("#cfd8dc")
RED = QColor("#c0392b")
BLUE = QColor("#1f5fbf")


def draw(size):
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    p.scale(size / 256, size / 256)
    small = size <= 24
    lw = 14 if small else 9                       # traços mais grossos nos tamanhos pequenos

    # folha com o canto dobrado
    page = QPainterPath()
    page.moveTo(36, 14); page.lineTo(146, 14); page.lineTo(188, 56); page.lineTo(188, 236)
    page.lineTo(36, 236); page.closeSubpath()
    p.setPen(QPen(PAGE_LINE, lw, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(QColor("white"))
    p.drawPath(page)
    p.setBrush(FOLD)
    p.drawPolygon(QPolygonF([QPointF(146, 14), QPointF(146, 56), QPointF(188, 56)]))

    # linhas de texto
    if not small:
        p.setPen(QPen(QColor("#90a4ae"), 9, Qt.SolidLine, Qt.RoundCap))
        for y, x1 in ((62, 120), (86, 160), (110, 150)):
            p.drawLine(QPointF(62, y), QPointF(x1, y))

    # faixa vermelha "PDF"
    p.setPen(Qt.NoPen)
    p.setBrush(RED)
    p.drawRoundedRect(QRectF(14, 130, 124, 56), 10, 10)
    if size >= 40:
        f = QFont("Segoe UI", 1, QFont.Black)
        f.setPixelSize(40)
        f.setLetterSpacing(QFont.AbsoluteSpacing, 1)
        p.setFont(f)
        p.setPen(QColor("white"))
        p.drawText(QRectF(14, 130, 124, 56), Qt.AlignCenter, "PDF")

    # lupa
    c, r = QPointF(176, 168), 46
    p.setPen(QPen(BLUE.darker(130), 26, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(210, 202), QPointF(240, 232))           # cabo
    lens = QColor("#d6e6fb"); lens.setAlpha(225)
    p.setBrush(lens)
    p.setPen(QPen(BLUE, 16 if not small else 20))
    p.drawEllipse(c, r, r)
    if not small:                                              # brilho
        p.setPen(QPen(QColor(255, 255, 255, 230), 8, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(QRectF(c.x() - 30, c.y() - 30, 60, 60), 100 * 16, 70 * 16)
    p.end()
    return img


def png_bytes(img):
    ba = QByteArray(); buf = QBuffer(ba); buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    return bytes(ba)


def write_ico(path, images):
    pngs = [png_bytes(im) for im in images]
    header = struct.pack("<HHH", 0, 1, len(pngs))
    offset = 6 + 16 * len(pngs)
    entries, data = b"", b""
    for im, png in zip(images, pngs):
        w = im.width()
        entries += struct.pack("<BBBBHHII", w % 256, w % 256, 0, 0, 1, 32, len(png), offset + len(data))
        data += png
    path.write_bytes(header + entries + data)


if __name__ == "__main__":
    app = QGuiApplication(sys.argv)
    OUT.mkdir(parents=True, exist_ok=True)
    imgs = [draw(s) for s in SIZES]
    write_ico(OUT / "app.ico", imgs)
    imgs[-1].save(str(OUT / "app.png"))
    print("ok:", OUT / "app.ico")
