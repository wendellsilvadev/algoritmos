"""Gera o relatório técnico com os CSVs e gráficos do benchmark."""

import argparse
import csv
from html import escape
from pathlib import Path

from matplotlib import get_data_path
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .benchmark import DEFAULT_OUTPUT

DEFAULT_REPORT = Path("output/pdf/relatorio-tecnico.pdf")
MARGIN = 42
INK = colors.HexColor("#222222")
MUTED = colors.HexColor("#4c4c4c")
WASH = colors.HexColor("#f2f2f2")
RULE = colors.HexColor("#d1d1d1")


def register_fonts() -> None:
    fonts = Path(get_data_path()) / "fonts" / "ttf"
    for alias, filename in {
        "Body": "DejaVuSans.ttf",
        "BodyBold": "DejaVuSans-Bold.ttf",
        "Mono": "DejaVuSansMono.ttf",
    }.items():
        pdfmetrics.registerFont(TTFont(alias, str(fonts / filename)))
    pdfmetrics.registerFontFamily("Body", normal="Body", bold="BodyBold")


def paragraph(text: str, kind: str = "body") -> Paragraph:
    font, size, leading, color, after = {
        "title": ("BodyBold", 22, 28, INK, 4),
        "section": ("BodyBold", 15, 20, INK, 7),
        "intro": ("Body", 11, 16, MUTED, 14),
        "body": ("Body", 10, 14.5, INK, 8),
        "caption": ("Body", 8.6, 12, MUTED, 7),
        "formula": ("Body", 10, 15, INK, 8),
        "cell": ("Body", 8, 12, INK, 0),
    }[kind]
    return Paragraph(text, ParagraphStyle(kind, fontName=font, fontSize=size, leading=leading,
                                           textColor=color, spaceAfter=after))


def number(value: str | int) -> str:
    return f"{int(value):,}".replace(",", ".")


