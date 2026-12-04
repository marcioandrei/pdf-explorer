"""Configurações do usuário e a janela de configurações."""
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (QCheckBox, QFileDialog, QColorDialog, QComboBox, QDialog, QDialogButtonBox,
                               QFontComboBox, QFormLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                               QPlainTextEdit, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QTabWidget,
                               QVBoxLayout, QWidget)

DEFAULTS = {
    "theme": "light",                 # light | dark
    "auto_add_opened": True,          # PDF aberto pelo leitor entra na pasta virtual ativa
    "import_mode": "ask",             # ask | keep | copy | move
    "note_font": "Segoe UI",
    "note_font_size": 11,
    "h1_size": 22,
    "h2_size": 18,
    "h3_size": 15,
    "callout_text_type": "quote",
    "callout_text_title": "Citação (p. {page})",
    "callout_text_color": "#3d7bd9",
    "callout_area_type": "figure",
    "callout_area_title": "Área (p. {page})",
    "callout_area_color": "#2e9e5b",
    "callout_citation": "abnt",       # none | abnt | abnt2002 | apa: citação no título do callout
    "convert_images_jpg": True,
    "default_zoom_mode": "width",     # width | page | 100
    # Categorias das anotações do painel B: nome e cor
    "annot_categories": [
        {"name": "Importante", "color": "#f1c40f"},
        {"name": "Conceito", "color": "#2ecc71"},
        {"name": "Método", "color": "#3498db"},
        {"name": "Dúvida", "color": "#e74c3c"},
        {"name": "Citar", "color": "#9b59b6"},
    ],
    "draw_width": 2,
    "ocr_lang": "por+eng",
    # Exportação da nota (.pdf e .docx). Margens em mm (padrão ABNT).
    "export_paper": "A4",             # A4 | Letter | Legal
    "export_orientation": "portrait", # portrait | landscape
    "export_margin_top": 30, "export_margin_bottom": 20,
    "export_margin_left": 30, "export_margin_right": 20,
    "export_include_title": True,
    # Importação de .ris/.csv: o que fazer com os PDFs anexos
    "ris_pdf_mode": "copy",           # copy | move | keep
    "highlight_opacity": 35,          # %
    "note_templates": [],             # vazio = modelos padrão (Livre, Fichamento, Resenha)
    "default_template": "Livre",      # modelo usado nas notas novas
    "backup_freq": "daily",           # daily | weekly | off
    "backup_dir": "",                 # vazio = pasta Backups ao lado do programa
    "backup_keep": 10,                # backups automáticos guardados
    "backup_pdfs": False,             # incluir os PDFs da pasta PDFS
    "ai_host": "http://127.0.0.1:11434",   # endereço do Ollama
    "ai_model": "gemma4:12b",         # modelo para resumir e responder
    "ai_embed_model": "",             # modelo de embeddings para achar trechos (vazio = palavras-chave)
    "ai_ctx": 16384,                  # tamanho do contexto (tokens)
    "ai_temperature": 0.3,
    "ai_autostart": False,            # abrir o Ollama junto com o programa
    "ai_ollama_path": "",             # caminho do Ollama (vazio = procurar sozinho)
    "startup_tabs": "last",           # last = reabrir os últimos PDFs | blank = abrir em branco
    "ai_ctx_model": {},               # contexto que coube na memória, por modelo (aprendido)
    "ai_ratio": {},                   # caracteres por token medidos, por modelo
    "tts_engine": "",                 # leitura em voz alta: winrt | sapi (vazio = o melhor disponível)
    "tts_voice": "",                  # nome da voz (vazio = Maria/português, se houver)
    "tts_rate": 0.0,                  # velocidade da fala, de -1 (lenta) a 1 (rápida)
}

IMPORT_MODES = [("ask", "Perguntar sempre"), ("keep", "Manter no local original"),
                ("copy", "Copiar para a pasta PDFS"), ("move", "Mover para a pasta PDFS")]


class Settings:
    def __init__(self, db):
        self.db = db
        self.values = dict(DEFAULTS)
        self.values.update(db.get_setting("user_settings", {}) or {})

    def __getitem__(self, key):
        return self.values.get(key, DEFAULTS.get(key))

    def __setitem__(self, key, value):
        self.values[key] = value
        self.save()

    def update(self, values):
        self.values.update(values)
        self.save()

    def save(self):
        self.db.set_setting("user_settings", self.values)


