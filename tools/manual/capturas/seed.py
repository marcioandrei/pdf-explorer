"""Cria a biblioteca de exemplo (banco, pastas, tags, anotações e notas) para as capturas do manual."""
import json
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pymupdf

APP = Path(sys.argv[1])
SAMPLES = Path(sys.argv[2])
sys.path.insert(0, str(APP / "src"))

from pdfexplorer import paths  # noqa: E402
from pdfexplorer.db import Database  # noqa: E402
from pdfexplorer.note_panel import frontmatter, safe_name  # noqa: E402

shutil.rmtree(paths.BASE, ignore_errors=True)
paths.ensure_dirs()
db = Database()

sys.path.insert(0, str(Path(__file__).parent))
from make_samples import ARTICLES  # noqa: E402

ids = {}
for i, a in enumerate(ARTICLES):
    dst = paths.PDFS / a["file"]
    shutil.copy(SAMPLES / a["file"], dst)
    n = pymupdf.open(str(dst)).page_count
    pid, _ = db.add_pdf(dst, title=a["title"], authors=a["authors"], year=a["year"], pages=n)
    db.update_pdf(pid, journal=a["journal"], volume="12", issue="3", item_type="article",
                  page_range=f"{45 + 10 * i}-{45 + 10 * i + n}",
                  publisher="", doi=f"10.5555/exemplo.{a['year']}.{i + 1:03d}" if i % 3 == 0 else "",
                  abstract="Este estudo investiga como estudantes leem textos acadêmicos e quais estratégias de "
                           "anotação se associam a melhor compreensão." if a.get("main") else "")
    for t in a["kw"]:
        db.add_tag(pid, t)
    ids[a["file"]] = pid

folders = {
    "Tese · Capítulo 2": ("#3498db", ["leitura-academica-e-anotacao.pdf", "memoria-de-trabalho.pdf",
                                      "metacognicao-estudantes.pdf", "fichamento-revisao.pdf"]),
    "Metodologias ativas": ("#2ecc71", ["aprendizagem-ativa.pdf", "formacao-docente.pdf",
                                        "avaliacao-formativa.pdf"]),
    "Para ler": ("#e67e22", ["tecnologias-digitais.pdf", "avaliacao-formativa.pdf"]),
    "Referências da disciplina": ("#9b59b6", ["leitura-academica-e-anotacao.pdf", "aprendizagem-ativa.pdf"]),
}
for name, (color, files) in folders.items():
    fid = db.add_folder(name, color)
    db.add_to_folder(fid, [ids[f] for f in files])

# ---- anotações no PDF principal ----
main = ids["leitura-academica-e-anotacao.pdf"]
doc = pymupdf.open(str(paths.PDFS / "leitura-academica-e-anotacao.pdf"))
CATS = {"Importante": "#f1c40f", "Conceito": "#2ecc71", "Método": "#3498db", "Dúvida": "#e74c3c",
        "Citar": "#9b59b6"}


def rects_for(page, phrase):
    hits = doc[page].search_for(phrase)
    return [[round(r.x0, 1), round(r.y0, 1), round(r.x1, 1), round(r.y1, 1)] for r in hits]


def add(page, kind, geom, cat, text="", comment=""):
    return db.add_annotation(main, page, kind, geom, CATS[cat], cat, text, comment)


p0 = "estratégias que o leitor emprega durante a leitura"
add(0, "highlight", rects_for(0, p0)[:1], "Importante", p0)
p1 = "Estudantes que formulam perguntas, sublinham com critério"
add(0, "highlight", rects_for(0, p1)[:1], "Citar", p1)
p2 = "memória de trabalho tem capacidade limitada"
add(0, "highlight", rects_for(0, p2)[:1], "Conceito", p2, "Base para justificar o fichamento.")
p3 = "testes não paramétricos"
add(0, "underline", rects_for(0, p3)[:1], "Método", p3)
p4 = "concordância de 87% entre eles"
add(0, "highlight", rects_for(0, p4)[:1], "Dúvida", p4, "Qual índice de concordância? Kappa?")
add(0, "sticky", [548.0, 300.0], "Importante", "", "Comparar com Moreira (2018), cap. 3.")
# figura na página 5
fig = None
for b in doc[4].get_image_info():
    fig = b["bbox"]
if fig:
    add(4, "box", [[round(fig[0] - 4, 1), round(fig[1] - 4, 1), round(fig[2] + 4, 1), round(fig[3] + 4, 1)]],
        "Citar", "", "Figura 1 para a apresentação")