def table(headers: list[str], rows: list[list], widths: list[int]) -> Table:
    grid = Table([headers, *rows], colWidths=widths, hAlign="LEFT", repeatRows=1)
    grid.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), WASH),
        ("FONTNAME", (0, 0), (-1, 0), "BodyBold"),
        ("TEXTCOLOR", (0, 0), (-1, 0), INK),
        ("FONTNAME", (0, 1), (-1, -1), "Body"),
        ("TEXTCOLOR", (0, 1), (-1, -1), INK),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("LINEBELOW", (0, 0), (-1, 0), 0.5, RULE),
        ("LINEBELOW", (0, -1), (-1, -1), 0.5, RULE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return grid


def footer(canvas, document) -> None:
    canvas.setFillColor(MUTED)
    canvas.setFont("Body", 8)
    canvas.drawRightString(A4[0] - MARGIN, 26, str(document.page))


def implementation() -> list:
    return [
        paragraph("Busca de código no GitHub", "title"),
        paragraph("Comparação entre busca ingênua e KMP", "intro"),
        paragraph("Implementação", "section"),
        paragraph("O comando <font face='Mono'>add</font> clona o ramo padrão com <font face='Mono'>--depth=1</font> "
                  "e só grava no SQLite se o clone terminar com sucesso. O cadastro usa "
                  "<font face='Mono'>proprietário/repositório</font> em minúsculas como chave. "
                  "<font face='Mono'>list</font> lê esse cadastro e <font face='Mono'>search</font> trabalha com as cópias locais."),
        paragraph("A lista vem de <font face='Mono'>git ls-files --stage -z</font>. O programa lê os arquivos regulares "
                  "em UTF-8 e ignora links, submódulos, entradas sob <font face='Mono'>.git</font> e arquivos com NUL, "
                  "UTF-8 inválido ou erro de leitura. Se um repositório perder o índice, os demais ainda são pesquisados."),
        paragraph("Cada arquivo começa com o estado de busca zerado. A CLI recebe as posições em ordem, "
                  "conta linhas e colunas a partir de 1 e imprime o conteúdo da linha. Uma coluna equivale a um ponto de "
                  "código Unicode. A busca preserva caixa, espaços e pontuação, aceita sobreposições e rejeita padrões "
                  "vazios ou com quebras de linha."),
    ]


def complexity() -> list:
    return [
        paragraph("Complexidade", "section"),
        paragraph("Para um padrão de comprimento m e k arquivos de comprimentos n<sub>i</sub>, o corpus tem "
                  "N = Σ n<sub>i</sub> caracteres. Seja z o número de ocorrências."),
        paragraph("<b>Ingênuo.</b> Há max(0, n<sub>i</sub> − m + 1) alinhamentos por arquivo. Se texto e padrão "
                  "forem feitos do mesmo caractere, cada alinhamento exige m testes. Somando a validação do padrão e "
                  "uma verificação por arquivo, o pior caso é dado pela expressão abaixo. O núcleo usa O(1) de "
                  "memória auxiliar e devolve as posições uma a uma."),
        paragraph("Θ(m + k + m · Σ max(0, n<sub>i</sub> − m + 1)) ⊆ O(m + k + mN)", "formula"),
        paragraph("<b>KMP.</b> A tabela guarda, para cada prefixo do padrão, o tamanho do maior prefixo próprio "
                  "que também é seu sufixo. A cada falha, a tabela reduz o comprimento do prefixo já casado. O número "
                  "de reduções fica limitado pelo de avanços, tanto na construção quanto na busca. A tabela leva Θ(m) "
                  "em tempo e memória. A consulta a calcula uma vez. Refazê-la por arquivo custaria Θ(km). Por arquivo, "
                  "a busca mantém O(1) de estado e leva Θ(n<sub>i</sub>) se o padrão couber. Depois de um acerto, "
                  "a tabela permite retomar a busca sem perder sobreposições. Para I = {i : n<sub>i</sub> ≥ m}, "
                  "o tempo no pior caso é"),
        paragraph("Θ(m + k + Σ<sub>i ∈ I</sub> n<sub>i</sub>) ⊆ O(m + k + N)", "formula"),
        paragraph("<b>Leitura e saída.</b> Além de listar o índice e verificar os caminhos, o programa lê e decodifica "
                  "os arquivos em tempo linear nos bytes lidos. Localizar linha e coluna em ordem custa O(N + z). "
                  "Imprimir custa Θ(Q), onde Q inclui caminhos, posições, linhas repetidas e totais. "
                  "A CLI mantém os metadados, um arquivo e uma linha por vez e imprime as ocorrências à medida que as encontra."),
    ]


def methodology(corpus: list[dict], comparisons: list[dict]) -> list:
    rows = []
    for repo in corpus:
        url = escape(repo["url"], quote=True)
        rows.append([
            paragraph(f"<b>{escape(repo['identifier'])}</b><br/><link href='{url}'>"
                      f"<font size='7'>{url}</font></link>", "cell"),
            paragraph(f"<link href='{url}/commit/{repo['commit']}'>"
                      f"<font face='Mono' size='7'>{repo['commit']}</font></link>", "cell"),
            number(repo["files"]), number(repo["ignored"]), number(repo["characters"]),
        ])
    patterns = {row["configuration"]: f"<font face='Mono'>{escape(repr(row['pattern']))}</font>"
                for row in comparisons}
    first, second, third = (escape(repo["identifier"]) for repo in corpus)
    return [
        paragraph("Experimento", "section"),
        paragraph("O script baixa os commits abaixo e confere cada hash com <font face='Mono'>git rev-parse HEAD</font>. "
                  "A leitura segue as mesmas regras da ferramenta. A contagem de caracteres inclui as quebras de linha."),
        table(["Repositório público", "Commit", "Arq.", "Ign.", "Caracteres"], rows, [155, 189, 43, 44, 68]),
        Spacer(1, 5),
        paragraph("Arq. = arquivos pesquisados. Ign. = entradas versionadas ignoradas.", "caption"),
        paragraph(f"<b>Série N.</b> N1 usa {first}, N2 acrescenta {second} e N3 acrescenta {third}. "
                  f"As três procuram {patterns['N1']}, incluindo o espaço final."),
        paragraph(f"<b>Série m.</b> M1, M2 e M3 usam os três repositórios e procuram {patterns['M1']}, "
                  f"{patterns['M2']} e {patterns['M3']}. A1 usa o mesmo corpus e procura {patterns['A1']}."),
        paragraph("Cada teste de igualdade ou desigualdade entre caracteres soma uma comparação. O script conta "
                  "a preparação e a busca separadamente. Para cada arquivo, confere a lista inteira de posições "
                  "dos dois algoritmos."),
    ]


def measurements(rows: list[dict]) -> list:
    fields = ("characters", "files", "m", "occurrences", "naive_preprocessing", "naive_search",
              "kmp_preprocessing", "kmp_search")
    grid = [[row["configuration"], *(number(row[field]) for field in fields)] for row in rows]
    return [
        paragraph("Contagens", "section"),
        table(["ID", "N", "k", "m", "z", "Ing. pré", "Ing. busca", "KMP pré", "KMP busca"],
              grid, [34, 75, 35, 30, 62, 57, 75, 56, 75]),
        Spacer(1, 5),
        paragraph("N = caracteres do corpus. k = arquivos. m = caracteres do padrão. z = ocorrências. "
                  "Ing. = busca ingênua. Pré = comparações no pré-processamento.", "caption"),
        paragraph(f"As posições coincidiram nas {len(rows)} consultas. Para repetir o experimento, rode "
                  "<font face='Mono'>python -m experimentos.benchmark</font>. O README tem os comandos para gerar "
                  "os gráficos e rodar os testes."),
    ]


def discussion(directory: Path, rows: list[dict]) -> list:
    values = {row["configuration"]: row for row in rows}
    full = values["N3"]
    savings = int(full["naive_search"]) - int(full["kmp_search"])
    percent = f"{100 * savings / int(full['naive_search']):.2f}".replace(".", ",")
    added_characters = int(values["N2"]["characters"]) - int(values["N1"]["characters"])
    absent = values["A1"]
    extra = int(absent["kmp_search"]) - int(absent["naive_search"])
    naive_drop = int(values["M2"]["naive_search"]) - int(values["M3"]["naive_search"])
    kmp_increase = int(values["M3"]["kmp_search"]) - int(values["M2"]["kmp_search"])
    return [
        paragraph("O que mudou nas contagens", "section"),
        Image(str(directory / "curva_N.png"), width=498, height=498 * 4.25 / 8.6),
        paragraph("Figura 1. Comparações na busca por tamanho de corpus. Embaixo, a diferença entre KMP e ingênuo.", "caption"),
        paragraph(f"Com o padrão de sete caracteres, as duas curvas cresceram quase juntas. Em N3, "
                  f"o KMP fez {number(savings)} comparações a menos na busca ({percent}%) e "
                  f"{number(full['kmp_preprocessing'])} na preparação. O salto de N1 para N2 vem do segundo "
                  f"repositório, que acrescentou {number(added_characters)} caracteres."),
        Image(str(directory / "curva_m.png"), width=498, height=498 * 4.25 / 8.6),
        paragraph("Figura 2. Comparações na busca por comprimento do padrão no corpus completo.", "caption"),
        paragraph(f"Com um caractere, os dois fazem um teste por posição. De M2 para M3, o ingênuo fez "
                  f"{number(naive_drop)} testes a menos e o KMP fez {number(kmp_increase)} a mais. Um padrão mais longo "
                  "deixa menos alinhamentos válidos para o ingênuo, e a frequência do padrão também caiu nessa série."),
        paragraph(f"Na consulta ausente, o KMP fez {number(extra)} comparações a mais na busca e "
                  f"{number(absent['kmp_preprocessing'])} na preparação. O ingênuo para no primeiro erro de cada "
                  "alinhamento e só testa onde o padrão cabe. Com prefixos repetidos, ele pode comparar o mesmo "
                  "trecho em vários alinhamentos. O KMP usa a tabela para reaproveitar essas comparações."),
    ]


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_OUTPUT, help="diretório dos CSVs e gráficos")
    parser.add_argument("--output", type=Path, default=DEFAULT_REPORT, help="arquivo PDF de saída")
    args = parser.parse_args()
    register_fonts()
    corpus = read_csv(args.data / "corpus.csv")
    comparisons = read_csv(args.data / "comparacoes.csv")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    document = SimpleDocTemplate(str(args.output), pagesize=A4, topMargin=46, bottomMargin=49,
                                 leftMargin=MARGIN, rightMargin=MARGIN,
                                 title="Busca de código no GitHub", subject="Busca ingênua e KMP")
    document.build([
        *implementation(), *complexity(), PageBreak(), *methodology(corpus, comparisons), *measurements(comparisons),
        PageBreak(), *discussion(args.data, comparisons),
    ], onFirstPage=footer, onLaterPages=footer)
    print(f"Relatório em {args.output}.")


if __name__ == "__main__":
    main()
