"""OCR com o Tesseract embutido no MuPDF.

O texto reconhecido fica no banco (tabela ocr_pages), nunca dentro do PDF.
O reconhecimento roda num processo separado para a janela não travar.
"""
import multiprocessing as mp
import queue

from PySide6.QtCore import QObject, QTimer, Signal

from . import paths


def tessdata_dir():
    return paths.OCR / "tessdata"


def available_languages():
    d = tessdata_dir()
    return sorted(p.stem for p in d.glob("*.traineddata")) if d.exists() else []


def _worker(pdf_path, pages, lang, dpi, tessdata, out_q, stop):
    """Roda em outro processo: reconhece as páginas e devolve os caracteres com posição."""
    try:
        import pymupdf
        doc = pymupdf.open(pdf_path)
        for i in pages:
            if stop.is_set():
                break
            page = doc[i]
            tp = page.get_textpage_ocr(language=lang, dpi=dpi, full=True, tessdata=tessdata)
            raw = page.get_text("rawdict", textpage=tp, sort=True)
            chars, line_id = [], 0
            for block in raw.get("blocks", []):
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        for ch in span.get("chars", []):
                            x0, y0, x1, y1 = ch["bbox"]
                            chars.append([round(x0, 1), round(y0, 1), round(x1, 1), round(y1, 1), ch["c"], line_id])
                    line_id += 1
            out_q.put(("page", i, chars))
        out_q.put(("done",))
    except Exception as e:  # noqa: BLE001
        out_q.put(("error", str(e)))


class OcrJob(QObject):
    pageDone = Signal(int, list)      # página, caracteres
    progress = Signal(int, int)       # feitas, total
    finished = Signal(bool, str)      # ok?, mensagem

    def __init__(self, pdf_path, pages, lang, dpi, parent=None):
        super().__init__(parent)
        ctx = mp.get_context("spawn")
        self.q = ctx.Queue()
        self.stop_event = ctx.Event()
        self.total, self.done = len(pages), 0
        self.proc = ctx.Process(target=_worker, daemon=True,
                                args=(str(pdf_path), list(pages), lang, dpi, str(tessdata_dir()),
                                      self.q, self.stop_event))
        self.timer = QTimer(self, interval=200, timeout=self._poll)

    def start(self):
        self.proc.start()
        self.timer.start()

    def cancel(self):
        self.stop_event.set()

    def _poll(self):
        while True:
            try:
                msg = self.q.get_nowait()
            except queue.Empty:
                break
            if msg[0] == "page":
                self.done += 1
                self.pageDone.emit(msg[1], msg[2])
                self.progress.emit(self.done, self.total)
            elif msg[0] == "done":
                return self._finish(True, "")
            elif msg[0] == "error":
                return self._finish(False, msg[1])
        if not self.proc.is_alive() and self.q.empty():
            self._finish(self.stop_event.is_set(), "cancelado" if self.stop_event.is_set() else
                         "o processo do OCR terminou inesperadamente")

    def _finish(self, ok, msg):
        self.timer.stop()
        self.proc.join(timeout=2)
        self.finished.emit(ok, msg)