# um desenho à mão livre (seta) na página 1
y = 470
add(0, "draw", [[40, y], [52, y + 4], [56, y + 10], [52, y + 16], [40, y + 20]], "Dúvida")
for pg in (1, 2, 3):
    ph = "vinculação entre a nota e a página de origem"
    r = rects_for(pg, ph)
    if r:
        add(pg, "highlight", r[:1], "Importante", ph)
        break

# ---- notas ----
def link(pid, page, rect=None):
    u = f"pdfexplorer://open?pdf={pid}&page={page}"
    if rect:
        u += "&rect=" + ",".join(f"{v:.1f}" for v in rect)
    return u


def write_note(pid, body):
    row = db.pdf(pid)
    path = paths.NOTAS / f"{safe_name(row['title'])}.md"
    db.update_pdf(pid, note_file=paths.to_store(path))
    path.write_text(frontmatter(dict(row)) + body, encoding="utf-8")
    return path


# recorte da figura para a nota
if fig:
    clip = pymupdf.Rect(fig) + (-4, -4, 4, 4)
    pix = doc[4].get_pixmap(clip=clip, dpi=110)
    pix.save(str(paths.ANEXOS / "Estratégias de anotação e compreensão na leitura acadêmica_001.jpg"),
             output="jpg", jpg_quality=90)

d1 = (datetime.now() - timedelta(days=3)).strftime("%d/%m/%Y 14:20")
r0 = rects_for(0, p1)[0]
r2 = rects_for(0, p2)[0]
memo = db.pdf(ids["memoria-de-trabalho.pdf"])["title"]
body = f"""
# Estratégias de anotação e compreensão na leitura acadêmica

## Fichamento

**Referência:** MOREIRA, A. B.; LOPES, C. H. Estratégias de anotação e compreensão na leitura acadêmica. *Revista Brasileira de Educação Superior*, v. 12, n. 3, 2024.

**Objetivo do estudo:** verificar quais estratégias de anotação se associam a melhor compreensão.

> [!quote] [Citação (Moreira; Lopes, 2024, p. 1)]({link(main, 1, r0)})
> Estudantes que formulam perguntas, sublinham com critério e registram sínteses próprias retêm mais informação.

> [!note] [Conceito (Moreira; Lopes, 2024, p. 1)]({link(main, 1, r2)})
> A memória de trabalho tem capacidade limitada.
> Comentário: base para justificar o fichamento. Ver também [[{memo}]].

- [x] Ler a seção de método
- [ ] Conferir o índice de concordância (p. 1)
- [ ] Comparar com Moreira (2018)

🕒 **{d1}**

---

> [!figure] [Área (Moreira; Lopes, 2024, p. 5)]({link(main, 5)})
> ![Figura 1](Anexos/Estrat%C3%A9gias%20de%20anota%C3%A7%C3%A3o%20e%20compreens%C3%A3o%20na%20leitura%20acad%C3%AAmica_001.jpg)

| Estratégia | Retenção |
|---|---|
| Sublinhar | 42% |
| Resumo próprio | 68% |
| Mapa conceitual | 81% |

"""
write_note(main, body)

# notas curtas nos outros PDFs, com ligações entre si (para o mapa)
links = {
    "memoria-de-trabalho.pdf": ["leitura-academica-e-anotacao.pdf", "metacognicao-estudantes.pdf"],
    "aprendizagem-ativa.pdf": ["formacao-docente.pdf", "avaliacao-formativa.pdf"],
    "fichamento-revisao.pdf": ["leitura-academica-e-anotacao.pdf"],
    "metacognicao-estudantes.pdf": ["aprendizagem-ativa.pdf"],
    "tecnologias-digitais.pdf": ["fichamento-revisao.pdf"],
}
for f, targets in links.items():
    row = db.pdf(ids[f])
    lines = [f"\n# {row['title']}\n", "Notas de leitura.\n"]
    for t in targets:
        lines.append(f"- Relaciona-se com [[{db.pdf(ids[t])['title']}]]")
    write_note(ids[f], "\n".join(lines) + "\n")

db.set_setting("startup_tabs", "blank")
db.con.commit()
print(json.dumps(ids))
shutil.copytree(APP / "ocr" / "tessdata", paths.OCR / "tessdata", dirs_exist_ok=True)
