# Ferramentas do manual

- `gerar_pdf.py` + `manual.css`: geram o `MANUAL.pdf` a partir do `MANUAL.md` (capa, folha de rosto, sumário com
  páginas, cabeçalhos e rodapés). Precisa de [pandoc](https://pandoc.org) e `pip install weasyprint`.
  Na raiz do projeto: `python tools/manual/gerar_pdf.py`.
- `capturas/`: roteiros usados para tirar as capturas de tela em `manual/imagens` (rodam no Linux, com Xvfb):
  1. copie `src` e `ocr` para uma pasta de trabalho, por exemplo `/tmp/app`;
  2. `python make_samples.py /tmp/amostras` gera os artigos fictícios de exemplo;
  3. `python seed.py /tmp/app /tmp/amostras` monta a biblioteca de exemplo (pastas, tags, anotações e notas);
  4. `xvfb-run -s "-screen 0 2000x1400x24" python shots.py /tmp/app /tmp/capturas` abre o programa e salva as
     capturas (passe nomes no fim para tirar só algumas, por exemplo `paineis sobre`).
  O `fake_ollama.py` imita o Ollama só para a captura da janela do assistente de IA.
