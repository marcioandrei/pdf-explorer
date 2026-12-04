# Manual de uso do pdf-explorer

**Versão 0.4.0** · Planejamento: Prof. Dr. Márcio Andrei Guimarães  
Código e downloads: <https://github.com/marcioandrei/pdf-explorer> · Licença AGPL-3.0

O pdf-explorer é um gerenciador de PDFs acadêmicos portátil para Windows, que roda direto de um pendrive. Ele junta, num só programa, uma biblioteca de PDFs com pastas virtuais e tags (como no Zotero), um leitor com anotações e um caderno de notas em Markdown ligado ao PDF (como no plugin PDF++ do Obsidian). Ele também faz OCR, cita em ABNT e APA, mostra um mapa de ligações entre os textos e conversa sobre o PDF com uma IA que roda no seu próprio computador.

---

## Sumário

1. [Primeiros passos](#1-primeiros-passos)
2. [A janela e os quatro painéis](#2-a-janela-e-os-quatro-painéis)
3. [Painel A: Biblioteca](#3-painel-a-biblioteca)
4. [Painel B: Leitor de PDF](#4-painel-b-leitor-de-pdf)
5. [Anotações no PDF](#5-anotações-no-pdf)
6. [OCR de PDFs escaneados](#6-ocr-de-pdfs-escaneados)
7. [Painel C: Nota](#7-painel-c-nota)
8. [Modelos de nota: Fichamento e Resenha](#8-modelos-de-nota-fichamento-e-resenha)
9. [Exportar a nota (.pdf, .docx, .txt)](#9-exportar-a-nota-pdf-docx-txt)
10. [Painel D: Informações do PDF](#10-painel-d-informações-do-pdf)
11. [DOI, citações e referências](#11-doi-citações-e-referências)
12. [Importar e exportar dados (RIS, CSV, BibTeX)](#12-importar-e-exportar-dados-ris-csv-bibtex)
13. [Busca no texto](#13-busca-no-texto)
14. [Mapa de ligações](#14-mapa-de-ligações)
15. [Assistente de IA (Ollama)](#15-assistente-de-ia-ollama)
16. [Backup e restauração](#16-backup-e-restauração)
17. [Configurações](#17-configurações)
18. [Atalhos de teclado](#18-atalhos-de-teclado)
19. [Dúvidas frequentes e solução de problemas](#19-dúvidas-frequentes-e-solução-de-problemas)
20. [Gerar o programa a partir do código](#20-gerar-o-programa-a-partir-do-código)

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
└── Vozes\         vozes Piper da leitura em voz alta (.onnx + .onnx.json)
```

### 1.2 Levar no pendrive

Copie a pasta `Pdf explorer` inteira. Os caminhos dos arquivos que ficam dentro dela são gravados de forma relativa, então tudo continua funcionando quando a letra do pendrive muda de um computador para outro.

> **Atenção:** um PDF catalogado com a opção "manter no local original" só abre no computador onde ele está. Para levar o PDF junto, escolha **copiar** ou **mover** para a pasta `PDFS` ao importar.

### 1.3 Seu primeiro PDF, em 5 passos

1. Arraste um PDF do Windows Explorer para o painel A (à esquerda). Escolha **copiar** para a pasta PDFS.
2. Dê dois cliques no PDF na lista. Ele abre no painel B (leitor) e a nota dele aparece no painel C.
3. No painel D (direita), clique em **DOI** para preencher título, autores, revista e ano pela internet.
4. No leitor, selecione um trecho com a ferramenta de texto. Ele vai para a nota como um callout com link para a página.
5. Clique em **Citar** no painel D para copiar a referência em ABNT ou APA.

---

## 2. A janela e os quatro painéis

A janela tem uma barra de ferramentas no topo e quatro painéis:

| Painel | Posição padrão | Função |
|---|---|---|
| **A · Biblioteca** | esquerda | pastas virtuais, lista de PDFs, pesquisa |
| **B · Leitor** | centro, em cima | o PDF, com abas, zoom e anotações |
| **C · Nota** | centro, embaixo | a nota Markdown do PDF aberto |
| **D · Informações** | direita | metadados, tags, DOI, citações, importar/exportar |

O título da janela mostra "pdf-explorer — Prof. Dr Márcio Andrei Guimarães".

### 2.1 Arrumar os painéis

- **Redimensionar:** arraste a divisa entre dois painéis.
- **Mudar de lugar:** arraste a barra de título do painel para outra borda da janela.
- **Destacar:** os painéis B e C podem virar janelas soltas, por exemplo para ficar num segundo monitor (menu **Workspace › Destacar painel B / C**; **Recolocar painéis destacados** traz de volta).
- **Recolher:** os botões à esquerda da barra de cima escondem e mostram os painéis A e D, dando mais espaço para a leitura.

### 2.2 Workspace (layouts)

O menu **Workspace** guarda a arrumação da janela:

- **Salvar workspace** (Ctrl+Shift+S) grava a posição e o tamanho de todos os painéis.
- **Restaurar workspace salvo** volta ao layout gravado.
- **Layout padrão** volta à arrumação original.
- O mesmo menu tem caixas para mostrar ou esconder cada painel.

### 2.3 Barra de cima

| Botão | O que faz |
|---|---|
| Recolher A / D | esconde ou mostra os painéis laterais |
| **Workspace** | layouts (veja acima) |
| **Mapa** | abre o mapa de ligações entre PDFs (seção 14) |
| **IA** | abre o assistente de IA (seção 15) |
| **Backup** | fazer, restaurar e configurar backups (seção 16) |
| **Configurações** (⚙, Ctrl+,) | todas as preferências (seção 17) |
| **Sobre** (?) | versão, créditos, pasta do programa, data do último backup |

### 2.4 Tema

Em **Configurações › Geral** escolha o tema **claro** ou **escuro** (cinza). Em qualquer tema, a página do PDF e a nota ficam sempre com fundo branco, para facilitar a leitura.

### 2.5 Ao abrir o programa

Em **Configurações › Geral** escolha entre **reabrir os PDFs que estavam abertos** ou **abrir em branco**. Ao reabrir, só o PDF da aba ativa é carregado de imediato; os outros carregam quando você clica na aba, o que deixa a abertura rápida.

---

## 3. Painel A: Biblioteca

### 3.1 Pastas virtuais

As pastas virtuais organizam a biblioteca sem mexer nos arquivos do disco. Um mesmo PDF pode estar em várias pastas ao mesmo tempo.

- No topo ficam **Todos os PDFs** e **Sem pasta**; abaixo, suas pastas em ordem alfabética, cada uma com a quantidade de PDFs e uma cor.
- **Criar:** botão 📁 **Nova pasta virtual**, ou botão direito na área das pastas.
- **Renomear:** duplo clique na pasta, ou botão direito › **Renomear**.
- **Cor:** botão direito › **Cor da pasta...**
- **Excluir:** botão direito › **Excluir pasta**, ou o botão ✕ para as pastas selecionadas. **Os PDFs não são apagados**, só saem da pasta.

### 3.2 Adicionar PDFs

Há várias formas:

- **Arrastar** PDFs ou pastas inteiras do Windows Explorer para a lista ou para uma pasta virtual.
- Botão **Adicionar PDFs** › **Adicionar PDFs avulsos...** ou **Adicionar PDFs de uma pasta do PC...**
- Botão direito numa pasta virtual › as mesmas opções (os PDFs já entram naquela pasta).
- 🔍 **Procurar PDFs no PC:** na primeira vez varre todas as unidades do computador (ignorando as pastas do Windows e de Programas); nas próximas, mostra só os PDFs novos.
- **Abrir PDF** (📂) no leitor. Se a opção estiver ligada em Configurações, o PDF aberto também entra na pasta virtual ativa.

Ao importar, o programa pergunta o que fazer com o arquivo:

| Opção | Resultado |
|---|---|
| **Manter no local** | o PDF fica onde está; só é catalogado |
| **Copiar** para PDFS | uma cópia vai para a pasta `PDFS` do programa (bom para pendrive) |
| **Mover** para PDFS | o arquivo sai do lugar original e vai para `PDFS` |

Marque **lembrar a escolha** para não ser perguntado de novo (muda em Configurações › Geral).

**Duplicatas** são detectadas pelo conteúdo do arquivo, mesmo que o nome seja diferente.

### 3.3 Organizar PDFs (mover e copiar entre pastas)

- **Copiar para uma pasta:** arraste o PDF da lista para a pasta virtual, ou botão direito › **Adicionar à pasta**.
- **Mover para outra pasta:** botão direito › **Mover para outra pasta** (tira da pasta atual e põe na escolhida).
- **Remover da pasta:** botão direito › **Remover da pasta** (o PDF continua na biblioteca).
- **Remover do explorador:** botão 🗑 ou botão direito › **Remover do explorador...** Pede confirmação.
- **Mostrar no Explorador de Arquivos:** abre a pasta do Windows onde o PDF está.
- **Buscar dados pelo DOI:** funciona com um ou vários PDFs selecionados (seção 11).
- **Citar:** copia a referência de um ou vários PDFs (seção 11).

### 3.4 Pesquisar

O campo de pesquisa filtra a lista por **título, autor, revista, ano, nome do arquivo e tags**. Clicar numa tag no painel D também filtra a biblioteca por ela.

Para procurar **dentro do texto** dos PDFs e das notas, use o botão **No texto** ao lado do campo (seção 13).

---

## 4. Painel B: Leitor de PDF

### 4.1 Ler e navegar

- Rolagem contínua entre as páginas; indicação "página X de N".
- ▲ / ▼ vão para a página anterior e a próxima; digite o número para pular.
- **Zoom:** botões − e +, controle deslizante, campo de porcentagem, **Ctrl + roda do mouse**, **largura da página** e **página inteira**. O zoom inicial é escolhido em Configurações.
- ☰ abre a barra lateral com três abas: **Miniaturas**, **Sumário** (o índice do PDF, quando ele tem) e **Anotações**.
- As páginas são desenhadas em segundo plano, então a janela não trava com PDFs escaneados grandes.
- **Nada é gravado dentro do PDF.** Anotações, OCR e notas ficam no banco do programa e na pasta Notas.

### 4.2 Abas

Cada PDF aberto ganha uma aba no alto do leitor, e a nota do painel C acompanha a aba ativa.

- Cada aba lembra a página e o zoom.
- **Ctrl+Tab** / **Ctrl+Shift+Tab** trocam de aba; **Ctrl+W** fecha a aba atual.
- Botão direito numa aba: **Fechar aba**, **Fechar as outras abas**, **Fechar todas as abas**.
- Até 15 abas ficam abertas; passando disso, fecha a usada há mais tempo.

### 4.3 Fechar o PDF

O botão com o ícone de **porta com seta** (Fechar PDF) salva e fecha o PDF e a nota dele.

### 4.4 Ferramentas de captura (texto e área)

- **Selecionar texto (Ɪ):** a seleção funciona letra por letra, como num editor de texto; duplo clique seleciona uma palavra. Ao soltar o mouse, o texto é copiado e inserido na nota como **callout**, com link para o trecho. Dá para arrastar de uma página para a seguinte: a tela rola sozinha ao chegar na borda.
- **Selecionar área (⬚):** recorta um retângulo da página (uma figura, uma tabela, uma fórmula), salva como `.jpg` em `Notas\Anexos` e insere a imagem na nota, também com link.

Essas duas ferramentas aparecem tanto na barra do leitor (Copiar texto / Copiar área para a nota) quanto na barra da nota.

### 4.5 Extrair imagens

O botão 🖼 **Extrair imagens do PDF** salva todas as imagens do PDF numa pasta que você escolhe, com nomes como `nome-do-pdf_p003_01.jpg`.

### 4.6 Ler em voz alta

O programa lê o PDF em voz alta **sem internet**, com as vozes neurais **Piper** (mais naturais, já incluídas) ou com as vozes instaladas no Windows. A frase que está sendo lida fica destacada em verde (e a palavra em amarelo, quando a voz informa a palavra), e a página rola sozinha acompanhando a leitura.

- 🔊 **Ler em voz alta** (ou **F5**): lê a partir do começo da página atual e segue pelas páginas seguintes. Se houver texto selecionado, lê só a seleção.
- **❚❚ / ▶** (ou **F5** de novo): pausa e continua.
- **■** (ou **Shift+F5**): para a leitura.
- **Botão direito na página › Ler em voz alta a partir daqui**: começa na frase onde você clicou.
- **Botão direito num destaque ou sublinhado › Ler em voz alta**: lê só aquele trecho.
- A setinha ao lado do 🔊 abre o menu com **Ler só a página atual**, **Voz** e **Velocidade**. O menu **Voz** mostra as vozes Piper e as do Windows juntas; a escolha fica guardada.

**Vozes Piper.** A voz padrão é a **Faber** (Piper, português do Brasil), que fica na pasta `Vozes`. Ela soa mais natural que as vozes do Windows; com ela, o destaque da palavra é uma estimativa (acompanha o tempo da fala). **Baixar mais vozes.** No menu da setinha ao lado do 🔊, escolha **Baixar mais vozes (Piper, vários idiomas)...** (também está no fim do menu **Voz**). A janela mostra o catálogo oficial de vozes Piper, com dezenas de idiomas:

1. Escolha o **idioma** (o português do Brasil vem selecionado).
2. Escolha a voz na lista. A coluna **Qualidade** vai de muito baixa a alta; a média costuma ser o melhor equilíbrio entre naturalidade e tamanho (cerca de 60 MB). A coluna **Situação** mostra as vozes já instaladas.
3. Clique em **Baixar** (ou dê dois cliques). A barra mostra o progresso; **Cancelar download** interrompe.
4. A voz aparece na hora no menu **Voz**, sem precisar reabrir o programa.

**Remover** apaga a voz escolhida da pasta `Vozes`. **Abrir a pasta Vozes** mostra a pasta no Windows. Só esta janela usa a internet; a leitura continua offline. Também dá para copiar vozes baixadas à mão (os arquivos `.onnx` e `.onnx.json`, de <https://huggingface.co/rhasspy/piper-voices>) para a pasta `Vozes`.

Para ler um PDF em outro idioma, escolha uma voz daquele idioma no menu **Voz**.

**Vozes do Windows.** A Maria (português do Brasil) costuma vir com o Windows. Para instalar ou conferir: Configurações do Windows › Hora e idioma › Fala › Vozes › **Adicionar vozes** › Português (Brasil). Depois feche e abra o pdf-explorer.

PDFs escaneados precisam de **OCR** antes (seção 6): a leitura usa o texto reconhecido. Páginas sem texto são puladas.

---

## 5. Anotações no PDF

A segunda barra do leitor tem as ferramentas de anotação:

| Ferramenta | Uso |
|---|---|
| **Navegar** | modo normal: rolar, clicar em links e em notas adesivas |
| **Destacar** | marca-texto sobre o trecho selecionado |
| **Sublinhar** | sublinha o trecho selecionado |
| **Marcar área** | retângulo colorido sobre uma região |
| **Desenhar** | traço livre com o mouse |
| **Nota adesiva** | clique na página para colar um bilhete |

Destacar e sublinhar também funcionam de uma página para a outra.

### 5.1 Categorias e cores

A cor de cada anotação vem da **Categoria** escolhida na caixa da barra (por exemplo: Importante, Conceito, Método, Dúvida, Citar). Escolha a categoria antes de anotar. As categorias, suas cores, a espessura do desenho e a transparência do destaque são editadas em **Configurações › Anotações**.

### 5.2 Menu de uma anotação

Botão direito numa anotação:

- **Enviar para a nota** (com link para o trecho);
- **Copiar texto**;
- **Editar comentário...** (ou **Editar nota adesiva...**);
- **Categoria** (trocar a categoria e a cor);
- **Excluir anotação**.

**Notas adesivas:** passe o mouse por cima para ler; no modo Navegar, clique para editar.

### 5.3 Lista de anotações

Na barra lateral (☰) › aba **Anotações** aparecem todas as anotações do PDF, com filtro por categoria. Clique numa delas para ir até o trecho.

### 5.4 Enviar todas as anotações para a nota

Na aba Anotações, o botão **Enviar para a nota** coloca na nota todas as anotações do PDF (ou só as da categoria escolhida no filtro), **agrupadas por página** ou **agrupadas por categoria**. Cada uma entra como callout com link para o trecho, com o texto marcado, o comentário e, nas áreas marcadas, a imagem da área. Cada categoria vira um tipo de callout com a cor dela.

---

## 6. OCR de PDFs escaneados

PDFs digitalizados (fotos de páginas) não têm texto selecionável. O botão **OCR** no leitor reconhece o texto usando o Tesseract embutido, **100% offline**.

1. Clique em **OCR**.
2. Escolha as páginas: **só as páginas sem texto** (recomendado), **só a página atual** ou **todas**.
3. Escolha o idioma (`por+eng` vem pronto) e a resolução.
4. Acompanhe a barra de progresso. O botão ■ **Parar o OCR** interrompe.

O texto reconhecido fica no banco do programa; **o PDF não é alterado**. Depois disso, dá para selecionar, copiar para a nota, destacar, sublinhar e procurar o texto dessas páginas.

**Outros idiomas:** baixe o arquivo `.traineddata` do idioma em github.com/tesseract-ocr/tessdata_fast e copie para a pasta `OCR\tessdata`. Depois escreva o código do idioma em Configurações › Exportar e importar (por exemplo `por+eng+spa`).

---

## 7. Painel C: Nota

Cada PDF tem **uma nota Markdown** (`.md`) na pasta `Notas`. A nota é salva automaticamente enquanto você escreve.

### 7.1 Dois modos de edição

| Modo | Botão | Para quê |
|---|---|---|
| **Código** | M↓ | edita o Markdown puro |
| **Visual** | 👁 | edita já formatado, no estilo Obsidian/Typora |

No modo **visual** você escreve e vê ao mesmo tempo os callouts coloridos, imagens, tabelas, listas de tarefas, fórmulas e diagramas Mermaid. O editor (Vditor) funciona sem internet.

### 7.2 O que a nota já traz

- **Cabeçalho (frontmatter)** com Título, Autor, Revista e Ano, atualizado automaticamente quando você muda os dados no painel D.
- **Data e hora** a cada vez que o PDF é aberto, logo depois da última anotação. Se a sessão anterior ficou vazia, o horário é atualizado em vez de repetido.

### 7.3 Inserir conteúdo

- **Texto do PDF:** ferramenta Selecionar texto (Ɪ). Vira callout com o título "Citação (Silva, 2020, p. 6)" e link para o trecho.
- **Recorte do PDF:** ferramenta Selecionar área (⬚). Vira imagem `.jpg`.
- 🖼 **Inserir imagem externa:** a imagem é convertida para `.jpg` e renomeada (`nome-da-nota_001.jpg`, `_002`...) em `Notas\Anexos`.
- **Colar imagem** (Ctrl+V) ou **arrastar** imagens para a nota também salva em `Notas\Anexos`.
- 🔗 **Inserir link** para um site, vídeo ou áudio.
- ⤓ **Inserir quebra de página** (`<break>`), usada ao exportar.
- **Modelo:** insere um modelo de nota (seção 8).
- **Citar › Inserir referência / citação na nota** (painel D, seção 11).
- **Resposta da IA** (seção 15).

### 7.4 Links que voltam ao PDF (como no PDF++)

Todo texto ou área enviado para a nota ganha um título com link, por exemplo `[Citação (p. 3)](pdfexplorer://...)`.

- No **modo visual**, um **clique simples** no link abre o PDF, vai até a página e **pisca o trecho em laranja**.
- No **modo código**, use **Ctrl + clique**.
- Links para sites e vídeos abrem no navegador.
- Links para outras notas (`[[nome da nota]]`) e callouts vindos de outros PDFs aparecem no Mapa de ligações.

### 7.5 Aparência da nota

Em **Configurações › Notas** escolha a fonte e os tamanhos (texto, H1, H2, H3). Em **Configurações › Callouts** escolha a cor de cada tipo de callout e o formato do título (seção 11.3).

---

## 8. Modelos de nota: Fichamento e Resenha

Três modelos já vêm prontos: **Livre**, **Fichamento** e **Resenha**.

- **Nota nova:** o modelo escolhido em Configurações › Modelos de nota é usado quando um PDF ganha sua primeira nota.
- **Nota que já existe:** o botão **Modelo** na barra da nota insere o modelo no fim.

Em **Configurações › Modelos de nota** dá para editar os modelos, criar novos e escolher o padrão. Estes campos são trocados pelos dados do PDF:

| Campo | Vira |
|---|---|
| `{referencia}` | referência completa (ABNT ou APA) |
| `{citacao}` | citação curta, ex.: (Silva, 2020) |
| `{titulo}` | título do PDF |
| `{autores}` | autores |
| `{ano}` | ano |
| `{data}` | data de hoje |

---

## 9. Exportar a nota (.pdf, .docx, .txt)

Botão ⇪ **Exportar nota** na barra da nota:

- **.pdf:** sai igual ao modo visual, com callouts coloridos, imagens, tabelas, fórmulas e diagramas Mermaid desenhados.
- **.docx (Word):** títulos, listas, negrito e itálico, callouts sombreados, imagens e tabelas. Diagramas Mermaid vão como código.
- **.txt:** texto puro.

Em **Configurações › Exportar e importar** escolha o papel (A4, Carta, Ofício), a orientação e as margens. O padrão segue a **ABNT: 3 cm em cima e à esquerda, 2 cm embaixo e à direita**. Marque **Incluir título, autor, revista e ano no início** para abrir o documento com os dados do PDF. Uma linha `<break>` na nota vira quebra de página.

---

## 10. Painel D: Informações do PDF

### 10.1 Dados bibliográficos

Clique num campo para editar: **título, autor(es), revista, ano, DOI, resumo, tipo** (artigo, livro, capítulo...), **volume, número, páginas, editora e URL**. As mudanças vão para o cabeçalho da nota.

### 10.2 Tags

- Digite a tag e tecle **Enter**. Várias de uma vez: separe por vírgula.
- Clique no ✕ de uma tag para tirá-la do PDF.
- Clique no nome da tag para filtrar a biblioteca por ela.

### 10.3 Dados do arquivo

Local do arquivo, número de páginas, tamanho, datas, pastas virtuais e caminho da nota.

### 10.4 Botões do painel

| Botão | Função |
|---|---|
| ⇪ | exportar dados (CSV, RIS ou BibTeX) |
| **CSV** | importar dados de um CSV |
| **RIS** | importar um .ris com os PDFs anexos |
| **DOI** | buscar os dados na internet pelo DOI (Crossref) |
| **Citar** | copiar referência ou citação, ou inserir na nota |

---

## 11. DOI, citações e referências

### 11.1 Buscar dados pelo DOI

Botão **DOI** no painel D, ou botão direito na biblioteca › **Buscar dados pelo DOI**.

1. O programa procura o DOI no cadastro ou nas primeiras páginas do PDF.
2. Consulta o **Crossref** (precisa de internet; só o DOI ou o título é enviado, nunca o PDF).
3. **Um PDF:** aparece uma tabela com o valor atual e o encontrado; marque o que quer aplicar.
4. **Sem DOI:** digite o DOI ou busque pelo título e escolha o trabalho certo na lista.
5. **Vários PDFs:** escolha entre **preencher só os campos vazios** ou **substituir** os dados.

### 11.2 Citar (ABNT e APA)

Botão **Citar** no painel D, ou botão direito na biblioteca:

- **Copiar a referência completa** em **ABNT (NBR 6023)** ou **APA 7**, já formatada (itálico/negrito) para colar no Word. Com vários PDFs selecionados, a lista sai em ordem alfabética.
- **Copiar a citação curta**, por exemplo (Silva, 2020).
- **Inserir a referência no fim da nota**.

### 11.3 Citação no título do callout

Quando o PDF tem autor cadastrado, os callouts saem como **"Citação (Silva, 2020, p. 6)"**. Em **Configurações › Callouts** escolha o formato:

- **ABNT 2023** (Silva, 2020)
- **ABNT antiga** (SILVA, 2020)
- **APA**
- **nenhuma**

No título do callout, `{page}` marca o número da página e `{cite}` marca onde entra a citação.

---

## 12. Importar e exportar dados (RIS, CSV, BibTeX)

### 12.1 Importar .ris (Zotero, Mendeley, EndNote...)

Botão **RIS** no painel D.

- Lê título, autores, revista, ano, DOI, resumo e palavras-chave (que viram tags), além dos novos campos (tipo, volume, número, páginas, editora, URL).
- Os **PDFs anexos** (campos L1/L2, caminhos relativos, `file://`, `internal-pdf://`) são importados para a pasta virtual ativa e copiados, movidos ou mantidos no lugar, conforme as Configurações.
- Referências **sem PDF** atualizam os PDFs já catalogados com o mesmo DOI ou título, preenchendo só os campos vazios.
- Uma barra de progresso acompanha arquivos grandes.

### 12.2 Importar CSV

Botão **CSV** no painel D. As colunas são reconhecidas em português ou inglês: Título/Title, Autor/Author, Revista/Journal, Ano/Year, DOI, Resumo/Abstract, Tags/Keywords, Arquivo/File.

### 12.3 Exportar

Botão ⇪ no painel D. Escolha **o que** exportar (PDF aberto, selecionados, lista atual ou todos) e **o formato**:

- **CSV** (abre no Excel);
- **RIS** (Zotero, Mendeley, EndNote);
- **BibTeX** `.bib` (LaTeX, JabRef, Zotero, Mendeley).

---

## 13. Busca no texto

No painel A, clique em **No texto** ao lado do campo de pesquisa. A busca procura dentro de **todos os PDFs** (inclusive o texto do OCR) e de **todas as notas**.

- Não diferencia maiúsculas nem acentos: "cognicao" acha "cognição".
- Palavras soltas acham também o começo da palavra ("cogni" acha "cognição", "cognitivo").
- Use **"aspas"** para uma frase exata.
- Os resultados vêm agrupados por PDF, com o trecho e a página. Clicar num resultado abre o PDF naquela página, com as palavras marcadas em amarelo. Um resultado do tipo **Nota** abre a nota com a palavra selecionada.
- Na primeira vez, o índice é montado em segundo plano (o andamento aparece embaixo do campo). Depois ele se atualiza sozinho ao importar PDFs, salvar notas e terminar um OCR.

---

## 14. Mapa de ligações

Botão **Mapa** na barra de cima. Cada PDF é um ponto, ligado aos PDFs que a nota dele cita (callouts de outros PDFs, links para outras notas ou `[[nome da nota]]`).

### 14.1 Usar o mapa

- **Clique** num ponto para abrir o PDF.
- **Roda do mouse** dá zoom.
- **Arraste** os pontos para arrumar; a posição fica guardada para cada tipo de agrupamento.
- **Reorganizar** recalcula a arrumação; **Centralizar** enquadra o mapa na janela.
- **Cor do fundo** escolhe o tom do fundo; pontos e linhas se ajustam para fundos escuros.
- O mapa abre já organizado, sem animação.

### 14.2 Agrupar por

| Opção | Os PDFs ficam ligados a... |
|---|---|
| **Tags** | um ponto para cada tag |
| **Pastas** | um ponto para cada pasta virtual |
| **Autores** | um ponto para cada autor |
| **Ano** | um ponto para cada ano |
| **Links** | só os links entre notas |
| **Assunto (IA)** | assuntos descobertos pela IA (14.4) |

### 14.3 Legenda

A legenda acima do mapa explica as cores: **azul** = PDF, **vermelho** = PDF aberto agora, **laranja** = tag, **verde** = pasta, **roxo** = autor, **marrom** = ano. **Linha cheia** = link entre notas; **tracejada** = PDF ligado ao grupo. **Ponto maior** = mais ligações.

### 14.4 Agrupar por assunto (IA)

Com **Agrupar por › Assunto (IA)**, o programa usa o modelo de embeddings (multilingual-e5-large, no Ollama) para tirar uma "impressão digital" de cada PDF (título, resumo, começo e meio do texto) e separa os PDFs em assuntos.

- Cada assunto ganha um **nome** com as palavras mais típicas dele e uma **cor**; os PDFs ficam na cor do seu assunto.
- O **número de assuntos** é escolhido automaticamente (o que separa melhor os PDFs), ou você escolhe de 2 a 15.
- A primeira vez demora mais; depois fica guardado. PDFs novos entram sozinhos no próximo cálculo. **Recalcular assuntos** separa tudo de novo.
- Precisa do Ollama aberto (seção 15).

---

## 15. Assistente de IA (Ollama)

Botão **IA** na barra de cima. O assistente resume e responde perguntas sobre o PDF aberto usando o **Ollama instalado no seu computador**. **O texto do PDF não sai da máquina.**

### 15.1 Preparar (uma vez)

1. Instale o Ollama: <https://ollama.com>.
2. Baixe um modelo de conversa, por exemplo: `ollama pull gemma4:12b` (outros: qwen3.6, deepseek-r1, deepseek-v3).
3. Para perguntas por sentido e para o mapa por assunto, baixe também: `ollama pull multilingual-e5-large`.
4. Em **Configurações › IA**, clique em **Testar conexão e buscar modelos** e escolha o modelo e o modelo de embeddings.
5. Opcional: marque **Iniciar o Ollama junto com o pdf-explorer**. Se o Ollama estiver em outro lugar que não a pasta padrão, indique o caminho em **Programa do Ollama**. A barra de baixo avisa quando ele estiver pronto.

### 15.2 Resumir

Escolha o tipo de resumo:

- resumo geral;
- principais ideias em tópicos;
- fichamento;
- metodologia e resultados;
- conceitos-chave;
- resumo curto.

Vale para o **PDF inteiro**, a **página atual** ou um **intervalo de páginas**. PDFs longos são lidos por partes e depois juntados.

### 15.3 Perguntar

Escreva a pergunta e tecle **Enter**. A conversa continua, então dá para perguntar "e sobre isso?". Em PDFs longos, o assistente manda para o modelo só os trechos mais ligados à pergunta:

- **com** o multilingual-e5-large, os trechos são achados pelo **sentido** (na primeira pergunta de cada PDF ele prepara os trechos e guarda no banco);
- **sem** ele, a busca é por palavras-chave.

### 15.4 Usar a resposta

- As respostas indicam as páginas, por exemplo **(p. 12)**. Clique para abrir o PDF naquela página.
- **Inserir na nota** acrescenta a resposta no fim da nota, com os links das páginas.
- **Salvar no campo Resumo** grava o resumo nas informações do PDF (painel D).
- **Parar** interrompe.
- O modelo também pode ser trocado direto na janela.
- Modelos que "pensam" (deepseek-r1, qwen3) funcionam: o raciocínio fica escondido e só a resposta aparece.

> **A IA pode errar.** Confira nas páginas citadas antes de usar o texto num trabalho.

### 15.5 Memória e contexto

- **Contexto** (Configurações › IA): 16 mil tokens é um bom começo para o gemma4:12b. Se sobrar memória de vídeo, 32 mil lê mais páginas de uma vez. Se der erro de memória, use 8 mil.
- Antes de cada tarefa, o assistente tira da memória os outros modelos que o Ollama deixou carregados. Se faltar memória, ele tenta de novo com metade do contexto (até 4 mil tokens) e guarda o que funcionou para aquele modelo.
- A janela mostra o andamento (parte que está lendo, tempo decorrido, quanto falta) e avisa quando o modelo ficou parte no processador, o que deixa tudo mais lento.

---

## 16. Backup e restauração

Botão **Backup** na barra de cima.

### 16.1 Backup automático

Uma vez por dia (ou por semana), cerca de 20 segundos depois de abrir o programa, ele grava um `.zip` com:

- o banco (PDFs cadastrados, pastas virtuais, tags, anotações, OCR e configurações);
- a pasta **Notas** com as imagens;
- opcionalmente, os PDFs da pasta PDFS (o backup fica bem maior).

O backup roda em segundo plano, sem travar a janela. Os backups automáticos mais antigos são apagados sozinhos (padrão: guardar 10).

### 16.2 Menu Backup

- **Fazer backup agora:** backup manual. Os manuais **nunca são apagados** automaticamente.
- **Restaurar um backup...:** escolha o `.zip`. Antes de restaurar, o programa guarda o estado atual num backup **"antes-de-restaurar"** (dá para voltar atrás). Depois ele troca o banco, recoloca as notas do backup e abre de novo.
- **Abrir a pasta dos backups.**
- **Configurar backup...**

### 16.3 Dica

Para ter uma cópia fora do pendrive, escolha em **Configurações › Backup** uma pasta do computador ou do OneDrive/Google Drive. A janela **Sobre** mostra a data do último backup.

---

## 17. Configurações

Botão ⚙ (Ctrl+,). As abas são:

| Aba | O que tem |
|---|---|
| **Geral** | tema claro/escuro; ao abrir (últimos PDFs ou em branco); modo de importação (manter, copiar, mover); adicionar o PDF aberto à pasta ativa; zoom inicial |
| **Notas** | fonte e tamanhos (texto, H1–H3); converter imagens externas para .jpg |
| **Callouts** | cores dos tipos de callout; título com `{page}` e `{cite}`; estilo de citação (ABNT 2023, ABNT antiga, APA, nenhuma) |
| **Anotações** | categorias e cores; espessura do desenho; transparência do destaque |
| **Modelos de nota** | editar, criar e escolher o modelo padrão (Livre, Fichamento, Resenha...) |
| **Exportar e importar** | papel, orientação e margens (padrão ABNT); incluir dados do PDF no início; idioma e resolução do OCR |
| **Backup** | frequência, pasta, quantos guardar, incluir PDFs |
| **IA** | endereço do Ollama (`http://127.0.0.1:11434`), modelo, modelo de embeddings, contexto, iniciar o Ollama junto, programa do Ollama, testar conexão |

---

## 18. Atalhos de teclado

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

## 19. Dúvidas frequentes e solução de problemas

**Um PDF não abre em outro computador.**
Ele foi catalogado no local original. Remova e importe de novo escolhendo **copiar** para a pasta PDFS.

**O texto de um PDF escaneado não seleciona.**
Rode o **OCR** (seção 6).

**O clique no link do callout não abre o PDF.**
No modo código, use **Ctrl + clique**. Notas criadas antes da fase 2 não têm esses links.

**A busca no texto não acha um PDF novo.**
Espere o índice terminar (o andamento aparece embaixo do campo de pesquisa).

**A IA diz que não consegue conectar.**
Abra o Ollama, ou marque **Iniciar o Ollama junto** em Configurações › IA. Se o modelo não estiver instalado, a mensagem mostra o comando, por exemplo `ollama pull gemma4:12b`.

**A IA está muito lenta ou dá erro de memória.**
Diminua o contexto para 8 mil tokens, ou use um modelo menor. O aviso "parte no processador" indica falta de memória de vídeo.

**O ícone antigo continua aparecendo no atalho.**
É o cache de ícones do Windows; some depois de reiniciar o computador.

**A leitura em voz alta não fala ou a voz em português não aparece.**
Instale a voz em Configurações do Windows › Hora e idioma › Fala › Adicionar vozes › Português (Brasil) e abra o programa de novo. O menu **Voz** lista as vozes do Windows em dois grupos (modernas e SAPI); procure nos dois. Para as vozes Piper, confira se os dois arquivos da voz (`.onnx` e `.onnx.json`) estão na pasta `Vozes`.

**Apaguei algo por engano.**
Use **Backup › Restaurar um backup...** e escolha um backup anterior. O estado atual fica guardado como "antes-de-restaurar".

---

## 20. Gerar o programa a partir do código

Para quem baixa o código-fonte do GitHub:

1. Instale o Python 3.11 ou mais novo (<https://www.python.org/downloads/>), marcando **Add python.exe to PATH**.
2. Dê dois cliques em `build.bat`. Na primeira vez ele baixa as dependências (alguns minutos).
3. O programa fica em `dist\Pdf explorer\`. Copie essa pasta inteira para o pendrive.

Para testar sem gerar o `.exe`, rode `executar-dev.bat` (depois de rodar o `build.bat` uma vez). Nesse modo, os dados ficam em `runtime\`.

---

## Créditos e licença

pdf-explorer é software livre sob a **GNU Affero General Public License v3.0** (AGPL-3.0). Usa PyMuPDF/MuPDF (AGPL-3.0), PySide6/Qt (LGPL-3.0), python-docx (MIT), Vditor (MIT), highlight.js (BSD-3-Clause), tessdata do Tesseract (Apache-2.0), Piper (GPL-3.0, com espeak-ng, GPL-3.0), ONNX Runtime (MIT) e NumPy (BSD-3-Clause). A voz Faber vem do projeto Piper Voices; a licença está no cartão da voz (MODEL_CARD) em huggingface.co/rhasspy/piper-voices.
