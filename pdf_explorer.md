# Pdf Explore - Visão geral

Quero criar um software que vou denominar de pdf-explorer.

Avalie a viabilidade técnica para desenvolver esse software. Caso haja sugestões ou dúvidas, avise para eu tomar a decisão;

Utilize uma linguagem de programação rápida e estável.

Gere um executávelque rode independente de PC e que possa ser aidionado a um flash drive, junto com as demais pastas do sistema.

A interface que desejo está esboçada na imagem "interface.jpg"

O software é composto de 4 paineis (workspace) que podem ser redimensionados e reposicionados com uma opção de salvar o workspace. Os painéis B e C  também podem ser destacadas da janela principal para trabalhar com dois monitores, por exemplo. Neste caso o painel C poderia ocupar toda a altura da coluna central, se o painel B fosse destacado e vice versa.



# Esquema da interface



interface.jpg em anexo



&nbsp;

# Fluxo de trabalho no pdf-explorer

- Ao abrir o o pdf-explorer pela primeira vez o usuário podera optar por adicionar um pdf, fazer a busca em uma pasra ou fazer a busca em todo o computador.
- Após isso, o usuário terá a opção de copiar ou mover os odfs para a pasta PDF do pdf-explorer,
- Todos os pdfs importados aparecerão no painel A (primeira colona). Neste painel o usuário poderá criar pastas virtuais nas quais poderá arrastar os pdfs do painel para dentro dela, ou importar pdfs diramente para a pasta se ela estiver selecionada (como ocorre no zotero).
- Ao clicar no no nome do pdf no painel A, o conteúdo do pdf será exibido no painel B e aparecera uma nota em branco no painel C.  Nesta nota qual aparecerá a data e hora local (timestamp) e ela indicará a data e hora em que a anotação foi iniciada. Caso a nota seja reiniciada, será colocado outro timestamp, logo após a última anotação do usuário e assim sucessivamente cada bez que uma nova anotação for iniciada.
- Enquanto lê o pdf, o usuá5rio poderá fazer anotações livres, copiar texto do pdf para a nota, como indicado na seção Painel C, abaixo. O usuário também poderá selecionar e copiar áreasalém de inserir imagens externas.
- Todos esses procedimentos deve ser salvos automatcamente.
- O usuário poderá exportar a nota como pdf, docx ou txt, conforme seção PAinel C, abaixo.
- Ao abrir outro pdf, uma nova nota markdown será gerada conforme descrito acima. 
- No painel D, o usuário poderá inserir metadados e informações no pdf, poderá importar um arquivo .ris com a opção de importar também os pdfs associados, caso os tenha, poderá inserir tags.



# Estrutura de pastas

