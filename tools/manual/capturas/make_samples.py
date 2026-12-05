"""Gera PDFs acadêmicos fictícios (conteúdo de exemplo) para as capturas do manual."""
import sys
from pathlib import Path

import pymupdf
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter, QPen



def chart_png(path, labels, values, title):
    img = QImage(900, 520, QImage.Format_RGB32)
    img.fill(Qt.white)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setFont(QFont("DejaVu Sans", 15, QFont.Bold))
    p.drawText(QRectF(0, 10, 900, 40), Qt.AlignCenter, title)
    p.setFont(QFont("DejaVu Sans", 13))
    x0, y0, h = 110, 450, 340
    p.setPen(QPen(QColor("#888"), 1))
    for k in range(0, 101, 20):
        y = y0 - h * k / 100
        p.drawLine(x0, int(y), 860, int(y))
        p.drawText(QRectF(40, y - 10, 60, 20), Qt.AlignRight, f"{k}%")
    w = (860 - x0) / len(values)
    colors = ["#2f6db5", "#e07b39", "#3a9d5d", "#b8434a"]
    for i, (lab, v) in enumerate(zip(labels, values)):
        bx = x0 + i * w + w * 0.18
        p.fillRect(QRectF(bx, y0 - h * v / 100, w * 0.64, h * v / 100), QColor(colors[i % 4]))
        p.setPen(Qt.black)
        p.drawText(QRectF(bx - 20, y0 - h * v / 100 - 26, w * 0.64 + 40, 22), Qt.AlignCenter, f"{v}%")
        p.drawText(QRectF(bx - 30, y0 + 8, w * 0.64 + 60, 50), Qt.AlignHCenter | Qt.TextWordWrap, lab)
    p.end()
    img.save(str(path))


CSS = """
body { font-family: serif; font-size: 10.5pt; line-height: 1.45; text-align: justify; }
h1 { font-family: sans-serif; font-size: 17pt; text-align: center; margin-bottom: 4pt; }
.aut { text-align: center; font-style: italic; margin-bottom: 2pt; }
.rev { text-align: center; font-size: 9pt; color: #555; margin-bottom: 12pt; }
.res { font-size: 9.5pt; margin: 0 24pt 10pt 24pt; }
h2 { font-family: sans-serif; font-size: 12pt; margin-top: 12pt; }
p { margin: 0 0 6pt 0; }
.fig { text-align: center; font-size: 9pt; color: #333; }
"""

LOREM = [
    "A literatura recente aponta que a leitura acadêmica eficaz depende menos do tempo dedicado ao texto e mais das "
    "estratégias que o leitor emprega durante a leitura. Estudantes que formulam perguntas, sublinham com critério e "
    "registram sínteses próprias retêm mais informação e conseguem transferir o conhecimento para novas situações.",
    "Do ponto de vista cognitivo, a memória de trabalho tem capacidade limitada. Quando o texto é denso, o leitor "
    "precisa externalizar parte do processamento, seja em anotações na margem, seja em fichamentos estruturados, "
    "liberando recursos para a compreensão das relações entre as ideias.",
    "A organização das fontes também interfere no processo. Bibliotecas pessoais desorganizadas aumentam o tempo "
    "gasto na recuperação de informações e favorecem a releitura desnecessária, enquanto sistemas com etiquetas, "
    "pastas temáticas e notas vinculadas ao trecho original reduzem esse custo.",
    "Os dados foram analisados com estatística descritiva e testes não paramétricos. As diferenças entre os grupos "
    "foram consideradas significativas quando p < 0,05. As entrevistas foram transcritas e codificadas por dois "
    "pesquisadores de forma independente, com concordância de 87% entre eles.",
    "Os participantes relataram que a vinculação entre a nota e a página de origem facilitou a escrita de revisões "
    "de literatura, pois permitiu conferir o contexto das citações sem precisar procurar novamente no documento.",
    "Em síntese, os resultados sugerem que práticas deliberadas de anotação, associadas a ferramentas que mantêm o "
    "vínculo entre o registro e a fonte, contribuem para uma leitura mais profunda e para a autonomia do estudante.",
]

