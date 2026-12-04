# Manual de uso do pdf-explorer

**Versão 0.5.0** · Dezembro de 2026  
Direitos autorais © 2026 Prof. Dr Márcio Andrei Guimarães · Licença GNU AGPL-3.0  
Código e downloads: <https://github.com/marcioandrei/pdf-explorer>

O pdf-explorer é um gerenciador de PDFs acadêmicos portátil para Windows, que roda direto de um pendrive. Ele junta, num só programa, uma biblioteca de PDFs com pastas virtuais e tags (como no Zotero), um leitor com anotações coloridas e um caderno de notas em Markdown ligado ao trecho do PDF (como no plugin PDF++ do Obsidian). Também faz OCR de PDFs escaneados, cita em ABNT e APA, lê o texto em voz alta, desenha um mapa das ligações entre os textos e conversa sobre o PDF com uma IA que roda no seu próprio computador.

![](manual/imagens/visao-geral.png)
<p class="legenda">Figura 1. O pdf-explorer com um artigo aberto: biblioteca à esquerda, leitor e nota no centro, informações do PDF à direita.</p>

---

## Sumário

1. [Primeiros passos](#1-primeiros-passos)
2. [A janela e os quatro painéis](#2-a-janela-e-os-quatro-painéis)
3. [Painel A: Biblioteca](#3-painel-a-biblioteca)
4. [Painel B: Leitor de PDF](#4-painel-b-leitor-de-pdf)
5. [Anotações no PDF](#5-anotações-no-pdf)
6. [Leitura em voz alta](#6-leitura-em-voz-alta)
7. [OCR de PDFs escaneados](#7-ocr-de-pdfs-escaneados)
8. [Painel C: Nota](#8-painel-c-nota)
9. [Modelos de nota: Fichamento e Resenha](#9-modelos-de-nota-fichamento-e-resenha)
10. [Exportar a nota (.pdf, .docx, .txt)](#10-exportar-a-nota-pdf-docx-txt)
11. [Painel D: Informações do PDF](#11-painel-d-informações-do-pdf)
12. [DOI, citações e referências](#12-doi-citações-e-referências)
13. [Importar e exportar dados (RIS, CSV, BibTeX)](#13-importar-e-exportar-dados-ris-csv-bibtex)
14. [Busca no texto](#14-busca-no-texto)
15. [Mapa de ligações](#15-mapa-de-ligações)
16. [Assistente de IA (Ollama)](#16-assistente-de-ia-ollama)
17. [Backup e restauração](#17-backup-e-restauração)
18. [Configurações](#18-configurações)
19. [Atalhos de teclado](#19-atalhos-de-teclado)
20. [Dúvidas frequentes e solução de problemas](#20-dúvidas-frequentes-e-solução-de-problemas)
21. [Gerar o programa a partir do código](#21-gerar-o-programa-a-partir-do-código)
22. [Versão, direitos autorais e licença](#22-versão-direitos-autorais-e-licença)

---

## 1. Primeiros passos

### 1.1 Instalar

Não há instalação. Baixe o `.zip` da versão mais recente na página **Releases** do GitHub, descompacte numa pasta do computador ou do pendrive e abra **`Pdf explorer.exe`**.

Na primeira execução o programa cria, ao lado do executável, as pastas de que precisa:

```
Pdf explorer\
├── Pdf explorer.exe
├── Sistema\        bibliotecas do programa (não mexa)
├── Notas\          notas Markdown (.md), uma por PDF
│   └── Anexos\     imagens das notas (.jpg)
├── PDFS\           PDFs copiados ou movidos para o explorador
├── Sqlite\         pdf-explorer.db (catálogo, pastas, tags, anotações, configurações)
├── Backups\        backups .zip (criada no primeiro backup)
├── OCR\tessdata\   idiomas do OCR (português e inglês já incluídos)
└── Vozes\          vozes Piper da leitura em voz alta (.onnx + .onnx.json)
```

Para conferir a versão instalada, clique em **Sobre** na barra de cima (seção 22) ou, no Windows Explorer, clique com o botão direito em `Pdf explorer.exe` › **Propriedades** › aba **Detalhes**.

### 1.2 Levar no pendrive

Copie a pasta `Pdf explorer` inteira. Os caminhos dos arquivos que ficam dentro dela são gravados de forma relativa, então tudo continua funcionando quando a letra do pendrive muda de um computador para outro.

> **Atenção:** um PDF catalogado com a opção "manter no local original" só abre no computador onde ele está. Para levar o PDF junto, escolha **copiar** ou **mover** para a pasta `PDFS` ao importar.

### 1.3 A primeira vez

Com a biblioteca vazia, o programa abre a janela **Bem-vindo ao pdf-explorer** e pergunta como começar: **Adicionar um PDF**, **Buscar em uma pasta**, **Buscar no PC inteiro** ou **Depois**.

![](manual/imagens/janela-vazia.png)
<p class="legenda">Figura 2. A janela antes de abrir um PDF. Os quatro painéis já aparecem, vazios.</p>

### 1.4 Seu primeiro PDF, em 5 passos

1. Arraste um PDF do Windows Explorer para o painel A (à esquerda). Escolha **copiar** para a pasta PDFS.
2. Dê dois cliques no PDF na lista. Ele abre no painel B (leitor) e a nota dele aparece no painel C.
3. No painel D (direita), clique em **DOI** para preencher título, autores, revista e ano pela internet.
4. No leitor, selecione um trecho com a ferramenta de texto (Ɪ). Ele vai para a nota como um callout com link para a página.
5. Clique em **Citar** no painel D para copiar a referência em ABNT ou APA.

---

## 2. A janela e os quatro painéis

A janela tem uma barra de ferramentas no topo e quatro painéis, identificados pelas letras A, B, C e D. O título da janela mostra o nome do PDF aberto, a versão do programa e "Prof. Dr Márcio Andrei Guimarães".

![](manual/imagens/paineis.png)
<p class="legenda">Figura 3. Os quatro painéis: A · Biblioteca, B · Leitor de PDF, C · Nota e D · Informações.</p>

| Painel | Posição padrão | Função |
|---|---|---|
| **A · Biblioteca** | esquerda | pastas virtuais, lista de PDFs, pesquisa e busca no texto |
| **B · Leitor de PDF** | centro, em cima | o PDF, com abas, zoom, anotações, OCR e leitura em voz alta |
| **C · Nota** | centro, embaixo | a nota Markdown do PDF aberto, com editor visual |
| **D · Informações** | direita | dados bibliográficos, tags, DOI, citações, importar e exportar |

Os painéis seguem o PDF aberto: ao trocar de aba no leitor, a nota (C) e as informações (D) mudam junto.

### 2.1 Arrumar os painéis

- **Redimensionar:** arraste a divisa entre dois painéis.
- **Mudar de lugar:** arraste a barra de título do painel (por exemplo "C · Nota") para outra borda da janela.
- **Destacar:** os painéis B e C podem virar janelas soltas, por exemplo para ficar num segundo monitor. Use o botão ◱ no canto do painel, ou o menu **Workspace › Destacar painel B / C**. **Recolocar painéis destacados** traz de volta.
- **Fechar e reabrir:** o ✕ no canto fecha o painel; reabra pelo menu **Workspace**.
- **Recolher:** os botões **Biblioteca** e **Informações**, à esquerda da barra de cima, escondem e mostram os painéis A e D, dando mais espaço para a leitura.

### 2.2 Barra de cima

![](manual/imagens/barra-superior.png)
<p class="legenda">Figura 4. A barra de cima. O título do PDF aberto fica no meio.</p>

| Botão | O que faz |
|---|---|
| **Biblioteca / Informações** | recolhe ou mostra os painéis A e D |
| **Workspace** | layouts dos painéis (seção 2.3) |
| **Mapa** | mapa de ligações entre PDFs (seção 15) |
| **IA** | assistente de IA (seção 16) |
| **Backup** | fazer, restaurar e configurar backups (seção 17) |
| **Configurações** (⚙, Ctrl+,) | todas as preferências (seção 18) |
| **Sobre** (?) | versão, direitos autorais, pasta do programa e data do último backup (seção 22) |

### 2.3 Workspace (layouts)

![](manual/imagens/menu-workspace.png)
<p class="legenda">Figura 5. Menu Workspace.</p>

- **Salvar workspace** (Ctrl+Shift+S) grava a posição e o tamanho de todos os painéis.
- **Restaurar workspace salvo** volta ao layout gravado. Ele também é usado sempre que o programa abre.
- **Layout padrão** volta à arrumação original.
- As caixas no fim do menu mostram ou escondem cada painel.

### 2.4 Tema e fundo branco

Em **Configurações › Geral › Interface**, escolha o tema **claro** ou **escuro** (cinza). Em qualquer tema, a página do PDF e a nota ficam sempre com fundo branco, para facilitar a leitura.

### 2.5 Ao abrir o programa

Em **Configurações › Geral › Ao abrir o programa**, escolha entre **reabrir os PDFs que estavam abertos** ou **abrir em branco**. Ao reabrir, só o PDF da aba ativa é carregado de imediato; os outros carregam quando você clica na aba, o que deixa a abertura rápida.

---

## 3. Painel A: Biblioteca

![](manual/imagens/painel-a.png)
<p class="legenda">Figura 6. Painel A: barra de botões, pesquisa, pastas virtuais (em cima) e a lista de PDFs (embaixo).</p>

A barra do painel tem, da esquerda para a direita: 📁 **Nova pasta virtual**, ＋ **Adicionar PDFs**, 🔍 **Procurar PDFs no PC**, ✕ **Excluir pastas selecionadas** e 🗑 **Remover PDFs selecionados do explorador**.

### 3.1 Pastas virtuais

As pastas virtuais organizam a biblioteca sem mexer nos arquivos do disco. Um mesmo PDF pode estar em várias pastas ao mesmo tempo.

- No topo ficam **Todos os PDFs** e **Sem pasta**; abaixo, suas pastas em ordem alfabética, cada uma com a quantidade de PDFs e uma cor.
- **Criar:** botão 📁, ou botão direito na área das pastas › **Nova pasta virtual**.
- **Renomear:** duplo clique na pasta, ou botão direito › **Renomear**.
- **Cor:** botão direito › **Cor da pasta...**
- **Excluir:** botão direito › **Excluir pasta**, ou o botão ✕ para as pastas selecionadas. **Os PDFs não são apagados**, só saem da pasta.

![](manual/imagens/biblioteca-menu-pasta.png)
<p class="legenda">Figura 7. Menu de uma pasta virtual (botão direito).</p>

### 3.2 Adicionar PDFs

![](manual/imagens/biblioteca-adicionar.png)
<p class="legenda">Figura 8. Botão ＋ Adicionar PDFs.</p>

Há várias formas:

- **Arrastar** PDFs ou pastas inteiras do Windows Explorer para a lista ou para uma pasta virtual.
- Botão ＋ › **Adicionar PDFs avulsos...** ou **Adicionar PDFs de uma pasta do PC...**
- Botão direito numa pasta virtual › as mesmas opções (os PDFs já entram naquela pasta).
- 🔍 **Procurar PDFs no PC:** na primeira vez varre todas as unidades do computador (ignorando as pastas do Windows e de Programas); nas próximas, mostra só os PDFs novos.
- 📂 **Abrir PDF** no leitor. Se a opção estiver ligada em Configurações › Geral, o PDF aberto também entra na pasta virtual ativa.

Ao importar, o programa pergunta o que fazer com o arquivo:

![](manual/imagens/importar-dialogo.png)
<p class="legenda">Figura 9. Escolha do que fazer com os PDFs importados.</p>

| Opção | Resultado |
|---|---|
| **Manter no local original** | o PDF fica onde está; só é catalogado |
| **Copiar** para a pasta PDFS | uma cópia vai para a pasta `PDFS` do programa (bom para pendrive) |
| **Mover** para a pasta PDFS | o arquivo sai do lugar original e vai para `PDFS` |

Marque **Lembrar minha escolha** para não ser perguntado de novo (dá para mudar em Configurações › Geral › Ao importar PDFs). **Duplicatas** são detectadas pelo conteúdo do arquivo, mesmo que o nome seja diferente.

### 3.3 Organizar PDFs

Clique com o botão direito num PDF da lista (ou em vários selecionados com Ctrl ou Shift):

![](manual/imagens/biblioteca-menu-pdf.png)
<p class="legenda">Figura 10. Menu de um PDF na biblioteca.</p>

- **Abrir** e **Mostrar no Explorador de Arquivos** (abre a pasta do Windows onde o PDF está).
- **Buscar dados pelo DOI** e **Citar**, com um ou vários PDFs (seção 12).
- **Adicionar à pasta:** copia para outra pasta virtual. Arrastar o PDF até a pasta faz o mesmo.
- **Mover para outra pasta:** tira da pasta atual e põe na escolhida.
- **Remover da pasta:** o PDF sai só da pasta e continua na biblioteca.
- **Remover do explorador...:** tira o PDF do catálogo (pede confirmação).

### 3.4 Pesquisar

O campo **Pesquisar PDFs catalogados** filtra a lista por **título, autor, revista, ano, nome do arquivo e tags**. Clicar numa tag no painel D também filtra a biblioteca por ela. Para procurar **dentro do texto** dos PDFs e das notas, use o botão **No texto** ao lado do campo (seção 14).

---

## 4. Painel B: Leitor de PDF

![](manual/imagens/painel-b.png)
<p class="legenda">Figura 11. Painel B com destaques, sublinhado, desenho e nota adesiva.</p>

O leitor tem duas barras. A primeira cuida da navegação e do zoom; a segunda, das ferramentas de captura, anotação, OCR e leitura em voz alta.

![](manual/imagens/leitor-barras.png)
<p class="legenda">Figura 12. As duas barras do leitor.</p>

| Botão | Função |
|---|---|
| 📂 | abrir um PDF do computador |
| porta com seta | fechar o PDF (salva e fecha também a nota) |
| ☰ | barra lateral com Miniaturas, Sumário e Anotações |
| ▲ / ▼ e o número | página anterior, próxima e ir para a página |
| − / controle / + / % | zoom |
| Largura da página | modo de zoom: largura, página inteira ou porcentagens fixas |
| ✋ Navegar | rolar, clicar em links e em notas adesivas |
| Ɪ e ⬚ | copiar texto ou área para a nota |
| Categoria | categoria e cor das próximas anotações |
| ✎, U, ▭, desenho, nota | destacar, sublinhar, marcar área, desenhar, nota adesiva |
| 🖼 | extrair as imagens do PDF |
| OCR | reconhecer o texto de páginas escaneadas |
| 🔊 ❚❚ ■ | ler em voz alta, pausar e parar |

### 4.1 Ler e navegar

- Rolagem contínua entre as páginas; indicação "página X de N".
- **Zoom:** botões − e +, controle deslizante, campo de porcentagem, **Ctrl + roda do mouse**, **largura da página** e **página inteira**. O zoom inicial é escolhido em Configurações › Geral.
- As páginas são desenhadas em segundo plano, então a janela não trava com PDFs escaneados grandes.
- **Nada é gravado dentro do PDF.** Anotações, OCR e notas ficam no banco do programa e na pasta Notas.

### 4.2 Barra lateral

O botão ☰ abre a barra lateral com três abas: **Miniaturas** (clique para ir à página), **Sumário** (o índice do PDF, quando ele tem) e **Anotações** (seção 5.3).

### 4.3 Abas

Cada PDF aberto ganha uma aba no alto do leitor, e a nota do painel C acompanha a aba ativa.

- Cada aba lembra a página e o zoom.
- **Ctrl+Tab** / **Ctrl+Shift+Tab** trocam de aba; **Ctrl+W** fecha a aba atual.
- Botão direito numa aba: **Fechar aba**, **Fechar as outras abas**, **Fechar todas as abas**.
- Até 15 abas ficam abertas; passando disso, fecha a usada há mais tempo.

### 4.4 Captura de texto e de área

- **Selecionar texto (Ɪ):** a seleção funciona letra por letra, como num editor de texto; duplo clique seleciona uma palavra. Ao soltar o mouse, o texto é copiado e inserido na nota como **callout**, com link para o trecho. Dá para arrastar de uma página para a seguinte: a tela rola sozinha ao chegar na borda.
- **Selecionar área (⬚):** recorta um retângulo da página (uma figura, uma tabela, uma fórmula), salva como `.jpg` em `Notas\Anexos` e insere a imagem na nota, também com link.

Essas duas ferramentas aparecem tanto na barra do leitor quanto na barra da nota.

### 4.5 Extrair imagens

O botão 🖼 **Extrair imagens do PDF para uma pasta** salva todas as imagens do PDF numa pasta que você escolhe, com nomes como `nome-do-pdf_p003_01.jpg`.

---

## 5. Anotações no PDF

A segunda barra do leitor tem as ferramentas de anotação:

| Ferramenta | Uso |
|---|---|
| **Navegar** (✋) | modo normal: rolar, clicar em links e em notas adesivas |
| **Destacar** | marca-texto sobre o trecho selecionado |
| **Sublinhar** | sublinha o trecho selecionado |
| **Marcar área** | retângulo colorido sobre uma região (figura, tabela) |
| **Desenhar** | traço livre com o mouse |
| **Nota adesiva** | clique na página para colar um bilhete |

Destacar e sublinhar também funcionam de uma página para a outra. Uma anotação com comentário ganha uma bolinha na ponta.

### 5.1 Categorias e cores

![](manual/imagens/categorias.png)
<p class="legenda">Figura 13. Categorias padrão.</p>

A cor de cada anotação vem da **Categoria** escolhida na caixa da barra: **Importante** (amarelo), **Conceito** (verde), **Método** (azul), **Dúvida** (vermelho) e **Citar** (roxo). Escolha a categoria antes de anotar. As categorias, suas cores, a espessura do desenho e a transparência do destaque são editadas em **Configurações › Anotações**.

### 5.2 Menu de uma anotação

![](manual/imagens/anotacao-menu.png)
<p class="legenda">Figura 14. Botão direito sobre um destaque.</p>

Botão direito numa anotação:

- **Enviar para a nota**, com link para o trecho;
- **Copiar texto**;
- **Ler em voz alta** (só aquele trecho);
- **Editar comentário...** (ou **Editar nota adesiva...**);
- **Categoria**, para trocar a categoria e a cor;
- **Excluir anotação**.

**Notas adesivas:** passe o mouse por cima para ler; no modo Navegar, clique para editar.

### 5.3 Lista de anotações

![](manual/imagens/lateral-anotacoes.png)
<p class="legenda">Figura 15. Aba Anotações da barra lateral, com filtro por categoria.</p>

Na barra lateral (☰) › aba **Anotações** aparecem todas as anotações do PDF, com a página, o tipo e o começo do texto. A caixa no alto filtra por categoria. Clique numa anotação para ir até o trecho.

### 5.4 Enviar todas as anotações para a nota

Na aba Anotações, o botão **Enviar para a nota** coloca na nota todas as anotações do PDF (ou só as da categoria escolhida no filtro), **agrupadas por página** ou **agrupadas por categoria**. Cada uma entra como callout com link para o trecho, com o texto marcado, o comentário e, nas áreas marcadas, a imagem da área. Cada categoria vira um tipo de callout com a cor dela.

![](manual/imagens/leitor-area.png)
<p class="legenda">Figura 16. Uma figura marcada com a ferramenta Marcar área (categoria Citar).</p>

---

## 6. Leitura em voz alta

O programa lê o PDF em voz alta **sem internet**, com as vozes neurais **Piper** (mais naturais, já incluídas) ou com as vozes instaladas no Windows. A frase que está sendo lida fica destacada em verde (e a palavra em amarelo), e a página rola sozinha acompanhando a leitura.

![](manual/imagens/voz-lendo.png)
<p class="legenda">Figura 17. Leitura em andamento: frase em verde, palavra em amarelo e "Lendo p. 1" na barra.</p>

### 6.1 Ler, pausar e parar

- 🔊 **Ler em voz alta** (ou **F5**): lê a partir do começo da página atual e segue pelas páginas seguintes. Se houver texto selecionado, lê só a seleção.
- **❚❚ / ▶** (ou **F5** de novo): pausa e continua.
- **■** (ou **Shift+F5**): para a leitura.
- **Botão direito na página › Ler em voz alta a partir daqui**: começa na frase onde você clicou.
- **Botão direito num destaque ou sublinhado › Ler em voz alta**: lê só aquele trecho.

### 6.2 Escolher a voz e a velocidade

![](manual/imagens/voz-menu.png)
<p class="legenda">Figura 18. A setinha ao lado do 🔊 abre o menu da leitura; o submenu Voz lista as vozes Piper e as do Windows.</p>

A setinha ao lado do 🔊 abre o menu com **Ler a partir da página atual**, **Ler só a página atual**, **Ler o trecho selecionado**, **Voz**, **Velocidade** (de Muito lenta a Máxima), **Baixar mais vozes** e **Como instalar mais vozes**. A voz e a velocidade escolhidas ficam guardadas.

**Vozes Piper.** A voz padrão é a **Faber** (português do Brasil), que fica na pasta `Vozes`. Ela soa mais natural que as vozes do Windows; com ela, o destaque da palavra é uma estimativa que acompanha o tempo da fala.

**Vozes do Windows.** A Maria (português do Brasil) costuma vir com o Windows. Para instalar ou conferir: Configurações do Windows › Hora e idioma › Fala › Vozes › **Adicionar vozes** › Português (Brasil). Depois feche e abra o pdf-explorer.

### 6.3 Baixar mais vozes

No menu da setinha, escolha **Baixar mais vozes (Piper, vários idiomas)...** (também está no fim do submenu **Voz**). A janela mostra o catálogo oficial de vozes Piper, com dezenas de idiomas.

![](manual/imagens/vozes-baixar.png)
<p class="legenda">Figura 19. Janela Baixar mais vozes, com as vozes do português do Brasil.</p>

1. Escolha o **idioma** (o português do Brasil vem selecionado).
2. Escolha a voz na lista. A coluna **Qualidade** vai de muito baixa a alta; a média costuma ser o melhor equilíbrio entre naturalidade e tamanho (cerca de 60 MB). A coluna **Situação** mostra as vozes já instaladas.
3. Clique em **Baixar** (ou dê dois cliques). A barra mostra o progresso; **Cancelar download** interrompe.
4. A voz aparece na hora no menu **Voz**, sem precisar reabrir o programa.

**Remover** apaga a voz escolhida da pasta `Vozes`. **Abrir a pasta Vozes** mostra a pasta no Windows. Só esta janela usa a internet; a leitura continua offline. Também dá para copiar vozes baixadas à mão (os arquivos `.onnx` e `.onnx.json`, de <https://huggingface.co/rhasspy/piper-voices>) para a pasta `Vozes`. Para ler um PDF em outro idioma, escolha uma voz daquele idioma.

PDFs escaneados precisam de **OCR** antes (seção 7): a leitura usa o texto reconhecido. Páginas sem texto são puladas.

---

## 7. OCR de PDFs escaneados

PDFs digitalizados (fotos de páginas) não têm texto selecionável. O botão **OCR** no leitor reconhece o texto usando o Tesseract embutido, **100% offline**.

![](manual/imagens/ocr-dialogo.png)
<p class="legenda">Figura 20. Janela do OCR.</p>

1. Clique em **OCR**.
2. Escolha as páginas: **Só páginas sem texto** (recomendado), **Só a página atual** ou **Todas as páginas** (refazendo as já reconhecidas).
3. Escolha o idioma (`por+eng` vem pronto) e a resolução (300 dpi é um bom padrão).
4. Clique em **Iniciar OCR** e acompanhe a barra de progresso. O botão ■ **Parar o OCR** interrompe.

O texto reconhecido fica no banco do programa; **o PDF não é alterado**. Depois disso, dá para selecionar, copiar para a nota, destacar, sublinhar, procurar e ouvir o texto dessas páginas.

**Outros idiomas:** baixe o arquivo `.traineddata` do idioma em <https://github.com/tesseract-ocr/tessdata_fast> e copie para a pasta `OCR\tessdata`. Depois escreva o código do idioma no campo Idioma(s), por exemplo `por+eng+spa`. O padrão fica em Configurações › Exportar e importar.

---

## 8. Painel C: Nota

Cada PDF tem **uma nota Markdown** (`.md`) na pasta `Notas`, com o nome do título do PDF. A nota é salva automaticamente enquanto você escreve; o horário do último salvamento aparece na barra ("salvo às 14:32:10").

![](manual/imagens/nota-visual.png)
<p class="legenda">Figura 21. A nota no modo visual: callouts com links para o PDF, lista de tarefas e o horário da sessão.</p>

### 8.1 Barra da nota

| Botão | Função |
|---|---|
| **M↓** | modo código (Markdown puro) |
| 👁 | modo visual (texto formatado) |
| Ɪ e ⬚ | capturar texto ou área do PDF |
| 🖼 | inserir imagem externa |
| 🔗 | inserir link (site, vídeo, áudio) |
| ⤓ | inserir quebra de página (`<break>`) |
| **Modelo** | inserir Fichamento, Resenha ou outro modelo (seção 9) |
| ⇪ | exportar a nota (seção 10) |

No modo visual aparece também a barra do editor: títulos, negrito, itálico, tachado, link, listas, lista de tarefas, citação, linha, código, tabela, desfazer e refazer.

### 8.2 Dois modos de edição

| Modo | Botão | Para quê |
|---|---|---|
| **Código** | M↓ | edita o Markdown puro |
| **Visual** | 👁 | edita já formatado, no estilo Obsidian/Typora |

No modo **visual** você escreve e vê ao mesmo tempo os callouts coloridos, imagens, tabelas, listas de tarefas, fórmulas e diagramas Mermaid. O editor (Vditor) funciona sem internet.

![](manual/imagens/nota-codigo.png)
<p class="legenda">Figura 22. A mesma nota no modo código, com o cabeçalho (frontmatter) no início.</p>

### 8.3 O que a nota já traz

- **Cabeçalho (frontmatter)** com Título, Autor, Revista e Ano, atualizado automaticamente quando você muda os dados no painel D.
- **Data e hora** (🕒) a cada vez que o PDF é aberto, logo depois da última anotação. Se a sessão anterior ficou vazia, o horário é atualizado em vez de repetido.

### 8.4 Inserir conteúdo

- **Texto do PDF:** ferramenta Ɪ. Vira callout com o título "Citação (Silva, 2020, p. 6)" e link para o trecho.
- **Recorte do PDF:** ferramenta ⬚. Vira imagem `.jpg` dentro de um callout.
- 🖼 **Inserir imagem externa:** a imagem é convertida para `.jpg` e renomeada (`nome-da-nota_001.jpg`, `_002`...) em `Notas\Anexos`.
- **Colar imagem** (Ctrl+V) ou **arrastar** imagens para a nota também salva em `Notas\Anexos`.
- 🔗 **Inserir link** para um site, vídeo ou áudio.
- ⤓ **Inserir quebra de página** (`<break>`), usada ao exportar.
- **Modelo**, **Citar** (painel D) e **Resposta da IA** (seção 16).

![](manual/imagens/nota-figura.png)
<p class="legenda">Figura 23. Recorte de uma figura do PDF, inserido com a ferramenta ⬚, e uma tabela em Markdown.</p>

### 8.5 Links que voltam ao PDF (como no PDF++)

Todo texto ou área enviado para a nota ganha um título com link, por exemplo `[Citação (p. 3)](pdfexplorer://...)`.

- No **modo visual**, um **clique simples** no link abre o PDF, vai até a página e **pisca o trecho em laranja**.
- No **modo código**, use **Ctrl + clique**.
- Links para sites e vídeos abrem no navegador.
- Links para outras notas (`[[nome da nota]]`) e callouts vindos de outros PDFs aparecem no Mapa de ligações (seção 15).

### 8.6 Aparência da nota

Em **Configurações › Notas** escolha a fonte e os tamanhos (texto, H1, H2, H3). Em **Configurações › Callouts** escolha a cor e o título de cada tipo de callout (seção 12.3).

---

## 9. Modelos de nota: Fichamento e Resenha

![](manual/imagens/nota-modelo.png)
<p class="legenda">Figura 24. Botão Modelo, na barra da nota.</p>

Três modelos já vêm prontos: **Livre** (vazio), **Fichamento** e **Resenha**.

- **Nota nova:** o modelo escolhido em **Configurações › Modelos de nota › Modelo usado nas notas novas** é usado quando um PDF ganha sua primeira nota.
- **Nota que já existe:** o botão **Modelo** na barra da nota insere o modelo no fim.

![](manual/imagens/config-modelos.png)
<p class="legenda">Figura 25. Edição dos modelos em Configurações › Modelos de nota.</p>

Em Configurações › Modelos de nota dá para editar os modelos, criar novos (**Novo**), apagar (**Remover**) e escolher o padrão. Estes campos são trocados pelos dados do PDF:

| Campo | Vira |
|---|---|
| `{titulo}` | título do PDF |
| `{autores}` | autores |
| `{ano}` | ano |
| `{revista}` | revista ou livro |
| `{doi}` | DOI |
| `{referencia}` | referência completa em ABNT |
| `{referencia_apa}` | referência completa em APA |
| `{citacao}` | citação curta, ex.: (Silva, 2020) |
| `{data}` | data de hoje |

---

## 10. Exportar a nota (.pdf, .docx, .txt)

![](manual/imagens/nota-exportar.png)
<p class="legenda">Figura 26. Botão ⇪ Exportar nota.</p>

- **.pdf:** sai igual ao modo visual, com callouts coloridos, imagens, tabelas, fórmulas e diagramas Mermaid desenhados.
- **.docx (Word):** títulos, listas, negrito e itálico, callouts sombreados, imagens e tabelas. Diagramas Mermaid vão como código.
- **.txt:** texto puro.

Em **Configurações › Exportar e importar** escolha o papel (A4, Carta, Ofício), a orientação e as margens. O padrão segue a **ABNT: 3 cm em cima e à esquerda, 2 cm embaixo e à direita**. Marque **Incluir título, autor, revista e ano no início** para abrir o documento com os dados do PDF. Uma linha `<break>` na nota vira quebra de página.

---

## 11. Painel D: Informações do PDF

![](manual/imagens/painel-d.png)
<p class="legenda">Figura 27. Painel D: dados bibliográficos, tags e dados do arquivo.</p>

### 11.1 Botões do painel

| Botão | Função |
|---|---|
| ⇪ | exportar dados (CSV, RIS ou BibTeX) |
| **CSV** | importar dados de um CSV |
| **RIS** | importar um .ris com os PDFs anexos |
| **DOI** | buscar os dados na internet pelo DOI (Crossref) |
| **Citar** | copiar referência ou citação, ou inserir na nota |

### 11.2 Dados bibliográficos

Clique num campo para editar: **título, autor(es), revista/livro, ano, tipo** (artigo, livro, capítulo...), **volume, número, páginas, editora, DOI, URL e resumo**. Separe vários autores com ponto e vírgula. As mudanças vão para o cabeçalho da nota.

### 11.3 Tags

- Digite a tag no campo **Nova tag** e tecle **Enter**. Várias de uma vez: separe por vírgula.
- Clique no ✕ de uma tag para tirá-la do PDF.
- Embaixo aparecem **todas as tags** da biblioteca: clique numa para filtrar a lista do painel A.

### 11.4 Arquivo

Nome e local do arquivo, número de páginas, tamanho, data em que foi adicionado, último acesso, pastas virtuais e caminho da nota.

---

## 12. DOI, citações e referências

### 12.1 Buscar dados pelo DOI

Botão **DOI** no painel D, ou botão direito na biblioteca › **Buscar dados pelo DOI**.

1. O programa procura o DOI no cadastro ou nas primeiras páginas do PDF.
2. Consulta o **Crossref** (precisa de internet; só o DOI ou o título é enviado, nunca o PDF).
3. **Um PDF:** aparece uma tabela com o valor atual e o encontrado; marque o que quer aplicar.
4. **Sem DOI:** digite o DOI ou busque pelo título e escolha o trabalho certo na lista.
5. **Vários PDFs:** escolha entre **preencher só os campos vazios** ou **substituir** os dados.

### 12.2 Citar (ABNT e APA)

![](manual/imagens/citar-menu.png)
<p class="legenda">Figura 28. Menu Citar do painel D.</p>

Botão **Citar** no painel D, ou botão direito na biblioteca › **Citar**:

- **Copiar referência ABNT** (NBR 6023) ou **APA** (7ª edição), já formatada (itálico e negrito) para colar no Word. Com vários PDFs selecionados, a lista sai em ordem alfabética.
- **Copiar citação ABNT**, **ABNT (autor em maiúsculas)** ou **APA**, por exemplo (Silva, 2020) ou (SILVA, 2020).
- **Inserir referência** ou **citação** na nota.

### 12.3 Citação no título do callout

![](manual/imagens/config-callouts.png)
<p class="legenda">Figura 29. Configurações › Callouts.</p>

Quando o PDF tem autor cadastrado, os callouts saem como **"Citação (Silva, 2020, p. 6)"**. Em **Configurações › Callouts › Citação no título do callout** escolha o formato:

- **ABNT 2023** (Silva, 2020, p. 5);
- **ABNT antiga** (SILVA, 2020, p. 5);
- **APA**;
- **nenhuma**.

No título do callout, `{page}` marca o número da página e `{cite}` marca onde entra a citação. Na mesma aba ficam o tipo (`quote`, `figure`...) e a cor dos callouts de texto e de área.

---

## 13. Importar e exportar dados (RIS, CSV, BibTeX)

### 13.1 Importar .ris (Zotero, Mendeley, EndNote...)

Botão **RIS** no painel D.

- Lê título, autores, revista, ano, DOI, resumo e palavras-chave (que viram tags), além de tipo, volume, número, páginas, editora e URL.
- Os **PDFs anexos** (campos L1/L2, caminhos relativos, `file://`, `internal-pdf://`) são importados para a pasta virtual ativa e copiados, movidos ou mantidos no lugar, conforme Configurações › Exportar e importar.
- Referências **sem PDF** atualizam os PDFs já catalogados com o mesmo DOI ou título, preenchendo só os campos vazios.
- Uma barra de progresso acompanha arquivos grandes.

### 13.2 Importar CSV

Botão **CSV** no painel D. As colunas são reconhecidas em português ou inglês: Título/Title, Autor/Author, Revista/Journal, Ano/Year, DOI, Resumo/Abstract, Tags/Keywords, Arquivo/File.

### 13.3 Exportar

Botão ⇪ no painel D. Escolha **o que** exportar (PDF aberto, selecionados, lista atual ou todos) e **o formato**:

- **CSV** (abre no Excel);
- **RIS** (Zotero, Mendeley, EndNote);
- **BibTeX** `.bib` (LaTeX, JabRef, Zotero, Mendeley).

---

## 14. Busca no texto

![](manual/imagens/busca.png)
<p class="legenda">Figura 30. Busca por "memória de trabalho": resultados agrupados por PDF, com página e trecho.</p>

No painel A, clique em **No texto** ao lado do campo de pesquisa e digite. A busca procura dentro de **todos os PDFs** (inclusive o texto do OCR) e de **todas as notas**.

- Não diferencia maiúsculas nem acentos: "cognicao" acha "cognição".
- Palavras soltas acham também o começo da palavra ("cogni" acha "cognição" e "cognitivo").
- Use **"aspas"** para uma frase exata.
- Os resultados vêm agrupados por PDF, com o trecho e a página. Clicar num resultado abre o PDF naquela página, com as palavras marcadas em amarelo. Um resultado do tipo **Nota** abre a nota com a palavra selecionada.
- Na primeira vez, o índice é montado em segundo plano (o andamento aparece embaixo do campo). Depois ele se atualiza sozinho ao importar PDFs, salvar notas e terminar um OCR.

---

## 15. Mapa de ligações

Botão **Mapa** na barra de cima. Cada PDF é um ponto, ligado aos PDFs que a nota dele cita (callouts de outros PDFs, links para outras notas ou `[[nome da nota]]`) e aos grupos escolhidos em **Agrupar por**.

![](manual/imagens/mapa.png)
<p class="legenda">Figura 31. Mapa agrupado por tags. O PDF aberto aparece em vermelho.</p>

### 15.1 Usar o mapa

- **Clique** num ponto para abrir o PDF; **passe o mouse** para ver as ligações dele.
- **Roda do mouse** dá zoom.
- **Arraste** os pontos para arrumar; a posição fica guardada para cada tipo de agrupamento.
- **Reorganizar** recalcula a arrumação; **Centralizar** enquadra o mapa na janela.
- **Pasta** mostra só os PDFs de uma pasta virtual; **Mostrar PDFs sem ligações** inclui os PDFs soltos.
- **Cor do fundo** escolhe o tom do fundo; pontos e linhas se ajustam para fundos escuros.

### 15.2 Agrupar por

| Opção | Os PDFs ficam ligados a... |
|---|---|
| **Tags** | um ponto para cada tag |
| **Pastas virtuais** | um ponto para cada pasta |
| **Autores** | um ponto para cada autor |
| **Ano** | um ponto para cada ano |
| **Assunto (IA)** | assuntos descobertos pela IA (15.4) |
| **Só os links entre notas** | nenhum grupo; só as ligações entre as notas |

### 15.3 Legenda

A legenda acima do mapa explica as cores: **azul** = PDF, **vermelho** = PDF aberto agora, e uma cor para o grupo (laranja = tag, verde = pasta, roxo = autor, marrom = ano). **Linha cheia** = link entre notas; **tracejada** = PDF ligado ao grupo. **Ponto maior** = mais ligações.

### 15.4 Agrupar por assunto (IA)

Com **Agrupar por › Assunto (IA)**, o programa usa o modelo de embeddings (multilingual-e5-large, no Ollama) para tirar uma "impressão digital" de cada PDF (título, resumo, começo e meio do texto) e separa os PDFs em assuntos.

- Cada assunto ganha um **nome** com as palavras mais típicas dele e uma **cor**; os PDFs ficam na cor do seu assunto.
- O **número de assuntos** é escolhido automaticamente (o que separa melhor os PDFs), ou você escolhe de 2 a 15.
- A primeira vez demora mais; depois fica guardado. PDFs novos entram sozinhos no próximo cálculo. **Recalcular assuntos** separa tudo de novo.
- Precisa do Ollama aberto (seção 16).

---

## 16. Assistente de IA (Ollama)

Botão **IA** na barra de cima. O assistente resume e responde perguntas sobre o PDF aberto usando o **Ollama instalado no seu computador**. **O texto do PDF não sai da máquina.**

![](manual/imagens/ia.png)
<p class="legenda">Figura 32. Exemplo de pergunta ao assistente. As páginas citadas viram links para o PDF.</p>

### 16.1 Preparar (uma vez)

1. Instale o Ollama: <https://ollama.com>.
2. Baixe um modelo de conversa, por exemplo: `ollama pull gemma4:12b` (outros: qwen3.6, deepseek-r1, deepseek-v3).
3. Para perguntas por sentido e para o mapa por assunto, baixe também: `ollama pull multilingual-e5-large`.
4. Em **Configurações › IA**, clique em **Testar conexão e buscar modelos** e escolha o modelo e o modelo de embeddings.
5. Opcional: marque **Iniciar o Ollama junto com o pdf-explorer**. Se o Ollama estiver em outro lugar que não a pasta padrão, indique o caminho em **Programa do Ollama**. A barra de baixo avisa quando ele estiver pronto.

![](manual/imagens/config-ia.png)
<p class="legenda">Figura 33. Configurações › IA.</p>

### 16.2 Resumir

Escolha o tipo de resumo e clique em **Resumir**:

- Resumo geral;
- Principais ideias em tópicos;
- Fichamento;
- Metodologia e resultados;
- Conceitos-chave;
- Resumo curto (para o campo Resumo).

Em **Páginas**, escolha **Todas**, **Página atual** ou **Intervalo**. PDFs longos são lidos por partes e depois juntados.

### 16.3 Perguntar

Escreva a pergunta e tecle **Enter** (ou clique em **Perguntar**). A conversa continua, então dá para perguntar "e sobre isso?". Em PDFs longos, o assistente manda para o modelo só os trechos mais ligados à pergunta:

- **com** o multilingual-e5-large, os trechos são achados pelo **sentido** (na primeira pergunta de cada PDF ele prepara os trechos e guarda no banco);
- **sem** ele, a busca é por palavras-chave.

### 16.4 Usar a resposta

- As respostas indicam as páginas, por exemplo **(p. 12)**. Clique para abrir o PDF naquela página.
- **Inserir na nota** acrescenta a resposta no fim da nota, com os links das páginas.
- **Salvar no campo Resumo** grava o resumo nas informações do PDF (painel D).
- **Copiar** copia a resposta; **Limpar conversa** começa de novo; **Parar** interrompe.
- O modelo pode ser trocado direto na janela.
- Modelos que "pensam" (deepseek-r1, qwen3) funcionam: o raciocínio fica escondido e só a resposta aparece.

> **A IA pode errar.** Confira nas páginas citadas antes de usar o texto num trabalho.

### 16.5 Memória e contexto

- **Contexto** (Configurações › IA): 16 mil tokens é um bom começo para o gemma4:12b. Se sobrar memória de vídeo, 32 mil lê mais páginas de uma vez. Se der erro de memória, use 8 mil.
- Antes de cada tarefa, o assistente tira da memória os outros modelos que o Ollama deixou carregados. Se faltar memória, ele tenta de novo com metade do contexto (até 4 mil tokens) e guarda o que funcionou para aquele modelo.
- A janela mostra o andamento (parte que está lendo, tempo decorrido, quanto falta) e avisa quando o modelo ficou parte no processador, o que deixa tudo mais lento.

---

## 17. Backup e restauração

![](manual/imagens/menu-backup.png)
<p class="legenda">Figura 34. Menu Backup.</p>

### 17.1 Backup automático

Uma vez por dia (ou por semana), cerca de 20 segundos depois de abrir o programa, ele grava um `.zip` com:

- o banco (PDFs cadastrados, pastas virtuais, tags, anotações, OCR e configurações);
- a pasta **Notas** com as imagens;
- opcionalmente, os PDFs da pasta PDFS (o backup fica bem maior).

O backup roda em segundo plano, sem travar a janela. Os backups automáticos mais antigos são apagados sozinhos (padrão: guardar 10).

### 17.2 Menu Backup

- **Fazer backup agora:** backup manual. Os manuais **nunca são apagados** automaticamente.
- **Restaurar um backup...:** escolha o `.zip`. Antes de restaurar, o programa guarda o estado atual num backup **"antes-de-restaurar"** (dá para voltar atrás). Depois ele troca o banco, recoloca as notas do backup e abre de novo.
- **Abrir a pasta dos backups.**
- **Configurar backup...** abre Configurações › Backup.

![](manual/imagens/config-backup.png)
<p class="legenda">Figura 35. Configurações › Backup.</p>

**Dica:** para ter uma cópia fora do pendrive, escolha em **Pasta dos backups** uma pasta do computador ou do OneDrive/Google Drive. A janela **Sobre** mostra a data do último backup.

---

## 18. Configurações

Botão ⚙ **Configurações** (Ctrl+,). As mudanças valem ao clicar em **OK**.

![](manual/imagens/config-geral.png)
<p class="legenda">Figura 36. Configurações › Geral.</p>

| Aba | O que tem |
|---|---|
| **Geral** | interface clara ou escura; ao importar PDFs (perguntar, manter, copiar, mover); adicionar o PDF aberto à pasta ativa; zoom inicial; ao abrir o programa (últimos PDFs ou em branco) |
| **Notas** | fonte e tamanhos (texto, H1–H3); converter imagens externas para .jpg |
| **Callouts** | tipo, título e cor dos callouts de texto e de área; citação no título (ABNT 2023, ABNT antiga, APA, nenhuma) |
| **Anotações** | categorias e cores; espessura do desenho; transparência do destaque |
| **Modelos de nota** | editar, criar e escolher o modelo padrão (Livre, Fichamento, Resenha...) |
| **Exportar e importar** | papel, orientação e margens (padrão ABNT); incluir dados do PDF no início; PDFs anexos ao importar .ris/.csv; idiomas do OCR |
| **Backup** | frequência, pasta, quantos guardar, incluir PDFs |
| **IA** | endereço do Ollama (`http://127.0.0.1:11434`), modelo, modelo de embeddings, contexto, testar conexão, iniciar o Ollama junto, programa do Ollama |

![](manual/imagens/config-anotacoes.png)
<p class="legenda">Figura 37. Configurações › Anotações: clique na cor para trocar; Adicionar categoria cria uma nova.</p>

![](manual/imagens/config-exportar.png)
<p class="legenda">Figura 38. Configurações › Exportar e importar.</p>

---

## 19. Atalhos de teclado

| Atalho | Ação |
|---|---|
| Ctrl+Tab | próxima aba de PDF |
| Ctrl+Shift+Tab | aba anterior |
| Ctrl+W | fechar a aba (PDF e nota) |
| Ctrl+Shift+S | salvar workspace |
| Ctrl+, | abrir Configurações |
| Ctrl + roda do mouse | zoom no leitor |
| F5 | ler em voz alta / pausar / continuar |
| Shift+F5 | parar a leitura em voz alta |
| Duplo clique (ferramenta de texto) | selecionar uma palavra |
| Ctrl+V na nota | colar imagem |
| Ctrl + clique (modo código) | seguir o link do callout até o PDF |
| Enter (campo de tags) | adicionar tag |
| Enter (assistente de IA) | enviar a pergunta |

---

## 20. Dúvidas frequentes e solução de problemas

**Um PDF não abre em outro computador.**
Ele foi catalogado no local original. Remova e importe de novo escolhendo **copiar** para a pasta PDFS.

**O texto de um PDF escaneado não seleciona.**
Rode o **OCR** (seção 7).

**O clique no link do callout não abre o PDF.**
No modo código, use **Ctrl + clique**. Notas criadas antes da versão com links não têm esses links.

**A busca no texto não acha um PDF novo.**
Espere o índice terminar (o andamento aparece embaixo do campo de pesquisa).

**A IA diz que não consegue conectar.**
Abra o Ollama, ou marque **Iniciar o Ollama junto** em Configurações › IA. Se o modelo não estiver instalado, a mensagem mostra o comando, por exemplo `ollama pull gemma4:12b`.

**A IA está muito lenta ou dá erro de memória.**
Diminua o contexto para 8 mil tokens, ou use um modelo menor. O aviso "parte no processador" indica falta de memória de vídeo.

**A leitura em voz alta não fala ou a voz em português não aparece.**
Para as vozes Piper, confira se os dois arquivos da voz (`.onnx` e `.onnx.json`) estão na pasta `Vozes`. Para as vozes do Windows, instale a voz em Configurações do Windows › Hora e idioma › Fala › Adicionar vozes › Português (Brasil) e abra o programa de novo. O menu **Voz** lista as vozes do Windows em dois grupos (modernas e SAPI); procure nos dois.

**O ícone antigo continua aparecendo no atalho.**
É o cache de ícones do Windows; some depois de reiniciar o computador.

**Apaguei algo por engano.**
Use **Backup › Restaurar um backup...** e escolha um backup anterior. O estado atual fica guardado como "antes-de-restaurar".

**Como saber qual versão eu tenho?**
Clique em **Sobre**, ou veja o título da janela, ou abra as Propriedades do `Pdf explorer.exe` › Detalhes.

---

## 21. Gerar o programa a partir do código

Para quem baixa o código-fonte do GitHub:

1. Instale o Python 3.11 ou mais novo (<https://www.python.org/downloads/>), marcando **Add python.exe to PATH**.
2. Dê dois cliques em `build.bat`. Na primeira vez ele baixa as dependências e a voz Faber (alguns minutos).
3. O programa fica em `dist\Pdf explorer\`. Copie essa pasta inteira para o pendrive.

Para testar sem gerar o `.exe`, rode `executar-dev.bat` (depois de rodar o `build.bat` uma vez). Nesse modo, os dados ficam em `runtime\`.

O número da versão fica num só lugar, `src/pdfexplorer/__init__.py`. Dali ele vai para a janela Sobre, para o título da janela, para os backups e para as Propriedades do `.exe`.

---

## 22. Versão, direitos autorais e licença

![](manual/imagens/sobre.png)
<p class="legenda">Figura 39. Janela Sobre, com a versão e os direitos autorais.</p>

**pdf-explorer, versão 0.5.0.**
Direitos autorais © 2026 Prof. Dr Márcio Andrei Guimarães.
Planejado por Prof. Dr Márcio Andrei Guimarães, com desenvolvimento assistido pelo Claude Code.

A versão e o aviso de direitos autorais aparecem:

- na janela **Sobre** (botão ? na barra de cima), com a pasta do programa e a data do último backup;
- no **título da janela** ("pdf-explorer 0.5.0 — Prof. Dr Márcio Andrei Guimarães");
- nas **Propriedades** do `Pdf explorer.exe` no Windows (aba **Detalhes**: versão do produto, versão do arquivo e direitos autorais);
- no arquivo `backup.json` dentro de cada backup (.zip);
- neste manual e no `README.md`.

### Licença

O pdf-explorer é software livre: você pode usar, copiar, estudar, modificar e redistribuir o programa nos termos da **GNU Affero General Public License, versão 3** (AGPL-3.0), publicada pela Free Software Foundation. Quem distribuir o programa, modificado ou não, deve manter este aviso de direitos autorais, oferecer o código-fonte e usar a mesma licença. O programa é distribuído na esperança de ser útil, mas **sem nenhuma garantia**. O texto completo está no arquivo `LICENSE`.

### Componentes de terceiros

| Componente | Licença |
|---|---|
| PyMuPDF / MuPDF | AGPL-3.0 |
| PySide6 (Qt for Python) | LGPL-3.0 |
| python-docx | MIT |
| Vditor (editor visual da nota) | MIT |
| highlight.js (dentro do Vditor) | BSD-3-Clause |
| tessdata do Tesseract (OCR) | Apache-2.0 |
| Piper (piper-tts, com espeak-ng) | GPL-3.0 |
| ONNX Runtime | MIT |
| NumPy | BSD-3-Clause |
| Voz pt_BR-faber-medium (Piper Voices) | ver o cartão da voz (MODEL_CARD) em huggingface.co/rhasspy/piper-voices |

Os nomes de outros programas citados (Windows, Word, Zotero, Mendeley, EndNote, Obsidian, Ollama e outros) pertencem aos seus donos e aparecem aqui só para explicar a compatibilidade.

<p class="legenda">As capturas de tela deste manual usam uma biblioteca de exemplo, com artigos e autores fictícios.</p>
