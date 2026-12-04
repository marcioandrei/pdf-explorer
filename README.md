# pdf-explorer

Gerenciador de PDFs acadêmicos **portátil para Windows** (roda de um pendrive), inspirado no Zotero e no plugin PDF++ do Obsidian.

**Versão 0.5.0** · Direitos autorais © 2026 Prof. Dr Márcio Andrei Guimarães · Licença [AGPL-3.0](LICENSE)

![pdf-explorer com um artigo aberto: biblioteca, leitor, nota e informações](manual/imagens/paineis.png)

- Biblioteca com pastas virtuais, tags, busca no texto completo (FTS5) e detecção de duplicatas
- Leitor de PDF com abas, anotações coloridas por categoria e recortes de imagem (.jpg)
- Nota em Markdown por PDF, com editor visual offline (Vditor), links que voltam ao trecho do PDF e exportação para .pdf e .docx
- OCR de PDFs digitalizados (Tesseract via MuPDF, português e inglês)
- Metadados por DOI (Crossref), citações ABNT/APA, importação e exportação RIS, CSV e BibTeX
- Mapa de relações entre documentos (tags, pastas, autores, ano, links e assuntos por IA)
- Resumos e perguntas sobre o PDF com IA **local** via [Ollama](https://ollama.com) (nada sai do seu computador)
- Leitura em voz alta offline, com vozes neurais Piper ou as vozes do Windows, destacando a frase lida
- Backup automático em .zip, com restauração

## Baixar

Baixe o `.zip` da versão mais recente em **[Releases](../../releases)**, descompacte e abra `Pdf explorer.exe`. Não precisa instalar. As pastas `Notas`, `PDFS`, `Sqlite`, `OCR` e `Vozes` são criadas ao lado do executável na primeira execução.

Para usar a IA, instale o Ollama e baixe um modelo (por exemplo `ollama pull gemma4:12b`). Para perguntas por semelhança, baixe também um modelo de embeddings como `multilingual-e5-large`.

## Gerar a partir do código (Windows)

1. Instale o Python 3.11 ou mais novo (marque **Add python.exe to PATH**).
2. Dê dois cliques em `build.bat`. O programa fica em `dist\Pdf explorer\`.
3. Para rodar direto do código, use `executar-dev.bat` (os dados ficam em `runtime\`).

## Manual de uso

O **[Manual de uso](MANUAL.md)** explica, passo a passo e com capturas de tela, todas as funções do programa ([versão em PDF](MANUAL.pdf), com sumário, para imprimir ou ler offline). O histórico do que cada fase acrescentou está em [LEIA-ME.md](LEIA-ME.md), e a especificação original em [pdf_explorer.md](pdf_explorer.md).

## Direitos autorais e licença

Copyright © 2026 Prof. Dr Márcio Andrei Guimarães.

pdf-explorer é software livre sob a [GNU Affero General Public License v3.0](LICENSE) (AGPL-3.0), exigida pelo PyMuPDF: você pode usar, copiar, estudar, modificar e redistribuir o programa, mantendo este aviso de direitos autorais e a mesma licença. O programa é distribuído sem nenhuma garantia.

Componentes de terceiros incluídos ou usados:

| Componente | Licença |
|---|---|
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) / MuPDF | AGPL-3.0 |
| [PySide6](https://doc.qt.io/qtforpython/) (Qt for Python) | LGPL-3.0 |
| [python-docx](https://github.com/python-openxml/python-docx) | MIT |
| [Vditor](https://github.com/Vanessa219/vditor) (em `src/pdfexplorer/editor/vditor`) | MIT |
| [highlight.js](https://github.com/highlightjs/highlight.js) (dentro do Vditor) | BSD-3-Clause |
| [tessdata](https://github.com/tesseract-ocr/tessdata) (em `ocr/tessdata`) | Apache-2.0 |
| [Piper](https://github.com/OHF-Voice/piper1-gpl) (piper-tts, com espeak-ng) | GPL-3.0 |
| [ONNX Runtime](https://github.com/microsoft/onnxruntime) | MIT |
| [NumPy](https://numpy.org) | BSD-3-Clause |
| Voz [pt_BR-faber-medium](https://huggingface.co/rhasspy/piper-voices/tree/main/pt/pt_BR/faber/medium) (baixada pelo `build.bat` para `Vozes`) | ver MODEL_CARD da voz |
