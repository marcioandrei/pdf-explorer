# pdf-explorer — Fases 1 a 4

## Como gerar o executável (Windows)

1. Instale o Python 3.11 ou mais novo em https://www.python.org/downloads/ (marque **Add python.exe to PATH**).
2. Dê dois cliques em `build.bat`. Na primeira vez ele baixa as dependências (alguns minutos).
3. O programa fica em `dist\Pdf explorer\`. Copie essa pasta inteira para o pendrive.

Para testar sem gerar o .exe, rode `executar-dev.bat` (depois de rodar o `build.bat` uma vez).
Nesse modo, os dados ficam em `runtime\`.

## Estrutura da pasta do programa

```
Pdf explorer\
├── Pdf explorer.exe
├── Sistema\        bibliotecas do programa (Python, Qt, PyMuPDF)
├── Notas\          notas Markdown (.md), uma por PDF
│   └── Anexos\     imagens das notas (.jpg): nome-da-nota_001.jpg, _002...
├── PDFS\           PDFs copiados/movidos para o explorador
├── Sqlite\         pdf-explorer.db (catálogo, pastas virtuais, tags, configurações)
├── Backups\        backups .zip (criada no primeiro backup; a pasta pode ser trocada nas Configurações)
└── OCR\            reservado para o Tesseract (fase 3)
```

Mudanças em relação ao pedido original, e por quê:
- **Sqlite** guarda só o arquivo `.db`. O SQLite já vem embutido no programa, então não há arquivos extras para rodar.
- O editor visual usa um navegador embutido (Qt WebEngine + Vditor, tudo offline). É a parte mais pesada do programa. Desde a fase 4D, o `build.bat` usa a receita `pdf-explorer.spec`, que tira do pacote as partes do Qt, as traduções e as bibliotecas que o programa não usa (no teste, o pacote caiu cerca de 35%).
- **Sistema** é a pasta que o empacotador (PyInstaller) cria com as bibliotecas; ela foi renomeada de `_internal` para `Sistema`.
- Caminhos de arquivos dentro da pasta do programa são gravados **relativos**, porque a letra do pendrive muda de um PC para outro. PDFs catalogados no local original (sem copiar) só abrem no PC onde estão.

## O que a fase 1 faz

**Painel A (Biblioteca)**
- Pastas virtuais em ordem alfabética, com contador e cor; "Todos os PDFs" e "Sem pasta".
- Arrastar PDFs da lista para uma pasta; arrastar PDFs ou pastas do Windows Explorer para importar.
- Um PDF pode estar em várias pastas. Botão direito: adicionar à pasta, mover, remover da pasta, remover do explorador (com confirmação), mostrar no Explorer.
- Botão direito na pasta: adicionar PDFs avulsos ou de uma pasta do PC, renomear (ou duplo clique), cor, excluir.
- Pesquisa por título, autor, revista, ano, nome do arquivo e tags.
- Procurar no PC: na primeira vez varre todas as unidades (ignorando pastas do Windows/Programas); depois mostra só PDFs novos. Duplicatas são detectadas pelo conteúdo.
- Ao importar: manter no local, copiar ou mover para `PDFS` (com opção de lembrar a escolha).

**Painel B (Leitor)**
- Rolagem contínua, zoom (slider, campo %, Ctrl+roda, largura da página, página inteira), "página X de N".
- Miniaturas e sumário na lateral.
- Botão **Fechar PDF** (✕): salva e fecha também a nota.
- As páginas são desenhadas em segundo plano, então a janela não trava com PDFs escaneados grandes.
- Modo **selecionar texto**: seleção letra por letra, como num editor (duplo clique seleciona a palavra). Ao soltar o mouse, o texto é copiado e inserido na nota como callout. Modo **selecionar área**: salva .jpg em `Notas\Anexos` e insere na nota.
- Nada é gravado dentro do PDF.

**Painel C (Nota)**
- Uma nota `.md` por PDF, com frontmatter (Título, Autor, Revista, Ano) atualizado pelo painel D.
- Timestamp a cada abertura do PDF, depois da última anotação (se a sessão anterior ficou vazia, o horário é atualizado em vez de repetido).
- Salvamento automático. Dois modos: **código** (Markdown puro) e **visual** (👁), em que a nota é editada já formatada, no estilo Obsidian/Typora: callouts coloridos conforme as configurações, imagens, diagramas Mermaid, tabelas e listas de tarefas. Colar ou arrastar imagens no modo visual também salva em `Notas\Anexos`.
- Inserir imagem externa (convertida para .jpg e renomeada), colar imagem (Ctrl+V) ou arrastar imagens, inserir link e `<break>`.
- Exportar como .txt.

**Painel D (Informações)**
- Título, autor(es), revista, ano, DOI e resumo editáveis com um clique.
- Tags: adicionar (Enter, várias separadas por vírgula), remover, clicar numa tag para filtrar a biblioteca.
- Dados do arquivo: local, páginas, tamanho, datas, pastas, nota.

**Janela**
- Os 4 painéis podem ser redimensionados, arrastados para outra posição, destacados (B e C para outro monitor) e recolhidos (A e D).
- Menu **Workspace**: salvar, restaurar, voltar ao layout padrão.
- Engrenagem: tema claro/escuro (cinza), fonte e tamanhos (texto, H1–H3) das notas, callouts, modo de importação, zoom inicial.

## O que a fase 2 acrescenta

**Painel B: anotações (guardadas no banco, nunca dentro do PDF)**
- Segunda barra de ferramentas: Navegar · Copiar texto para a nota · Copiar área para a nota · **Categoria** · Destacar · Sublinhar · Marcar área · Desenhar · Nota adesiva · Extrair imagens.
- A cor de cada anotação vem da **categoria** escolhida na caixa da barra (Importante, Conceito, Método, Dúvida, Citar...). Categorias e cores são editadas em Configurações → Anotações, junto com a espessura do desenho e a transparência do destaque.
- Botão direito numa anotação: enviar para a nota (com link para o trecho), copiar texto, comentário, trocar categoria, excluir.
- Nota adesiva: clique na página para colar; passe o mouse para ler; clique (modo Navegar) para editar.
- Lateral (☰) → aba **Anotações**: lista todas as anotações do PDF, com filtro por categoria. Clique para ir até ela.
- **Extrair imagens**: salva todas as imagens do PDF numa pasta escolhida (nome-do-pdf_p003_01.jpg...).

**Painel C: links para o PDF (como no PDF++)**
- Todo texto ou área enviado para a nota ganha um título com link (ex.: `[Citação (p. 3)](pdfexplorer://...)`).
- No modo visual da nota, um **clique simples** no link do callout abre o PDF, vai até a página e pisca o trecho em laranja. No modo código (Markdown), use **Ctrl + clique**. Notas criadas antes da fase 2 não têm esses links. Outros links (sites, vídeos) abrem no navegador.

## O que a fase 3 acrescenta

**OCR (painel B, botão OCR)**
- Reconhece o texto de páginas escaneadas usando o Tesseract embutido, 100% offline. Os idiomas ficam em `OCR\tessdata` (já vêm português e inglês). Para outro idioma, copie o `.traineddata` correspondente (github.com/tesseract-ocr/tessdata_fast) para essa pasta.
- Opções: só páginas sem texto (recomendado), só a página atual ou todas; idioma (`por+eng`) e resolução.
- Roda em segundo plano com barra de progresso e botão para parar. O texto reconhecido fica no banco; **o PDF não é alterado**. Depois disso dá para selecionar, copiar para a nota, destacar e sublinhar o texto dessas páginas.

**Exportar a nota (painel C → ⇪)**
- **.pdf**: sai igual ao modo visual, com callouts coloridos, imagens, tabelas, fórmulas e diagramas Mermaid.
- **.docx (Word)**: títulos, listas, negrito/itálico, callouts sombreados, imagens e tabelas. Diagramas Mermaid vão como código (no .pdf eles saem desenhados).
- Papel (A4, Carta, Ofício), orientação e margens em Configurações → Exportar e importar (padrão ABNT: 3/2/3/2 cm). Uma linha `<break>` vira quebra de página. Opcionalmente inclui título, autor, revista e ano no início.

**Painel D**
- **Importar .ris** (Zotero, Mendeley, EndNote...): lê título, autores, revista, ano, DOI, resumo e palavras-chave (viram tags). Os PDFs anexos (L1/L2, caminhos relativos, `file://`, `internal-pdf://`) são importados para a pasta virtual ativa e copiados, movidos ou mantidos no lugar, conforme as configurações.
- Referências sem PDF atualizam os PDFs já catalogados com o mesmo DOI ou título (só preenchem campos vazios). PDFs novos recebem os metadados do .ris.
- **Importar CSV**: reconhece colunas em português ou inglês (Título/Title, Autor/Author, Revista/Journal, Ano/Year, DOI, Resumo/Abstract, Tags/Keywords, Arquivo/File).
- **Exportar dados**: PDF aberto, selecionados, lista atual ou todos, em CSV (abre no Excel) ou RIS.

## O que a fase 4A acrescenta

- **Busca no texto** (painel A, botão **No texto** ao lado do campo de pesquisa): procura dentro de todos os PDFs, inclusive no texto do OCR, e de todas as notas. Não diferencia maiúsculas nem acentos ("cognicao" acha "cognição"). Palavras soltas acham também o começo da palavra; use "aspas" para uma frase exata.
  - Os resultados vêm agrupados por PDF, com o trecho e a página. Clicar num resultado abre o PDF na página, com as palavras marcadas em amarelo; um resultado "Nota" abre a nota com a palavra selecionada.
  - O índice é montado em segundo plano na primeira vez (o andamento aparece embaixo do campo) e se atualiza sozinho ao importar PDFs, salvar notas e terminar um OCR.
- **Abas de PDF** no painel B: cada PDF aberto ganha uma aba, e a nota do painel C acompanha a aba ativa. Cada aba lembra a página e o zoom. Ctrl+Tab / Ctrl+Shift+Tab trocam de aba, Ctrl+W fecha; o botão direito na aba fecha as outras ou todas. As abas abertas voltam ao reabrir o programa (no máximo 15; passando disso, fecha a usada há mais tempo).
- **Seleção de texto entre páginas**: com a ferramenta de texto, destaque ou sublinhado, é possível arrastar de uma página para a seguinte; a tela rola sozinha ao chegar na borda. O callout leva o texto todo e o link aponta para o começo do trecho.

## O que a fase 4B acrescenta

- **Buscar dados pelo DOI** (botão **DOI** no painel D, ou botão direito na biblioteca): o programa acha o DOI no cadastro ou nas primeiras páginas do PDF e consulta o Crossref (precisa de internet; só o DOI ou o título é enviado). Para um PDF, aparece uma tabela com o valor atual e o encontrado, e você marca o que aplicar. Sem DOI, dá para digitar o DOI ou buscar pelo título e escolher o trabalho certo. Com vários PDFs selecionados, você escolhe entre preencher só os campos vazios ou substituir os dados.
- **Novos campos** no painel D: tipo (artigo, livro, capítulo...), volume, número, páginas, editora e URL. Também entram na importação e exportação de RIS e CSV.
- **Citar** (botão no painel D ou botão direito na biblioteca): copia a referência completa em ABNT (NBR 6023) ou APA 7, já formatada para colar no Word; com vários PDFs, a lista sai em ordem alfabética. Também copia a citação curta (Silva, 2020) e insere a referência no fim da nota.
- **Citação no título do callout**: os callouts passam a sair como "Citação (Silva, 2020, p. 6)" quando o PDF tem autor cadastrado. Em Configurações → Callouts escolha ABNT 2023 (Silva, 2020), ABNT antiga (SILVA, 2020), APA ou nenhuma. No título, {cite} marca onde a citação entra.
- **Exportar BibTeX** (.bib) no botão de exportar do painel D, para LaTeX, JabRef, Zotero e Mendeley.

## O que a fase 4C acrescenta

- **Anotações para a nota**: no painel B, abra a barra lateral (☰) → aba Anotações → **Enviar para a nota**, agrupadas por página ou por categoria. Todas as anotações (ou só as da categoria escolhida no filtro) entram na nota como callouts com link para o trecho, com o texto marcado, o comentário e, nas áreas marcadas, a imagem da área. Cada categoria vira um tipo de callout com a cor dela.
- **Modelos de nota**: Livre, Fichamento e Resenha já vêm prontos. Em Configurações → Modelos de nota dá para editar, criar e escolher o modelo das notas novas. Campos como {referencia}, {citacao}, {titulo}, {autores}, {ano} e {data} são trocados pelos dados do PDF. O botão **Modelo** da nota insere um modelo numa nota que já existe.
- **Mapa de ligações** (botão **Mapa** na barra de cima): cada PDF é um ponto, ligado aos PDFs citados na nota dele (callouts de outros PDFs, links para outras notas ou [[nome da nota]]). Clique num ponto para abrir o PDF; roda do mouse dá zoom.
  - **Agrupar por**: tags, pastas virtuais, autores, ano ou só os links entre notas. Os PDFs que têm o mesmo grupo ficam ligados ao ponto do grupo.
  - O mapa já abre organizado (sem animação). Arraste os pontos para arrumar: a posição fica guardada para cada tipo de agrupamento. **Reorganizar** recalcula tudo; **Centralizar** enquadra o mapa.
  - **Cor do fundo** escolhe o tom do fundo; as cores dos pontos e linhas se ajustam para fundos escuros.
  - A **legenda** acima do mapa explica as cores: azul = PDF, vermelho = PDF aberto agora, laranja = tag (verde = pasta, roxo = autor, marrom = ano); linha cheia = link entre notas, tracejada = PDF ligado ao grupo. Ponto maior = mais ligações.

## O que a fase 4D acrescenta

- **Backup automático** (botão **Backup** na barra de cima): uma vez por dia (ou por semana), cerca de 20 segundos depois de abrir o programa, ele grava um `.zip` com o banco (PDFs cadastrados, pastas virtuais, tags, anotações e configurações) e a pasta **Notas** com as imagens. O backup roda em segundo plano, sem travar a janela.
  - Em **Configurações › Backup** você escolhe a frequência, a pasta (o padrão é `Backups`, ao lado do programa; para ter uma cópia fora do pendrive, escolha uma pasta do computador ou do OneDrive/Google Drive), quantos backups automáticos guardar (padrão 10) e se os PDFs da pasta PDFS entram também.
  - Os backups automáticos mais antigos são apagados sozinhos. Os feitos à mão (**Fazer backup agora**) e os feitos antes de restaurar nunca são apagados.
- **Restaurar um backup**: escolha o `.zip`. Antes de restaurar, o programa guarda o estado atual num backup "antes-de-restaurar" (dá para voltar atrás). Depois ele troca o banco, recoloca as notas do backup e abre de novo.
- **Executável menor**: veja "Como gerar o executável". Basta rodar o `build.bat` de novo.
- A janela **Sobre** mostra a versão e a data do último backup.


## O que a fase 4E acrescenta

- **Assistente de IA** (botão **IA** na barra de cima): resumo e perguntas sobre o PDF aberto, usando o **Ollama** instalado no seu computador. O texto do PDF não sai da máquina.
  - **Resumir**: resumo geral, principais ideias em tópicos, fichamento, metodologia e resultados, conceitos-chave ou resumo curto. Vale para o PDF inteiro, a página atual ou um intervalo de páginas. PDFs longos são lidos por partes e depois juntados.
  - **Perguntar**: escreva a pergunta e tecle Enter. A conversa continua (dá para perguntar "e sobre isso?"). Em PDFs longos, o assistente manda para o modelo só os trechos mais ligados à pergunta.
  - As respostas indicam as páginas, por exemplo (p. 12). Clique nelas para abrir o PDF naquela página.
  - **Inserir na nota** acrescenta a resposta no fim da nota, com os links das páginas. **Salvar no campo Resumo** grava o resumo nas informações do PDF. **Parar** interrompe.
  - Modelos que "pensam" (deepseek-r1, qwen3) funcionam: o raciocínio fica escondido e só a resposta aparece.
- **Configurações › IA**: endereço do Ollama (padrão `http://127.0.0.1:11434`), modelo (padrão `gemma4:12b`; também dá para trocar direto na janela), modelo de embeddings e tamanho do contexto. O botão **Testar conexão e buscar modelos** lista os modelos instalados.
  - Com o modelo de embeddings **multilingual-e5-large**, as perguntas sobre PDFs longos acham os trechos pelo sentido. Na primeira pergunta de cada PDF ele prepara os trechos (fica guardado no banco). Sem ele, a busca é por palavras-chave.
  - Contexto: 16 mil tokens é um bom começo para o gemma4:12b. Se sobrar memória de vídeo, 32 mil lê mais páginas de uma vez. Se der erro de memória, use 8 mil.
- Memória: antes de cada tarefa o assistente tira da memória os outros modelos que o Ollama deixou carregados e carrega o escolhido. Se faltar memória, ele tenta de novo com metade do contexto (até 4 mil tokens) e guarda o que funcionou para aquele modelo. A janela mostra o andamento (parte que está lendo, tempo decorrido, quanto falta) e avisa quando o modelo ficou parte no processador, o que deixa tudo mais lento.
- Se o Ollama estiver fechado, ou se o modelo não estiver instalado, aparece uma mensagem dizendo o que fazer (por exemplo, `ollama pull gemma4:12b`).
- A IA pode errar: confira nas páginas citadas antes de usar o texto.
- **Mapa por assunto**: no Mapa, escolha **Agrupar por › Assunto (IA)**. O programa usa o modelo de embeddings (multilingual-e5-large) para tirar uma "impressão digital" de cada PDF (título, resumo, começo e meio do texto) e separa os PDFs em assuntos. Cada assunto ganha um nome com as palavras mais típicas dele e uma cor; os PDFs ficam na cor do seu assunto.
  - O número de assuntos é escolhido automaticamente (o que separa melhor os PDFs), ou você escolhe de 2 a 15.
  - A primeira vez demora mais (cada PDF passa pelo modelo); depois fica guardado. PDFs novos entram sozinhos no próximo cálculo. **Recalcular assuntos** separa tudo de novo.
  - Precisa do Ollama aberto. Se o modelo de embeddings não estiver escolhido em Configurações › IA, o programa usa o primeiro que encontrar no Ollama.

## Ajustes finais (28/11/2026)

- **Ao abrir o programa** (Configurações › Geral): escolha entre reabrir os PDFs que estavam abertos ou abrir em branco. Só o PDF da aba ativa é carregado; os outros carregam quando você clica na aba.
- Corrigido: ao abrir um PDF com muitas páginas, cada página aparecia por um instante como uma janela solta (com contorno preto). Agora as páginas já nascem dentro do leitor.
- **Iniciar o Ollama junto com o pdf-explorer** (Configurações › IA): se o Ollama não estiver aberto, o programa abre o Ollama (o aplicativo da bandeja, sem janela de console) e avisa na barra de baixo quando ele estiver pronto. O programa procura o Ollama na pasta padrão de instalação; se ele estiver em outro lugar, indique o caminho em **Programa do Ollama**.
- **Ícone do programa**: um documento PDF com uma lupa, na janela, na barra de tarefas e no `.exe`. Ele fica em `src\pdfexplorer\icons\app.ico` e é desenhado pelo `tools\make_icon.py` (rode esse script para mudar cores ou formas). Se o Windows continuar mostrando o ícone antigo no atalho, é o cache de ícones do Windows: some depois de reiniciar o computador.
- **Sobre**: créditos (planejamento e desenvolvimento), pasta do programa e data do último backup.

## Leitura em voz alta (04/12/2026)

- Novo grupo de botões no fim da segunda linha do leitor: 🔊 **Ler em voz alta**, **❚❚ Pausar/▶ Continuar** e **■ Parar**. Atalhos: **F5** lê, pausa e continua; **Shift+F5** para.
- Lê a partir da página atual até o fim do PDF; com texto selecionado, lê só a seleção. Botão direito na página: **Ler em voz alta a partir daqui**. Botão direito num destaque/sublinhado: **Ler em voz alta** só aquele trecho.
- A frase lida fica em verde e a palavra atual em amarelo; a página rola junto. O PDF continua com fundo branco (o destaque é só uma camada por cima).
- Usa as vozes do próprio Windows, sem internet (QtTextToSpeech, mecanismos "winrt" e "SAPI"). A voz padrão é a Maria (pt-BR), se estiver instalada. A setinha ao lado do 🔊 escolhe **Voz**, **Velocidade** e **Mecanismo de voz**; a escolha fica salva.
- PDFs escaneados: a leitura usa o texto do OCR. Páginas sem texto são puladas; se nada tiver texto, o programa avisa para rodar o OCR.
- Palavras hifenizadas no fim da linha ("conhe-" + "cimento") são juntadas antes de ler.
- `pdf-explorer.spec`: o módulo de voz do Qt (QtTextToSpeech, com os plugins `winrt` e `sapi`) e a biblioteca Qt Multimedia, da qual ele depende, deixaram de ser removidos do pacote. No teste no Linux o pacote cresceu cerca de 3 MB.
- Arquivo novo: `src\pdfexplorer\tts.py`. Alterados: `viewer_panel.py`, `settings.py`, `pdf-explorer.spec`, `MANUAL.md`.

## Vozes Piper na leitura em voz alta (04/12/2026)

- A leitura em voz alta ganhou as vozes neurais **Piper** (piper-tts 1.9.0), que soam mais naturais que as do Windows e também funcionam sem internet. Quando há uma voz Piper na pasta `Vozes`, ela passa a ser a voz padrão.
- O `build.bat` baixa a voz **pt_BR-faber-medium** (cerca de 63 MB) do Hugging Face na primeira vez, guarda em `vozes\` no projeto e copia para `dist\Pdf explorer\Vozes`. Se o download falhar, o programa continua com as vozes do Windows. Para acrescentar outras vozes, copie os arquivos `.onnx` e `.onnx.json` para a pasta `Vozes`.
- O menu **Voz** (setinha ao lado do 🔊) agora mostra todas as vozes juntas, separadas por grupo (Piper, Windows modernas, Windows SAPI); o menu "Mecanismo de voz" saiu, porque escolher a voz já troca o mecanismo. Trocar de voz no meio da leitura continua da mesma frase.
- Com o Piper, a frase seguinte é preparada enquanto a atual toca (sem pausa entre frases). O destaque da palavra é estimado pelo tempo da fala.
- O som do Piper toca pelo Qt Multimedia, usando o áudio do próprio Windows (`QT_MEDIA_BACKEND=windows`, definido no `main.py`).
- **Tamanho:** o programa (pasta Sistema) cresce uns 60 a 70 MB no Windows (ONNX Runtime, NumPy, Qt Multimedia e a pronúncia do espeak-ng só em português e inglês), mais 63 MB da voz na pasta Vozes, ou seja, cerca de 130 MB a mais. No teste do pacote no Linux, a pasta Sistema passou de 507 para 602 MB (no Linux vão junto bibliotecas de vídeo que o `pdf-explorer.spec` tira no Windows).
- `pdf-explorer.spec`: NumPy e Qt Multimedia deixaram de ser removidos; entram os dados do Piper, sem os dicionários de outros idiomas e sem os extras de hebraico, árabe e lituano; o FFmpeg (só para vídeo) fica fora no Windows.
- Arquivos novos: `src\pdfexplorer\piper_engine.py`. Alterados: `tts.py`, `viewer_panel.py`, `paths.py`, `main.py`, `requirements.txt`, `build.bat`, `pdf-explorer.spec`, `.gitignore`, `README.md`, `MANUAL.md`/`.pdf`.
- Para a Release: inclua a pasta `Vozes` no .zip, junto com o `.exe`, `Sistema` e `OCR\tessdata`.

## Baixar mais vozes (04/12/2026)

- Novo item **Baixar mais vozes (Piper, vários idiomas)...** no menu da setinha ao lado do 🔊 (e no fim do menu **Voz**).
- A janela lê o catálogo oficial (`voices.json` de huggingface.co/rhasspy/piper-voices) e lista as vozes por idioma, com qualidade, tamanho e se já está instalada. **Baixar** grava os arquivos `.onnx` e `.onnx.json` na pasta `Vozes`, com barra de progresso e opção de cancelar; **Remover** apaga a voz. A voz nova aparece no menu **Voz** na hora.
- O download confere o tamanho e o MD5 de cada arquivo e só ativa a voz quando os dois arquivos chegaram inteiros (enquanto baixa, ficam como `.part`).
- Se a voz removida estiver em uso, a leitura para e o programa passa para outra voz.
- Arquivo novo: `src\pdfexplorer\voice_download.py`. Alterados: `piper_engine.py`, `tts.py`, `viewer_panel.py`, `MANUAL.md`/`.pdf`.

## Versão 0.5.0: direitos autorais, versão do produto e manual novo (04/12/2026)

- **Versão do produto 0.5.0**, definida num só lugar (`src/pdfexplorer/__init__.py`, junto com o aviso de direitos autorais). Ela aparece:
  - no **título da janela**: "pdf-explorer 0.5.0 — Prof. Dr Márcio Andrei Guimarães";
  - na janela **Sobre**: versão, "Direitos autorais © 2026 Prof. Dr Márcio Andrei Guimarães" e um resumo da licença AGPL-3.0;
  - nas **Propriedades do `Pdf explorer.exe`** (botão direito › Propriedades › Detalhes): versão do produto, versão do arquivo, direitos autorais e descrição. O `pdf-explorer.spec` lê esses dados do `__init__.py` ao gerar o executável.
- **Manual refeito** (`MANUAL.md` e `MANUAL.pdf`), com 22 capítulos e 39 capturas de tela do programa, incluindo uma figura que apresenta os painéis A, B, C e D. O PDF tem capa, folha de rosto, sumário com páginas, marcadores (índice lateral do leitor de PDF), cabeçalho com o capítulo e rodapé com a página. As imagens ficam em `manual/imagens`.
- Para gerar o PDF de novo depois de mudar o `MANUAL.md`: `python tools/manual/gerar_pdf.py` (precisa de pandoc e WeasyPrint). Os roteiros que montam a biblioteca de exemplo e tiram as capturas estão em `tools/manual/capturas`.
- **Correção:** em algumas larguras de janela, ao abrir um PDF no zoom "Largura da página", as páginas apareciam achatadas (o zoom calculado ficava quase igual a 100% e o tamanho das páginas não era aplicado). Agora o leitor confere a largura e a altura.
