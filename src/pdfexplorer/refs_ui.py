"""Janelas e fluxo da busca de metadados pelo DOI e das referências ABNT/APA."""
import re

from PySide6.QtCore import QEventLoop, QMimeData, QObject, Qt, Slot
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QDialogButtonBox, QHeaderView, QInputDialog,
                               QLabel, QListWidget, QListWidgetItem, QMessageBox, QProgressDialog,
                               QTableWidget, QTableWidgetItem, QVBoxLayout)

from . import cite, refs
from .bibio import TYPE_LABELS

FIELD_LABELS = [("title", "Título"), ("authors", "Autor(es)"), ("journal", "Revista / livro"), ("year", "Ano"),
                ("volume", "Volume"), ("issue", "Número"), ("page_range", "Páginas"), ("publisher", "Editora"),
                ("item_type", "Tipo"), ("doi", "DOI"), ("url", "URL"), ("abstract", "Resumo")]
TYPE_NAMES = dict(TYPE_LABELS)


def _show(key, value):
    value = value or ""
    if key == "item_type":
        return TYPE_NAMES.get(value, value)
    return value if len(value) < 160 else value[:157] + "..."


class ReviewDialog(QDialog):
    """Mostra lado a lado o que está no catálogo e o que veio do Crossref; a pessoa escolhe o que aplicar."""

    def __init__(self, row, found, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Metadados encontrados no Crossref")
        self.resize(820, 480)
        self.found = found
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Marque os campos que devem receber o valor encontrado:"))
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Campo", "Atual", "Encontrado"])
        self.table.verticalHeader().setVisible(False)
        self.table.setWordWrap(True)
        h = self.table.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(1, QHeaderView.Stretch)
        h.setSectionResizeMode(2, QHeaderView.Stretch)
        self.keys = []
        for key, label in FIELD_LABELS:
            new = (found.get(key) or "").strip()
            if not new:
                continue
            old = (row[key] or "").strip()
            r = self.table.rowCount()
            self.table.insertRow(r)
            check = QTableWidgetItem(label)
            check.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
            check.setCheckState(Qt.Checked if new != old else Qt.Unchecked)
            self.table.setItem(r, 0, check)
            for c, v in ((1, _show(key, old)), (2, _show(key, new))):
                it = QTableWidgetItem(v)
                it.setFlags(Qt.ItemIsEnabled)
                it.setToolTip(row[key] if c == 1 else new)
                self.table.setItem(r, c, it)
            self.keys.append(key)
        self.table.resizeRowsToContents()
        lay.addWidget(self.table)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Aplicar")
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def chosen(self):
        return {k: self.found[k] for r, k in enumerate(self.keys)
                if self.table.item(r, 0).checkState() == Qt.Checked}


class CandidateDialog(QDialog):
    def __init__(self, cands, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Resultados da busca pelo título")
        self.resize(720, 380)
        self.cands = cands
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Escolha o trabalho que corresponde a este PDF:"))
        self.list = QListWidget()
        self.list.setWordWrap(True)
        for c in cands:
            first = cite.split_authors(c["authors"])
            who = first[0][0] + (" et al." if len(first) > 1 else "") if first else "sem autor"
            it = QListWidgetItem(f"{c['title']}\n{who} · {c['year']} · {c['journal'] or c['publisher']}")
            self.list.addItem(it)
        if cands:
            self.list.setCurrentRow(0)
        self.list.itemDoubleClicked.connect(lambda _: self.accept())
        lay.addWidget(self.list)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def chosen(self):
        r = self.list.currentRow()
        return self.cands[r] if r >= 0 else None


def _wait(thread, parent, text):
    """Roda a thread mostrando uma janelinha de espera, sem travar a janela principal."""
    dlg = QProgressDialog(text, "Cancelar", 0, 0, parent)
    dlg.setWindowTitle("Crossref")
    dlg.setWindowModality(Qt.WindowModal)
    dlg.setMinimumDuration(300)
    loop = QEventLoop()
    thread.finished.connect(loop.quit)
    dlg.canceled.connect(loop.quit)
    if hasattr(thread, "progress"):
        thread.progress.connect(lambda d, t: (dlg.setMaximum(t), dlg.setValue(d)))
    thread.start()
    if not thread.isFinished():
        loop.exec()
    canceled = dlg.wasCanceled()
    if canceled and hasattr(thread, "stop"):
        thread.stop()
    dlg.close(); dlg.deleteLater()
    if canceled:
        thread.wait(100)
    return not canceled


def doi_for(db, pdf_id):
    """DOI do catálogo; se não houver, procura nas primeiras páginas (índice da busca ou o próprio PDF)."""
    row = db.pdf(pdf_id)
    doi = refs.clean_doi(row["doi"])
    if doi:
        return doi
    texts = []
    if db.has_fts:
        texts = [r[0] for r in db.con.execute(
            "SELECT text FROM search_fts WHERE pdf_id=? AND page IN (0, 1) ORDER BY page", (pdf_id,))]
    doi = refs.find_doi(texts)
    if not doi:
        doi = refs.doi_from_pdf(db.pdf_path(pdf_id))
    return doi


def lookup_one(db, pdf_id, parent):
    """Fluxo de um PDF: acha o DOI (ou pergunta / busca pelo título), consulta e mostra para revisar.
    Devolve True se algo foi alterado."""
    row = db.pdf(pdf_id)
    doi = doi_for(db, pdf_id)
    found = None
    if not doi:
        text, ok = QInputDialog.getText(
            parent, "Buscar dados pelo DOI",
            "Não achei o DOI nas primeiras páginas do PDF.\n\n"
            "Digite o DOI, ou deixe em branco para buscar pelo título no Crossref:")
        if not ok:
            return False
        doi = refs.clean_doi(text)
        if not doi:
            title, ok = QInputDialog.getText(parent, "Buscar pelo título", "Título do trabalho:",
                                             text=row["title"] or "")
            if not ok or not title.strip():
                return False
            authors = cite.split_authors(row["authors"])
            th = refs.TitleSearchThread(title.strip(), authors[0][0] if authors else "")
            result = {}
            th.done.connect(lambda c, e: result.update(c=c, e=e))
            if not _wait(th, parent, "Buscando pelo título no Crossref..."):
                return False
            th.wait()
            if result.get("e"):
                QMessageBox.warning(parent, "Crossref", f"Não foi possível buscar: {result['e']}.")
                return False
            if not result.get("c"):
                QMessageBox.information(parent, "Crossref", "Nenhum trabalho encontrado com esse título.")
                return False
            dlg = CandidateDialog(result["c"], parent)
            if dlg.exec() != QDialog.Accepted or not dlg.chosen():
                return False
            found = dlg.chosen()
    if found is None:
        th = refs.LookupThread([(pdf_id, doi)])
        result = {}
        th.found.connect(lambda _i, m: result.update(m=m))
        th.failed.connect(lambda _i, e: result.update(e=e))
        if not _wait(th, parent, f"Consultando o DOI {doi} no Crossref..."):
            return False
        th.wait()
        if "m" not in result:
            QMessageBox.warning(parent, "Crossref", f"Não foi possível obter os dados: {result.get('e', 'erro')}.")
            return False
        found = result["m"]
    dlg = ReviewDialog(row, found, parent)
    if dlg.exec() != QDialog.Accepted:
        return False
    upd = dlg.chosen()
    if upd:
        db.update_pdf(pdf_id, **upd)
    return bool(upd)


class _Receiver(QObject):
    """Recebe os resultados da thread na thread principal (conexão enfileirada)."""

    def __init__(self, found, failed):
        super().__init__()
        self._found, self._failed = found, failed

    @Slot(int, dict)
    def on_found(self, pid, data):
        self._found(pid, data)

    @Slot(int, str)
    def on_failed(self, pid, err):
        self._failed(pid, err)


def lookup_many(db, pdf_ids, parent):
    """Vários PDFs de uma vez, sem revisão item a item. Devolve os ids alterados."""
    from .importer import StepProgress
    box = QMessageBox(parent)
    box.setWindowTitle("Buscar dados pelo DOI")
    box.setText(f"Buscar no Crossref os dados de {len(pdf_ids)} PDF(s)?")
    box.setInformativeText("O DOI é procurado no cadastro e nas primeiras páginas de cada PDF. "
                           "PDFs sem DOI são pulados (use a busca de um PDF por vez para buscar pelo título).")
    b_fill = box.addButton("Preencher só campos vazios", QMessageBox.AcceptRole)
    b_all = box.addButton("Substituir os dados", QMessageBox.AcceptRole)
    box.addButton("Cancelar", QMessageBox.RejectRole)
    box.exec()
    if box.clickedButton() not in (b_fill, b_all):
        return []
    overwrite = box.clickedButton() is b_all
    prog = StepProgress(parent, "Procurando o DOI nos PDFs...", len(pdf_ids), minimum=3)
    jobs, no_doi = [], []
    for pid in pdf_ids:
        prog.step((db.pdf(pid)["title"] or "")[:60])
        d = doi_for(db, pid)
        (jobs.append((pid, d)) if d else no_doi.append(pid))
    prog.close()
    changed, errors = [], []

    def apply(pid, found):
        row = db.pdf(pid)
        upd = {k: v for k, v in found.items() if v and (overwrite or not (row[k] or "").strip()
                                                         or (k == "title" and row[k] == re.sub(r"\.pdf$", "", row["filename"], flags=re.I)))}
        if not overwrite and not row["doi"] and found.get("doi"):
            upd["doi"] = found["doi"]
        if upd:
            db.update_pdf(pid, **upd)
            changed.append(pid)

    if jobs:
        th = refs.LookupThread(jobs)
        rx = _Receiver(apply, lambda pid, e: errors.append(f"{db.pdf(pid)['title'] or db.pdf(pid)['filename']}: {e}"))
        th.found.connect(rx.on_found)       # o banco só é tocado na thread da janela
        th.failed.connect(rx.on_failed)
        _wait(th, parent, "Consultando o Crossref...")
        th.wait()
        QApplication.processEvents()
    msg = f"{len(changed)} PDF(s) atualizado(s)."
    if no_doi:
        msg += f"\n{len(no_doi)} sem DOI encontrado (pulados)."
    if errors:
        msg += f"\n{len(errors)} com erro:\n" + "\n".join(errors[:8]) + ("\n..." if len(errors) > 8 else "")
    QMessageBox.information(parent, "Buscar dados pelo DOI", msg)
    return changed


def copy_references(rows, style):
    md, h, plain = cite.references(rows, style)
    data = QMimeData()
    data.setHtml(f"<html><body style='font-family:Times New Roman'>{h}</body></html>")
    data.setText(plain)
    QApplication.clipboard().setMimeData(data)
    return len(rows)


def copy_in_text(row, style):
    text = f"({cite.in_text(row, style)})"
    QApplication.clipboard().setText(text)
    return text


STYLE_NAMES = {"abnt": "ABNT", "abnt2002": "ABNT (autor em maiúsculas)", "apa": "APA"}


def add_cite_actions(menu, get_rows, on_insert=None, status=None, on_insert_cite=None):
    """Monta o submenu de citação: copiar referência / citação e inserir na nota."""
    def ref(style):
        rows = get_rows()
        if rows:
            n = copy_references(rows, style)
            if status:
                status(f"{n} referência(s) {STYLE_NAMES[style]} copiada(s): é só colar no Word ou na nota.")

    def intext(style):
        rows = get_rows()
        if rows:
            t = copy_in_text(rows[0], style)
            if status:
                status(f"Citação copiada: {t}")
    for style in ("abnt", "apa"):
        menu.addAction(f"Copiar referência {STYLE_NAMES[style]}", lambda s=style: ref(s))
    menu.addSeparator()
    for style in ("abnt", "abnt2002", "apa"):
        menu.addAction(f"Copiar citação {STYLE_NAMES[style]}", lambda s=style: intext(s))
    if on_insert:
        menu.addSeparator()
        for style in ("abnt", "apa"):
            menu.addAction(f"Inserir referência {STYLE_NAMES[style]} na nota", lambda s=style: on_insert(s))
    if on_insert_cite:
        if not on_insert:
            menu.addSeparator()
        for style in ("abnt", "apa"):
            menu.addAction(f"Inserir citação {STYLE_NAMES[style]} na nota", lambda s=style: on_insert_cite(s))
