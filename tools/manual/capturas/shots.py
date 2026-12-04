"""Abre o pdf-explorer (biblioteca de exemplo) e tira as capturas de tela do manual.

Uso: xvfb-run -s "-screen 0 2600x1700x24" python3 shots.py <app> <saida> [nome-da-captura ...]
"""
import faulthandler
import json
import os
import sys
from pathlib import Path

APP = Path(sys.argv[1])
OUT = Path(sys.argv[2])
ONLY = set(sys.argv[3:])
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(APP / "src"))
sys.path.insert(0, str(Path(__file__).parent))
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox --disable-gpu --disable-gpu-compositing")
os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")


from PySide6 import QtWebEngineWidgets  # noqa: F401,E402
from PySide6.QtCore import QEventLoop, QPoint, QRect, QRectF, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap, QCursor  # noqa: E402
from PySide6.QtWidgets import QApplication, QComboBox, QMenu, QMessageBox, QTabWidget, QToolBar, QToolButton, QWidget  # noqa: E402

import fake_ollama  # noqa: E402
from pdfexplorer import paths  # noqa: E402
from pdfexplorer.db import Database  # noqa: E402
from pdfexplorer.main_window import MainWindow  # noqa: E402
from pdfexplorer.settings import Settings  # noqa: E402
from pdfexplorer.theme import apply_theme  # noqa: E402



def wait(ms):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def grab_rect(r: QRect) -> QPixmap:
    """Captura a tela (inclui o editor web e os menus) na região r, em coordenadas globais."""
    scr = app.primaryScreen()
    full = scr.grabWindow(0)
    dpr = full.devicePixelRatio()
    return full.copy(QRect(int(r.x() * dpr), int(r.y() * dpr), int(r.width() * dpr), int(r.height() * dpr)))


def wrect(w: QWidget) -> QRect:
    return QRect(w.mapToGlobal(QPoint(0, 0)), w.size())