class ColorButton(QPushButton):
    def __init__(self, color):
        super().__init__()
        self.set_color(color)
        self.clicked.connect(self._pick)

    def set_color(self, color):
        self.color = color
        self.setText(color)
        self.setStyleSheet(f"background:{color}; color:white; padding:3px 10px;")

    def _pick(self):
        c = QColorDialog.getColor(QColor(self.color), self, "Escolher cor")
        if c.isValid():
            self.set_color(c.name())


class SettingsDialog(QDialog):
    def __init__(self, settings: Settings, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Configurações")
        self.resize(700, 560)
        self.s = settings
        tabs = QTabWidget()

        # Geral
        g = QWidget(); f = QFormLayout(g)
        self.theme = QComboBox(); self.theme.addItem("Clara", "light"); self.theme.addItem("Escura (cinza)", "dark")
        self.theme.setCurrentIndex(self.theme.findData(settings["theme"]))
        f.addRow("Interface:", self.theme)
        self.import_mode = QComboBox()
        for key, label in IMPORT_MODES:
            self.import_mode.addItem(label, key)
        self.import_mode.setCurrentIndex(self.import_mode.findData(settings["import_mode"]))
        f.addRow("Ao importar PDFs:", self.import_mode)
        self.auto_add = QCheckBox("Adicionar o PDF aberto no leitor à pasta virtual ativa")
        self.auto_add.setChecked(settings["auto_add_opened"])
        f.addRow(self.auto_add)
        self.zoom_mode = QComboBox()
        for key, label in (("width", "Largura da página"), ("page", "Página inteira"), ("100", "100%")):
            self.zoom_mode.addItem(label, key)
        self.zoom_mode.setCurrentIndex(self.zoom_mode.findData(settings["default_zoom_mode"]))
        f.addRow("Zoom inicial:", self.zoom_mode)
        self.startup = QComboBox()
        self.startup.addItem("Reabrir os PDFs que estavam abertos", "last")
        self.startup.addItem("Abrir em branco (sem PDFs)", "blank")
        self.startup.setCurrentIndex(max(0, self.startup.findData(settings["startup_tabs"])))
        f.addRow("Ao abrir o programa:", self.startup)
        tabs.addTab(g, "Geral")

        # Notas
        n = QWidget(); f = QFormLayout(n)
        self.font = QFontComboBox(); self.font.setCurrentFont(QFont(settings["note_font"]))
        f.addRow("Fonte das notas:", self.font)
        self.spins = {}
        for key, label in (("note_font_size", "Tamanho do texto:"), ("h1_size", "Tamanho H1:"),
                           ("h2_size", "Tamanho H2:"), ("h3_size", "Tamanho H3:")):
            sp = QSpinBox(); sp.setRange(6, 72); sp.setValue(settings[key]); self.spins[key] = sp
            f.addRow(label, sp)
        self.convert_jpg = QCheckBox("Converter imagens externas para .jpg")
        self.convert_jpg.setChecked(settings["convert_images_jpg"])
        f.addRow(self.convert_jpg)
        tabs.addTab(n, "Notas")

        # Callouts
        c = QWidget(); f = QFormLayout(c)
        self.texts = {}
        for key, label in (("callout_text_type", "Tipo do callout de texto:"),
                           ("callout_text_title", "Título do callout de texto:"),
                           ("callout_area_type", "Tipo do callout de área:"),
                           ("callout_area_title", "Título do callout de área:")):
            le = QLineEdit(settings[key]); self.texts[key] = le
            f.addRow(label, le)
        self.colors = {}
        for key, label in (("callout_text_color", "Cor do callout de texto:"),
                           ("callout_area_color", "Cor do callout de área:")):
            b = ColorButton(settings[key]); self.colors[key] = b
            f.addRow(label, b)
        self.citation = QComboBox()
        for key, label in (("none", "Nenhuma (só a página)"),
                           ("abnt", "ABNT 2023: (Silva, 2020, p. 5)"),
                           ("abnt2002", "ABNT antiga: (SILVA, 2020, p. 5)"),
                           ("apa", "APA: (Silva, 2020, p. 5)")):
            self.citation.addItem(label, key)
        self.citation.setCurrentIndex(max(0, self.citation.findData(settings["callout_citation"])))
        f.addRow("Citação no título do callout:", self.citation)
        tip = QLabel("Use {page} para o número da página e {cite} para a citação (autor, ano, página).\n"
                     "A citação só aparece quando o PDF tem autor cadastrado no painel D.")
        tip.setWordWrap(True); tip.setStyleSheet("color: gray;")
        f.addRow(tip)
        tabs.addTab(c, "Callouts")

        # Anotações
        a = QWidget(); av = QVBoxLayout(a)
        av.addWidget(QLabel("Categorias usadas ao destacar, sublinhar, marcar área, desenhar e nas notas adesivas:"))
        self.cat_table = QTableWidget(0, 2)
        self.cat_table.setHorizontalHeaderLabels(["Categoria", "Cor"])
        self.cat_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.cat_table.verticalHeader().setVisible(False)
        for c in settings["annot_categories"]:
            self._add_cat_row(c["name"], c["color"])
        av.addWidget(self.cat_table)
        row = QHBoxLayout()
        b_add = QPushButton("Adicionar categoria"); b_add.clicked.connect(lambda: self._add_cat_row("Nova", "#f39c12"))
        b_del = QPushButton("Remover selecionada"); b_del.clicked.connect(
            lambda: self.cat_table.removeRow(self.cat_table.currentRow()) if self.cat_table.currentRow() >= 0 else None)
        row.addWidget(b_add); row.addWidget(b_del); row.addStretch(1)
        av.addLayout(row)
        f = QFormLayout()
        self.draw_width = QSpinBox(); self.draw_width.setRange(1, 12); self.draw_width.setValue(settings["draw_width"])
        f.addRow("Espessura do desenho:", self.draw_width)
        self.hl_opacity = QSpinBox(); self.hl_opacity.setRange(10, 80); self.hl_opacity.setSuffix("%")
        self.hl_opacity.setValue(settings["highlight_opacity"])
        f.addRow("Transparência do destaque:", self.hl_opacity)
        av.addLayout(f)
        tabs.addTab(a, "Anotações")

        # Modelos de nota
        from .notes_extra import PLACEHOLDERS, templates
        t = QWidget(); tv = QVBoxLayout(t)
        self.tpls = [dict(x) for x in templates(settings)]
        top = QHBoxLayout()
        self.tpl_combo = QComboBox()
        top.addWidget(QLabel("Modelo:")); top.addWidget(self.tpl_combo, 1)
        b_new = QPushButton("Novo"); b_new.clicked.connect(self._tpl_new)
        b_rm = QPushButton("Remover"); b_rm.clicked.connect(self._tpl_remove)
        top.addWidget(b_new); top.addWidget(b_rm)
        tv.addLayout(top)
        nf = QFormLayout()
        self.tpl_name = QLineEdit()
        self.tpl_name.textEdited.connect(self._tpl_rename)
        nf.addRow("Nome:", self.tpl_name)
        tv.addLayout(nf)
        self.tpl_body = QPlainTextEdit()
        self.tpl_body.setPlaceholderText("Texto do modelo em Markdown. Ex.: ## Objetivo do texto")
        self.tpl_body.textChanged.connect(self._tpl_body_changed)
        tv.addWidget(self.tpl_body, 1)
        hint = QLabel("Campos que são trocados pelos dados do PDF: " +
                      ", ".join(f"{k} ({v})" for k, v in PLACEHOLDERS))
        hint.setWordWrap(True); hint.setStyleSheet("color: gray;")
        tv.addWidget(hint)
        df = QFormLayout()
        self.tpl_default = QComboBox()
        df.addRow("Modelo usado nas notas novas:", self.tpl_default)
        tv.addLayout(df)
        self._tpl_cur = -1
        self.tpl_combo.currentIndexChanged.connect(self._tpl_select)
        self._tpl_refresh(settings["default_template"], 0)
        tabs.addTab(t, "Modelos de nota")

        # Exportar / importar / OCR
        e = QWidget(); f = QFormLayout(e)
        self.paper = QComboBox()
        for key, label in (("A4", "A4 (210 × 297 mm)"), ("Letter", "Carta (216 × 279 mm)"),
                           ("Legal", "Ofício (216 × 356 mm)")):
            self.paper.addItem(label, key)
        self.paper.setCurrentIndex(max(0, self.paper.findData(settings["export_paper"])))
        f.addRow("Papel (.pdf e .docx):", self.paper)
        self.orient = QComboBox(); self.orient.addItem("Retrato", "portrait"); self.orient.addItem("Paisagem", "landscape")
        self.orient.setCurrentIndex(max(0, self.orient.findData(settings["export_orientation"])))
        f.addRow("Orientação:", self.orient)
        self.margins = {}
        for key, label in (("export_margin_top", "Margem superior:"), ("export_margin_bottom", "Margem inferior:"),
                           ("export_margin_left", "Margem esquerda:"), ("export_margin_right", "Margem direita:")):
            sp = QSpinBox(); sp.setRange(0, 80); sp.setSuffix(" mm"); sp.setValue(settings[key])
            self.margins[key] = sp
            f.addRow(label, sp)
        self.include_title = QCheckBox("Incluir título, autor, revista e ano no início")
        self.include_title.setChecked(settings["export_include_title"])
        f.addRow(self.include_title)
        f.addRow(QLabel("<small>Use &lt;break&gt; numa linha da nota para quebrar a página ao exportar.</small>"))
        self.ris_mode = QComboBox()
        for key, label in (("copy", "Copiar para a pasta PDFS"), ("move", "Mover para a pasta PDFS"),
                           ("keep", "Manter no local original")):
            self.ris_mode.addItem(label, key)
        self.ris_mode.setCurrentIndex(max(0, self.ris_mode.findData(settings["ris_pdf_mode"])))
        f.addRow("PDFs anexos ao importar .ris/.csv:", self.ris_mode)
        self.ocr_lang = QLineEdit(settings["ocr_lang"])
        f.addRow("Idiomas do OCR:", self.ocr_lang)
        f.addRow(QLabel("<small>Ex.: por+eng. Os idiomas ficam em OCR\\tessdata (arquivos .traineddata).</small>"))
        tabs.addTab(e, "Exportar e importar")

        # Backup
        b = QWidget(); f = QFormLayout(b)
        self.bk_freq = QComboBox()
        for key, label in (("daily", "Uma vez por dia"), ("weekly", "Uma vez por semana"), ("off", "Desligado")):
            self.bk_freq.addItem(label, key)
        self.bk_freq.setCurrentIndex(max(0, self.bk_freq.findData(settings["backup_freq"])))
        f.addRow("Backup automático:", self.bk_freq)
        row = QHBoxLayout()
        self.bk_dir = QLineEdit(settings["backup_dir"])
        self.bk_dir.setPlaceholderText("Pasta Backups, ao lado do programa")
        pick = QPushButton("Escolher…")
        pick.clicked.connect(self._pick_backup_dir)
        row.addWidget(self.bk_dir, 1); row.addWidget(pick)
        f.addRow("Pasta dos backups:", row)
        self.bk_keep = QSpinBox(); self.bk_keep.setRange(1, 200); self.bk_keep.setSuffix(" backups automáticos")
        self.bk_keep.setValue(settings["backup_keep"])
        f.addRow("Guardar os últimos:", self.bk_keep)
        self.bk_pdfs = QCheckBox("Incluir os PDFs da pasta PDFS (o backup fica bem maior)")
        self.bk_pdfs.setChecked(settings["backup_pdfs"])
        f.addRow(self.bk_pdfs)
        f.addRow(QLabel("<small>O backup guarda o banco (dados dos PDFs, pastas virtuais, tags, anotações e "
                        "configurações) e a pasta Notas, com as imagens. Para ter uma cópia fora do pendrive, "
                        "escolha uma pasta no computador ou numa pasta sincronizada (OneDrive, Google Drive). "
                        "Os backups feitos à mão e os feitos antes de restaurar nunca são apagados.</small>",
                        wordWrap=True))
        tabs.addTab(b, "Backup")

        # IA (Ollama)
        from . import ai
        i = QWidget(); f = QFormLayout(i)
        self.ai_host = QLineEdit(settings["ai_host"])
        f.addRow("Endereço do Ollama:", self.ai_host)
        self.ai_model = QComboBox(); self.ai_model.setEditable(True)
        self.ai_model.addItem(settings["ai_model"]); self.ai_model.setCurrentText(settings["ai_model"])
        f.addRow("Modelo para resumir e responder:", self.ai_model)
        self.ai_embed = QComboBox(); self.ai_embed.setEditable(True)
        self.ai_embed.addItem("(nenhum: procurar por palavras-chave)", "")
        if settings["ai_embed_model"]:
            self.ai_embed.addItem(settings["ai_embed_model"], settings["ai_embed_model"])
            self.ai_embed.setCurrentIndex(1)
        f.addRow("Modelo para achar trechos (embeddings):", self.ai_embed)
        self.ai_ctx = QComboBox()
        for n, label in ai.CTX_CHOICES:
            self.ai_ctx.addItem(label, n)
        self.ai_ctx.setCurrentIndex(max(0, self.ai_ctx.findData(int(settings["ai_ctx"]))))
        f.addRow("Contexto (quanto texto lê de uma vez):", self.ai_ctx)
        row = QHBoxLayout()
        test = QPushButton("Testar conexão e buscar modelos"); test.clicked.connect(self._ai_test)
        row.addWidget(test); row.addStretch(1)
        f.addRow(row)
        self.ai_status = QLabel(); self.ai_status.setWordWrap(True)
        f.addRow(self.ai_status)
        self.ai_autostart = QCheckBox("Iniciar o Ollama junto com o pdf-explorer (se ele ainda não estiver aberto)")
        self.ai_autostart.setChecked(bool(settings["ai_autostart"]))
        f.addRow(self.ai_autostart)
        row = QHBoxLayout()
        self.ai_path = QLineEdit(settings["ai_ollama_path"])
        self.ai_path.setPlaceholderText(ai.find_ollama() or "procura sozinho na pasta padrão do Ollama")
        pick = QPushButton("Escolher…"); pick.clicked.connect(self._pick_ollama)
        row.addWidget(self.ai_path, 1); row.addWidget(pick)
        f.addRow("Programa do Ollama:", row)
        f.addRow(QLabel("<small>O assistente usa o Ollama instalado no seu computador; o texto do PDF não sai da "
                        "máquina. Contexto maior lê mais páginas de uma vez (menos partes), mas usa mais memória "
                        "de vídeo. Com o modelo de embeddings (ex.: multilingual-e5-large), as perguntas sobre "
                        "PDFs longos acham os trechos pelo sentido, e não só pelas palavras.</small>",
                        wordWrap=True))
        tabs.addTab(i, "IA")

        lay = QVBoxLayout(self)
        lay.addWidget(tabs)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Cancel).setText("Cancelar")
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def _pick_ollama(self):
        f, _ = QFileDialog.getOpenFileName(self, "Programa do Ollama", self.ai_path.text(), "Programas (*.exe);;Todos (*)")
        if f:
            self.ai_path.setText(f)

    def _ai_test(self):
        from . import ai
        try:
            names = ai.list_models(self.ai_host.text())
        except ai.OllamaError as e:
            self.ai_status.setText(f"<span style='color:#b03a2e'>{e}</span>")
            return
        cur, cur_e = self.ai_model.currentText(), self.ai_embed.currentData() or ""
        chat = [n for n in names if not ai.is_embedding_model(n)]
        emb = [n for n in names if ai.is_embedding_model(n)]
        self.ai_model.clear(); self.ai_model.addItems(chat or [cur]); self.ai_model.setCurrentText(cur)
        self.ai_embed.clear(); self.ai_embed.addItem("(nenhum: procurar por palavras-chave)", "")
        for n in emb:
            self.ai_embed.addItem(n, n)
        self.ai_embed.setCurrentIndex(max(0, self.ai_embed.findData(cur_e)))
        miss = "" if cur in names else f" O modelo \"{cur}\" não está instalado."
        self.ai_status.setText(f"<span style='color:#1e8449'>Ollama conectado: {len(names)} modelo(s).</span>{miss}")

    def _pick_backup_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Pasta dos backups", self.bk_dir.text())
        if d:
            self.bk_dir.setText(d)

    def _add_cat_row(self, name, color):
        r = self.cat_table.rowCount()
        self.cat_table.insertRow(r)
        self.cat_table.setItem(r, 0, QTableWidgetItem(name))
        self.cat_table.setCellWidget(r, 1, ColorButton(color))

    # ---------- modelos de nota ----------
    def _tpl_refresh(self, default_name, select):
        self.tpl_combo.blockSignals(True); self.tpl_default.blockSignals(True)
        self.tpl_combo.clear(); self.tpl_default.clear()
        for x in self.tpls:
            self.tpl_combo.addItem(x["name"]); self.tpl_default.addItem(x["name"])
        self.tpl_combo.blockSignals(False); self.tpl_default.blockSignals(False)
        i = self.tpl_default.findText(default_name)
        self.tpl_default.setCurrentIndex(max(0, i))
        self._tpl_cur = -1
        self.tpl_combo.setCurrentIndex(min(select, len(self.tpls) - 1))
        self._tpl_select(self.tpl_combo.currentIndex())

    def _tpl_select(self, i):
        self._tpl_cur = -1                     # não grava enquanto carrega
        ok = 0 <= i < len(self.tpls)
        self.tpl_name.setText(self.tpls[i]["name"] if ok else "")
        self.tpl_body.setPlainText(self.tpls[i]["body"] if ok else "")
        self.tpl_name.setEnabled(ok); self.tpl_body.setEnabled(ok)
        self._tpl_cur = i if ok else -1

    def _tpl_body_changed(self):
        if self._tpl_cur >= 0:
            self.tpls[self._tpl_cur]["body"] = self.tpl_body.toPlainText()

    def _tpl_rename(self, text):
        if self._tpl_cur >= 0:
            default = self.tpl_default.currentText()
            old = self.tpls[self._tpl_cur]["name"]
            self.tpls[self._tpl_cur]["name"] = text
            self.tpl_combo.setItemText(self._tpl_cur, text)
            self.tpl_default.setItemText(self._tpl_cur, text)
            if default == old:
                self.tpl_default.setCurrentIndex(self._tpl_cur)

    def _tpl_new(self):
        self.tpls.append({"name": f"Modelo {len(self.tpls) + 1}", "body": "## \n"})
        self._tpl_refresh(self.tpl_default.currentText(), len(self.tpls) - 1)
        self.tpl_name.setFocus(); self.tpl_name.selectAll()

    def _tpl_remove(self):
        i = self.tpl_combo.currentIndex()
        if 0 <= i < len(self.tpls) and len(self.tpls) > 1:
            default = self.tpl_default.currentText()
            del self.tpls[i]
            self._tpl_refresh(default, max(0, i - 1))

    def result_values(self):
        v = {
            "theme": self.theme.currentData(),
            "import_mode": self.import_mode.currentData(),
            "auto_add_opened": self.auto_add.isChecked(),
            "default_zoom_mode": self.zoom_mode.currentData(),
            "note_font": self.font.currentFont().family(),
            "convert_images_jpg": self.convert_jpg.isChecked(),
        }
        v.update({k: sp.value() for k, sp in self.spins.items()})
        v.update({k: le.text() for k, le in self.texts.items()})
        v.update({k: b.color for k, b in self.colors.items()})
        cats = []
        for r in range(self.cat_table.rowCount()):
            item = self.cat_table.item(r, 0)
            name = item.text().strip() if item else ""
            if name:
                cats.append({"name": name, "color": self.cat_table.cellWidget(r, 1).color})
        v["annot_categories"] = cats or DEFAULTS["annot_categories"]
        v["draw_width"] = self.draw_width.value()
        v["export_paper"] = self.paper.currentData()
        v["export_orientation"] = self.orient.currentData()
        v.update({k: sp.value() for k, sp in self.margins.items()})
        v["export_include_title"] = self.include_title.isChecked()
        v["ris_pdf_mode"] = self.ris_mode.currentData()
        v["ocr_lang"] = self.ocr_lang.text().strip() or "por+eng"
        v["highlight_opacity"] = self.hl_opacity.value()
        v["callout_citation"] = self.citation.currentData()
        v["note_templates"] = [x for x in self.tpls if x["name"].strip()]
        v["default_template"] = self.tpl_default.currentText() or "Livre"
        v["backup_freq"] = self.bk_freq.currentData()
        v["backup_dir"] = self.bk_dir.text().strip()
        v["backup_keep"] = self.bk_keep.value()
        v["backup_pdfs"] = self.bk_pdfs.isChecked()
        v["ai_host"] = self.ai_host.text().strip() or DEFAULTS["ai_host"]
        v["ai_model"] = self.ai_model.currentText().strip() or DEFAULTS["ai_model"]
        emb = self.ai_embed.currentData()
        if emb is None or self.ai_embed.currentText() != self.ai_embed.itemText(self.ai_embed.currentIndex()):
            emb = self.ai_embed.currentText().strip()
        v["ai_embed_model"] = "" if (emb or "").startswith("(nenhum") else (emb or "")
        v["ai_autostart"] = self.ai_autostart.isChecked()
        v["ai_ollama_path"] = self.ai_path.text().strip()
        v["startup_tabs"] = self.startup.currentData()
        v["ai_ctx"] = self.ai_ctx.currentData()
        if v["ai_ctx"] != self.s["ai_ctx"]:
            v["ai_ctx_model"] = {}        # novo contexto escolhido: testa de novo o que cabe na memória
        return v