- "Pdf explorer" (aqui fica o arquivo .exe principal)
  - "OCR" (aqui ficariam os arquivos para rodar o OCR
  - "Notas" (aqui ficariam as notas em Markdown ou Mermaid criadas pelo usuário.
    - Anexos (pasta para armazenar as imagens das notas tanto as selecionadas do pdf como as inseridas de outro lugar)
  - "PDFS (aqui ficaria os pdfs que o usuário decidisse importar para o software
  - Sqlite (aqui ficariam armazenados o banco de dados e os arquivos necessários para rodá-lo.
  - Sistema (se for necessário, aqui ficarão arquivos e pastas auxiliáres para rodar o binário.
- Caso seja necessário crie outras pastas. Não precisa me avisa.
- Caso seja necessário alterar esse estrutura por questões técnicas, faça, mas me explique a razão.



# Painel A (primeira coluna)

- O PainelA é um explorador de arquivos virtual. Ou seja, as pastas não existem de verdade no PC, mas seriam pastas virtuais que serviriam como um grande rótulo para catalogar os pdfs.
- Se nenhuma pasta virtual for criada, os pdfs catalogados aparecerão em uma lista e poderão, posteriormente ser adicionados a uma pasta arrastando e soltando.
- Ao criar uma pasta virtual, os pdfs poderão ser adicionados a ela arrastando e soltando, ou clicando com o botão direito do mouse haverá, entre outras opções, a opção de adicionar pdfs de uma pasta do PC e a opção de adicionar pdfs isolados. Outras opções seriam, renomear e excluir, selecionar cor da pasta.
- As pastas virtuais serão organizadas por ordem alfabética e deverão mostrar a quantidade de arquivos pdfs que estão dentro dela.
- No topo desse painel haverá uma uma barra de ferramentas fixa a ela. A barra de ferramentas teria as seguintes funcionalidades/ferramentas:
  - Pesquisa dos pdfs catalogados no software
  - Botão para criar as pastas.
  - Botão pesquisar pdfs no pc (No primeiro uso, esse botão fará a pesquisa em todo o PC, nos usos seguintes o software adicionara somente pdfs novos de novas localidades (pastas) do pc. Para isso fará a comparação com o banco de dados.
  - Botão excluir pastas selecionadas (não excui os pdfs que voltam a ficar órfãos de pasta)
  - Botão excluir pdfs selecionados
- Importante: um pdf pode ser adicionado a mais de uma pasta. Ao clicar com o botão direito no pdf, haverá as funcionalidades mais comuns e as seguintes: remover da pasta, mover para outra pasta e remover do explorador (exibir um aviso de "Tem certeza?")
- Esse painel pode ser recolhido para a esquerda para dar mais espeço para a coluna central. O mesmo se aplica ao painel D
- Caso seja necessária alguma alteração por razões técnicas faça sugestões e me avise.



# Painel B (coluna central)

- O painel B é a janela de visualização dos pdfs, onde eles serão abertos. Ele teria uma barra de ferramentas fixa a ela. A barra de ferramentas teria as seguintes funcionalidades/ferramentas:
  - Abrir um pdf (o pdf aberto automaticamente seria adicionado ao banco de dados do explorador de pdfs, na pasta virtual ativa no momento (como acontece no zotero), com opção, nas configurações, de desabilitar esse comportamento)
  - Copiar (textos e figuras)
  - Extrair imagens para uma pasta a escolha do usuário.
  - Adicionar notas adesivas (com opção de selecionar cor das notas e atribuir categorias, nas configurações)
  - Destacar texto (com opção de selecionar cor os destaques e atribuir categorias, nas configurações)
  - Selecionar área (com opção de selecionar cor do contorno da área e atribuir categorias, nas configurações)
  - Sublinhar texto ((com opção de selecionar cor do contorno da área e atribuir categorias, nas configurações)
  - Desenhar (com opção de selecionar cor do contorno do desenho, nas configurações)
  - Slide para controlar o zoom do pdf, uma janela para digitar o valor do zoom e um menu drop down para escolher exibição (página inteira, largura da página, e outras mais comumente usadas)
  - Opção de OCR (usando o tesseact, por exemplo).
  - Exibir número da página pelo total de páginas (por exemplo, 3 de 15)
  - Opção de exibir thumbnail ou índice de conteúdos das páginas do lado esquerdo.
  - Sugira outra funcionalidade caso ache pertinente, mas me consulte antes.
  - Ordene as ferramentas da maneira mais lógica possível
- Nenhuma marcação ou anotação deve ser feita diretamente no pdf, como ocorre no zotero.
- Caso seja necessária alguma altyeração por razões técnicas faça sugestões e me avise.



# Painel C (coluna central)

- Nesse painel o usuário fara anotações da leitura do pdf. Essas anotações ocorrerão das seguintes maneiras:
  - 1\. O usuário digita o texto diretamente na nota.
  - 2\. O usuário copia o texto do pdf (janela B) e o testo copiado e inserido na nota (essa funcionalidade está presente no plugin PDF++ do onsidian). A inserção deve ser feita como um callout personalizavel quanto a cor e texto nas configurações.
  - 3\. O usuário seleciona uma área que é imediatamente inserida na nota como imagem que ficara armazenada na pasta anexos que está dentro da pasta notas (essa funcionalidade está presente no plugin PDF++ do onsidian). Essa imagem será nomeada com o nome da nota + um indicador de sequência com 3 digitos (por exemplo: nota\_01). Sempre salve a imagem como .jpx, se possível. A inserção deve ser feita como um callout personalizavel quanto a cor e texto nas configurações.
  - 4\. O usuário poderá inserir uma imagem externa (de outra fonte) na nota. Nesse caso a imagem deve ser nomeada/renomeada seguindo os critérios acima e convertida para .jpx (a opção de conversão pode ser desabilitada na seção de configurações)
- A nota será um arquivo markdown e, assim, terá todas as funcionalidades desse tipo de arquivo. Incluindo inserir links (videos, áudios, sites).
- A nota terá a frontmatter (metados) com as seguintes propriedades: Título; Autor; Revista; Ano
- Adicione uma opção para ver o markdown em código e em texto.
- Cada vez que um pdf for aberto, adicione a data e horário no arquivo de nora, logo após o último comentário.
- Importante: sempre que um pdf for aberto, também será aberta a sua respectina nota.
- Esse painel C terá uma barra de ferramentas própria com as seguintes ferramentas e funcionalidades:
  - Exportar nota (para .docx, .pdf e .txt)
    - A exportação para .docx e .pdf serão configuradas em configurações quanto ao tamanho do papel e margens.
    - Utilizar &lt;break&gt; como indiucador de quebra de páginas ao exportar para .pdf e .docx
  - Ferramenta de selecionar área do pdf
    - Com opção de selecionar cor
  - Ferramenta de selecionar texto do pdf
    - Com opção de selecionar cor
- Caso seja necessária alguma altyeração por razões técnicas faça sugestões e me avise.



# Painel D (segunda coluna)

- Este painel exibe as propriedades, os metadados e as informações sobre o documento
- Metadados e informações podem ser editados ao clicar sobre o texto, como ocorre no zotero.
- Esse painel também tem a sua barra de ferramentas com as seguintes funcionalidades
  - Exportar dados
  - Importar dados de CSV
  - importar dados de arquivo .ris
    - Nesse caso, caso haja arquivos em pdf associados, eles poderão ser importados para o pdf explorer, aparecendo no painel A.
    - Também poderão ser importados ou movidos para a pasta "PDF" do pdf-explorer, de acordo com a escolha do usuário nas configurações.
- Sempre que um pdf for aberto/selecionado, suas propriedade, metadados e informações deverão aparecer neste painel.
- Neste paíne também haverá uma seção de tags na qual o usuário poderá oinserir tags nos pdfs e fazer busca clicando sobre as tags, da mesma maneira que ocorre no zotero

- Caso seja necessária alguma altyeração por razões técnicas faça sugestões e me avise.



# Configurações

- Será acessada por um ícone de engrenagem ja janela principal em uma opção estratégica que você poderá escolher.
- Nas configurações deverão aparecer todas as possibilidades citadas acima e as seguintes:
  - Configurar o tipo de fonte das notas
  - Configurar tamanho da fonte dos texto e dos cabeçalhos (h1, he, h3)
  - Selecionar interface clara ou escura (o escuro deve ser cinza médio, não preto)
- Sugira outras funcionaldiades que possam ser inseridas
- Caso seja necessária alguma altyeração por razões técnicas faça sugestões e me avise.

 