ARTICLES = [
    dict(file="leitura-academica-e-anotacao.pdf", title="Estratégias de anotação e compreensão na leitura acadêmica",
         authors="Ana Beatriz Moreira; Carlos Henrique Lopes", journal="Revista Brasileira de Educação Superior",
         year="2024", pages=7, main=True, kw=["leitura", "anotação", "metacognição"]),
    dict(file="memoria-de-trabalho.pdf", title="Memória de trabalho e compreensão de textos científicos",
         authors="Juliana Teixeira; Roberto Sales", journal="Psicologia: Teoria e Pesquisa", year="2022", pages=4,
         kw=["memória", "cognição", "leitura"]),
    dict(file="aprendizagem-ativa.pdf", title="Aprendizagem ativa no ensino superior: uma revisão sistemática",
         authors="Marcos Vieira; Larissa Campos; Paulo Nogueira", journal="Educação em Revista", year="2023", pages=4,
         kw=["aprendizagem ativa", "ensino superior"]),
    dict(file="avaliacao-formativa.pdf", title="Avaliação formativa e feedback em disciplinas de graduação",
         authors="Fernanda Rocha", journal="Estudos em Avaliação Educacional", year="2021", pages=3,
         kw=["avaliação", "feedback", "ensino superior"]),
    dict(file="metacognicao-estudantes.pdf", title="Metacognição e autorregulação da aprendizagem em universitários",
         authors="Gustavo Prado; Helena Duarte", journal="Revista Psicopedagogia", year="2023", pages=3,
         kw=["metacognição", "autorregulação"]),
    dict(file="tecnologias-digitais.pdf", title="Tecnologias digitais e gestão de referências na pós-graduação",
         authors="Ricardo Almeida; Sofia Martins", journal="Informação & Sociedade", year="2020", pages=3,
         kw=["tecnologia", "gestão de referências"]),
    dict(file="formacao-docente.pdf", title="Formação docente para o uso de metodologias ativas",
         authors="Patrícia Barros; Ana Beatriz Moreira", journal="Revista Ensino em Foco", year="2024", pages=3,
         kw=["formação docente", "aprendizagem ativa"]),
    dict(file="fichamento-revisao.pdf", title="O fichamento como ferramenta de escrita da revisão de literatura",
         authors="Carlos Henrique Lopes", journal="Cadernos de Pesquisa", year="2019", pages=3,
         kw=["fichamento", "escrita acadêmica", "leitura"]),
]


def build(art):
    chart = OUT / "_grafico.png"
    chart_png(chart, ["Sublinhar", "Resumo próprio", "Perguntas", "Mapa conceitual"], [42, 68, 74, 81],
              "Retenção após uma semana, por estratégia")
    arch = pymupdf.Archive(str(OUT))
    secs = ["Introdução", "Referencial teórico", "Método", "Resultados", "Discussão", "Considerações finais"]
    html = [f"<h1>{art['title']}</h1><p class='aut'>{art['authors'].replace(';', ',')}</p>"
            f"<p class='rev'>{art['journal']}, v. 12, n. 3, {art['year']}</p>"
            "<p class='res'><b>Resumo.</b> Este estudo investiga como estudantes de graduação e pós-graduação leem "
            "textos acadêmicos e quais estratégias de anotação se associam a melhor compreensão. Participaram 214 "
            "estudantes de três universidades. Os resultados indicam que resumos próprios, perguntas ao texto e "
            "mapas conceituais superam o simples sublinhado. <b>Palavras-chave:</b> "
            + "; ".join(art["kw"]) + ".</p>"]
    n = 0
    target = art["pages"]
    for s_i, sec in enumerate(secs):
        html.append(f"<h2>{s_i + 1}. {sec}</h2>")
        reps = 3 if art.get("main") else 1
        for _ in range(reps):
            for k in range(2):
                html.append(f"<p>{LOREM[(n + k) % len(LOREM)]} {LOREM[(n + k + 2) % len(LOREM)]}</p>")
            n += 1
        if art.get("main") and sec == "Resultados":
            html.append("<p class='fig'><img src='_grafico.png' width='380'/><br/>Figura 1. Retenção média "
                        "após uma semana, conforme a estratégia de leitura (n = 214).</p>")
    html.append("<h2>Referências</h2><p>MOREIRA, A. B. <i>Ler para aprender</i>. São Paulo: Exemplo, 2018.</p>"
                "<p>LOPES, C. H. O fichamento na pós-graduação. <i>Cadernos de Pesquisa</i>, v. 4, 2019.</p>")
    story = pymupdf.Story("".join(html), user_css=CSS, archive=arch)
    w = pymupdf.DocumentWriter(str(OUT / art["file"]))
    mb = pymupdf.paper_rect("a4")
    where = mb + (62, 62, -62, -62)
    pages = 0
    more = True
    while more:
        dev = w.begin_page(mb)
        more, _ = story.place(where)
        story.draw(dev)
        w.end_page()
        pages += 1
    w.close()
    doc = pymupdf.open(str(OUT / art["file"]))
    doc.set_metadata({"title": art["title"], "author": art["authors"]})
    for i, pg in enumerate(doc):
        pg.insert_text((mb.width / 2 - 8, mb.height - 30), str(i + 1), fontsize=9, color=(0.4, 0.4, 0.4))
    doc.save(str(OUT / ("_" + art["file"])))
    doc.close()
    (OUT / ("_" + art["file"])).replace(OUT / art["file"])
    return pages


if __name__ == "__main__":
    OUT = Path(sys.argv[1])
    OUT.mkdir(parents=True, exist_ok=True)
    app = QGuiApplication(["x", "-platform", "offscreen"])
    for a in ARTICLES:
        print(a["file"], build(a))
    (OUT / "_grafico.png").unlink()