def framed(pix: QPixmap, title: str) -> QPixmap:
    """Põe uma barra de título no estilo do Windows 11 (o Xvfb não tem gerenciador de janelas)."""
    s = 1.0
    bar = int(32 * s)
    out = QPixmap(pix.width() + 2, pix.height() + bar + 1)
    out.fill(QColor("#9a9a9a"))
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing)
    p.fillRect(1, 0, pix.width(), bar, QColor("#f3f3f3"))
    ICON.paint(p, QRect(int(12 * s), int(8 * s), int(16 * s), int(16 * s)))
    f = QFont("Inter", 1); f.setPixelSize(int(12 * s))
    p.setFont(f)
    p.setPen(QColor("#1b1b1b"))
    p.drawText(QRectF(40 * s, 0, pix.width() - 200 * s, bar), Qt.AlignVCenter | Qt.AlignLeft, title)
    p.setPen(QPen(QColor("#333"), 1.2))
    w = pix.width()
    cx = w - 46 * s * 2.5
    p.drawLine(int(cx - 5 * s), bar // 2, int(cx + 5 * s), bar // 2)
    cx = w - 46 * s * 1.5
    p.drawRect(QRectF(cx - 5 * s, bar / 2 - 5 * s, 10 * s, 10 * s))
    cx = w - 46 * s * 0.5
    p.drawLine(int(cx - 5 * s), int(bar / 2 - 5 * s), int(cx + 5 * s), int(bar / 2 + 5 * s))
    p.drawLine(int(cx - 5 * s), int(bar / 2 + 5 * s), int(cx + 5 * s), int(bar / 2 - 5 * s))
    p.drawPixmap(1, bar, pix)
    p.end()
    return out


RUNTIME = str(paths.BASE)


def winpaths(root):
    """Mostra os caminhos como no Windows (o roteiro roda no Linux): E:\\Pdf explorer\\..."""
    from PySide6.QtWidgets import QLabel, QLineEdit
    for w in [root] + root.findChildren(QWidget):
        if isinstance(w, (QLabel, QMessageBox)) and RUNTIME in w.text():
            t = w.text()
            i = t.index(RUNTIME)
            j = len(t)
            for stop in ("<", "\n"):
                k = t.find(stop, i)
                if k >= 0:
                    j = min(j, k)
            seg = t[i:j].replace(RUNTIME, "E:\\Pdf explorer").replace("/", "\\")
            w.setText(t[:i] + seg + t[j:])


def save(name, pix):
    if ONLY and name not in ONLY:
        return
    pix.save(str(OUT / f"{name}.png"))
    print("salvo", name, pix.width(), pix.height(), flush=True)


def want(*names):
    return not ONLY or any(n in ONLY for n in names)


def shot_window(name, w, title=None):
    w.raise_(); w.activateWindow(); wait(250)
    save(name, framed(grab_rect(QRect(w.mapToGlobal(QPoint(0, 0)), w.size())), title or w.windowTitle()))


def shot_widget(name, w, pad=0):
    r = wrect(w).adjusted(-pad, -pad, pad, pad)
    save(name, grab_rect(r))


def shot_menu(name, menu, extra_widget=None):
    """Captura um menu aberto; se extra_widget for dado, a captura inclui o botão que abriu o menu."""
    wait(400)
    r = QRect(menu.geometry())
    for sub in menu.findChildren(type(menu)):
        if sub.isVisible():
            r = r.united(sub.geometry())
    if extra_widget is not None:
        r = r.united(wrect(extra_widget))
    r = r.intersected(wrect(win).united(QRect(menu.geometry())))
    save(name, grab_rect(r.adjusted(-6, -6, 6, 6)))



# ---------------------------------------------------------------------------
_popups = []


def _nonblocking_exec(self, *a, **k):
    """Troca QMenu.exec por popup, para o roteiro continuar com o menu aberto."""
    pos = a[0] if a else QCursor.pos()
    self.popup(pos)
    _popups.append(self)
    return None


def close_popups():
    for m in _popups:
        m.close()
    _popups.clear()
    for w in app.topLevelWidgets():
        if isinstance(w, QMenu) and w.isVisible():
            w.close()
    wait(200)


def find_button(root, text):
    for b in root.findChildren(QToolButton):
        if b.text().replace("&", "") == text or (b.defaultAction() and b.defaultAction().text() == text):
            return b
    return None


def popup_button_menu(btn):
    m = btn.menu()
    m.popup(btn.mapToGlobal(QPoint(0, btn.height())))
    _popups.append(m)
    return m


def labeled_panels(name, base_pix):
    """Figura dos quatro painéis: contorno colorido e letra grande sobre cada painel."""
    pix = QPixmap(base_pix)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    top = 32  # barra de título desenhada
    colors = {"A": "#1f6feb", "B": "#d1242f", "C": "#1a7f37", "D": "#8250df"}
    for letter, dock in (("A", win.dock_a), ("B", win.dock_b), ("C", win.dock_c), ("D", win.dock_d)):
        g = dock.geometry()
        r = QRectF(g.x() + 1 + 3, g.y() + top + 3, g.width() - 6, g.height() - 6)
        c = QColor(colors[letter])
        fill = QColor(c); fill.setAlpha(28)
        p.setPen(QPen(c, 4)); p.setBrush(fill)
        p.drawRoundedRect(r, 8, 8)
        d = 64
        cr = QRectF(r.center().x() - d / 2, r.center().y() - d / 2, d, d)
        p.setPen(QPen(QColor("white"), 4)); p.setBrush(c)
        p.drawEllipse(cr)
        f = QFont("Inter", 1, QFont.Bold); f.setPixelSize(36)
        p.setFont(f); p.setPen(QColor("white"))
        p.drawText(cr, Qt.AlignCenter, letter)
    p.end()
    save(name, pix)


VOICE_CATALOG = {}
for key, name, q, size in (("pt_BR-cadu-medium", "cadu", "medium", 63_201_294),
                           ("pt_BR-edresson-low", "edresson", "low", 63_104_526),
                           ("pt_BR-faber-medium", "faber", "medium", 63_201_294),
                           ("pt_BR-jeff-medium", "jeff", "medium", 63_201_294),
                           ("pt_PT-tugão-medium", "tugão", "medium", 63_201_294),
                           ("en_US-amy-medium", "amy", "medium", 63_201_294),
                           ("en_US-lessac-high", "lessac", "high", 113_895_201),
                           ("es_ES-davefx-medium", "davefx", "medium", 63_201_294),
                           ("fr_FR-siwis-medium", "siwis", "medium", 63_201_294)):
    code = key.split("-")[0]
    names = {"pt_BR": ("Português", "Portuguese", "Brazil"), "pt_PT": ("Português", "Portuguese", "Portugal"),
             "en_US": ("English", "English", "United States"), "es_ES": ("Español", "Spanish", "Spain"),
             "fr_FR": ("Français", "French", "France")}[code]
    VOICE_CATALOG[key] = {"key": key, "name": name, "quality": q, "num_speakers": 1,
                          "language": {"code": code, "name_native": names[0], "name_english": names[1],
                                       "country_english": names[2]},
                          "files": {f"x/{key}.onnx": {"size_bytes": size}, f"x/{key}.onnx.json": {"size_bytes": 5000}}}


def _run():
    from pdfexplorer import voice_download
    from pdfexplorer.importer import ImportModeDialog
    from pdfexplorer.settings import SettingsDialog
    from pdfexplorer.viewer_panel import OcrDialog
    from pdfexplorer import library_panel as _lp, viewer_panel as _vp, main_window as _mw

    class NBMenu(QMenu):
        def exec(self, *a, **k):
            return _nonblocking_exec(self, *a, **k)
    for mod in (_lp, _vp, _mw):
        mod.QMenu = NBMenu
    lib, viewer, note, info = win.library, win.viewer, win.note, win.info

    if want("janela-vazia"):
        shot_window("janela-vazia", win)

    # ---------- PDF principal aberto ----------
    win.open_pdf(MAIN)
    wait(2500)
    lib.select_pdf(MAIN)
    note.show_mode("view")
    wait(3500)
    note.visual.set_markdown(note._split()[1], to_end=False)
    wait(1500)
    viewer.scroll.verticalScrollBar().setValue(int(viewer.page_size(0).height() * 0.30))
    wait(800)
    winpaths(info)
    note.visual.page.runJavaScript("const ir=document.querySelector('.vditor-ir .vditor-reset'); if(ir) ir.scrollTop=250;")
    wait(600)
    full = framed(grab_rect(QRect(win.mapToGlobal(QPoint(0, 0)), win.size())), win.windowTitle())
    save("visao-geral", full)
    if want("paineis"):
        labeled_panels("paineis", full)
    tb = win.findChild(QToolBar, "toolbar_principal")
    shot_widget("barra-superior", tb)
    shot_widget("painel-a", win.dock_a)
    shot_widget("painel-b", win.dock_b)
    shot_widget("painel-c", win.dock_c)
    shot_widget("painel-d", win.dock_d)
    if want("nota-visual", "nota-figura"):
        win.resizeDocks([win.dock_b, win.dock_c], [200, 700], Qt.Vertical); wait(1200)
        for top, nm in ((250, "nota-visual"), (900, "nota-figura")):
            note.visual.page.runJavaScript(f"document.querySelector('.vditor-ir .vditor-reset').scrollTop={top};")
            wait(900)
            shot_widget(nm, win.dock_c)
        win.resizeDocks([win.dock_b, win.dock_c], [560, 330], Qt.Vertical); wait(1000)

    # barras do leitor
    bars = [b for b in viewer.findChildren(QToolBar)]
    if want("leitor-barras") and bars:
        r = wrect(bars[0])
        for b in bars[1:]:
            r = r.united(wrect(b))
        save("leitor-barras", grab_rect(r))

    # menus da barra de cima
    for label, name in (("Workspace", "menu-workspace"), ("Backup", "menu-backup")):
        if want(name):
            b = find_button(tb, label)
            m = popup_button_menu(b)
            shot_menu(name, m, b)
            close_popups()

    # biblioteca: menu do PDF e da pasta
    if want("biblioteca-menu-pdf"):
        idx = lib.list.currentItem()
        pos = lib.list.visualItemRect(idx).center()
        lib._pdf_menu(pos)
        shot_menu("biblioteca-menu-pdf", _popups[-1])
        close_popups()
    if want("biblioteca-menu-pasta"):
        it = lib.tree.topLevelItem(2) or lib.tree.topLevelItem(0)
        pos = lib.tree.visualItemRect(it).center()
        lib._folder_menu(pos)
        shot_menu("biblioteca-menu-pasta", _popups[-1])
        close_popups()
    if want("biblioteca-adicionar"):
        b = [x for x in lib.findChildren(QToolButton) if x.toolTip() == "Adicionar PDFs"][0]
        m = popup_button_menu(b)
        shot_menu("biblioteca-adicionar", m, b)
        close_popups()

    # diálogo de importação
    if want("importar-dialogo"):
        d = ImportModeDialog(3, win); d.show(); wait(500)
        shot_window("importar-dialogo", d)
        d.close()

    # categorias
    if want("categorias"):
        viewer.cat_combo.showPopup(); wait(500)
        v = viewer.cat_combo.view().window()
        save("categorias", grab_rect(wrect(viewer.cat_combo).united(QRect(v.geometry()))).copy())
        viewer.cat_combo.hidePopup(); wait(200)

    # menu de uma anotação
    if want("anotacao-menu"):
        a = [x for x in viewer.page_annotations(0) if x["kind"] == "highlight" and x["comment"]][0]
        r = viewer._screen_rects(a)[0]
        pw = viewer.pages[0]
        viewer.annotation_menu(0, r.center(), pw.mapToGlobal(r.center()))
        m = _popups[-1]
        wait(300)
        save("anotacao-menu", grab_rect(QRect(pw.mapToGlobal(r.topLeft()) - QPoint(80, 40),
                                              QRect(m.geometry()).bottomRight() + QPoint(10, 10))))
        close_popups()

    # barra lateral: miniaturas e anotações
    viewer.side_act.trigger(); wait(1200)
    for i, name in ((0, "lateral-miniaturas"), (2, "lateral-anotacoes")):
        viewer.side.setCurrentIndex(i); wait(1200)
        if want(name):
            shot_widget(name, win.dock_b)
    viewer.side_act.trigger(); wait(500)

    # leitura em voz alta: menu e destaque
    btn = [b for b in viewer.findChildren(QToolButton) if b.defaultAction() is viewer.tts_read_act][0]
    if want("voz-menu"):
        m = btn.menu(); m.popup(btn.mapToGlobal(QPoint(0, btn.height()))); _popups.append(m); wait(400)
        vm = [a for a in m.actions() if a.menu() and a.text() == "Voz"][0].menu()
        vm.popup(m.geometry().topRight() + QPoint(-4, m.actionGeometry([a for a in m.actions() if a.menu()][0]).y()))
        _popups.append(vm)
        wait(400)
        save("voz-menu", grab_rect(wrect(btn).united(QRect(m.geometry())).united(QRect(vm.geometry()))
                                   .adjusted(-6, -6, 6, 6)))
        close_popups()
    if want("voz-lendo"):
        chars = viewer.page_chars(0)
        text = "".join(c[4] for c in chars)
        a0 = text.find("Do ponto de vista")
        b0 = text.find(".", a0) + 1
        w0 = text.find("memória", a0)
        viewer.go_to(0); wait(300)
        viewer._tts_state("speaking"); viewer.tts_label.setText("Lendo p. 1"); viewer.tts_label_act.setVisible(True)
        viewer._tts_segment(0, a0, b0); viewer._tts_word(0, w0, w0 + 7)
        wait(900)
        shot_widget("voz-lendo", win.dock_b)
        viewer._tts_state("idle"); viewer.tts_label_act.setVisible(False)
        viewer.tts_mark = viewer.tts_word = None; viewer.pages[0].update()
    if want("vozes-baixar"):
        voice_download._Worker.load_catalog = lambda self: QTimer.singleShot(50, lambda: self.catalog.emit(VOICE_CATALOG))
        d = voice_download.VoiceDownloadDialog(win); d.show(); wait(900)
        d.table.selectRow(1); wait(300)
        shot_window("vozes-baixar", d)
        d.close()

    # OCR
    if want("ocr-dialogo"):
        from pdfexplorer.ocr import available_languages
        d = OcrDialog(available_languages(), "por+eng", 0, 7, win); d.show(); wait(500)
        shot_window("ocr-dialogo", d)
        d.close()

    # figura com área marcada (p. 5)
    if want("leitor-area"):
        viewer.go_to(4); wait(1200)
        shot_widget("leitor-area", viewer.scroll)
        viewer.go_to(0); wait(600)

    # nota: modelo, exportar, código
    for label, name in (("Modelo", "nota-modelo"),):
        if want(name):
            b = find_button(note, label)
            m = popup_button_menu(b); shot_menu(name, m, b); close_popups()
    if want("nota-exportar"):
        b = [x for x in note.findChildren(QToolButton) if x.menu() and "xport" in (x.toolTip() + x.text())]
        if b:
            m = popup_button_menu(b[0]); shot_menu("nota-exportar", m, b[0]); close_popups()
    if want("nota-codigo"):
        note.show_mode("code"); wait(800)
        note.editor.moveCursor(note.editor.textCursor().MoveOperation.Start); wait(300)
        shot_widget("nota-codigo", win.dock_c)
        note.show_mode("view"); wait(1500)
        note.visual.set_markdown(note._split()[1], to_end=False); wait(1200)

    # painel D: citar
    if want("citar-menu"):
        b = find_button(info, "Citar")
        m = popup_button_menu(b); shot_menu("citar-menu", m); close_popups()

    # busca no texto
    if want("busca"):
        wait(3000)
        lib.fulltext.setChecked(True); wait(300)
        lib.search.setText("memória de trabalho"); wait(3500)
        shot_widget("busca", win.dock_a)
        lib.search.setText(""); lib.fulltext.setChecked(False); wait(500)

    # mapa
    if want("mapa", "mapa-links"):
        win.show_graph(); wait(2500)
        g = win.graph
        g.resize(1100, 760); g.move(60, 40); wait(800)
        combo = [c for c in g.findChildren(QComboBox) if c.findText("Tags") >= 0][0]
        combo.setCurrentIndex(combo.findText("Tags")); wait(2000)
        g.fit(); wait(800)
        shot_window("mapa", g)
        combo.setCurrentIndex(combo.findData("none")); wait(2000)
        g.fit(); wait(800)
        shot_window("mapa-links", g)
        g.close()

    # assistente de IA (respostas de um servidor de teste que imita o Ollama)
    if want("ia"):
        win.show_ai(); wait(1500)
        w = win.ai
        w.move(80, 30); w.resize(720, 600); wait(500)
        w.question.setText("Qual é a amostra do estudo e quais foram os principais resultados?")
        w.ask(); wait(9000)
        shot_window("ia", w)
        w.close()

    # configurações
    d = SettingsDialog(settings, win); d.show(); wait(800)
    d.move(100, 40)
    tw = d.findChild(QTabWidget)
    for i in range(tw.count()):
        t = tw.tabText(i)
        nm = "config-" + {"Geral": "geral", "Notas": "notas", "Callouts": "callouts", "Anotações": "anotacoes",
                          "Modelos de nota": "modelos", "Exportar e importar": "exportar", "Backup": "backup",
                          "IA": "ia"}.get(t, str(i))
        tw.setCurrentIndex(i); wait(400)
        if t == "Modelos de nota":
            cb = tw.widget(i).findChild(QComboBox)
            cb.setCurrentIndex(cb.findText("Fichamento")); wait(300)
        shot_window(nm, d)
    d.close()

    # Sobre
    if want("sobre"):
        def fake_about(parent, title, text):
            box = QMessageBox(parent); box.setWindowTitle(title); box.setText(text)
            box.setIconPixmap(ICON.pixmap(64, 64)); box.show(); _popups.append(box)
            winpaths(box)
        QMessageBox.about = fake_about
        win.about(); wait(600)
        shot_window("sobre", _popups[-1])
        close_popups()


if __name__ == "__main__":
    app = QApplication(["pdf-explorer"])
    app.setApplicationName("pdf-explorer")
    app.setFont(QFont("Inter", 9))
    ICON = QIcon(str(paths.app_icon()))
    app.setWindowIcon(ICON)
    faulthandler.dump_traceback_later(int(os.environ.get("DUMP_AFTER", "600")), exit=True)
    fake_ollama.start()
    for stem, ds, q in (("pt_BR-faber-medium", "faber", "medium"),):
        (paths.VOZES / f"{stem}.onnx").write_bytes(b"")
        (paths.VOZES / f"{stem}.onnx.json").write_text(json.dumps(
            {"dataset": ds, "audio": {"quality": q, "sample_rate": 22050}, "language": {"code": "pt_BR"}}))

    db = Database()
    settings = Settings(db)
    apply_theme(app, settings["theme"])
    win = MainWindow(db)
    win.move(0, 0)
    win.resize(1480, 940)
    win.show()
    wait(1500)
    MAIN = 1


    def run():
        try:
            _run()
        except Exception:
            import traceback; traceback.print_exc()
        QTimer.singleShot(0, app.quit)

    QTimer.singleShot(200, run)
    app.exec()
