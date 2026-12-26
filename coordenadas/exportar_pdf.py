"""Gera o PDF do resumo inteligente (mesmo padrão aprovado: pegadinhas, decorar, tabelas, dúvidas, fonte)."""
import io
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image, ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

# Cores do app (tema Noite): fundo escuro, destaque azul-esverdeado, texto claro.
FUNDO = colors.HexColor("#0a1112")
CARD = colors.HexColor("#121c1d")
CARD2 = colors.HexColor("#0f1819")
ACENTO = colors.HexColor("#3cc9bf")
SOFT = colors.HexColor("#123533")
BORDA = colors.HexColor("#213133")
TXT = colors.HexColor("#e6f1f0")
MUDO = colors.HexColor("#9db3b1")
ERRO = colors.HexColor("#f07f78")
ICONE = Path(__file__).parent / "web" / "icone-192.png"

VEREDITOS = {"confere": "Confere com a lei", "erro_gran": "Erro do Gran",
             "informacao_antiga": "Informação antiga", "a_confirmar": "A confirmar"}


def _fundo(canvas, doc):
    canvas.saveState()
    canvas.setFillColor(FUNDO)
    canvas.rect(0, 0, A4[0], A4[1], stroke=0, fill=1)
    canvas.restoreState()


def _limpa(t: str) -> str:
    return escape(t.replace("\u2011", "-").replace("\u2013", "-").replace("\u2192", "->"))


def gerar_bytes(r: dict) -> bytes:
    ss = getSampleStyleSheet()
    corpo = ParagraphStyle("corpo", parent=ss["BodyText"], fontSize=9.5, leading=12.5, textColor=TXT)
    cel = ParagraphStyle("cel", parent=corpo, fontSize=9, leading=11.5)
    cab = ParagraphStyle("cab", parent=cel, fontName="Helvetica-Bold", textColor=ACENTO)
    h1 = ParagraphStyle("h1", parent=ss["Heading1"], fontSize=18, leading=21, spaceAfter=2, textColor=TXT)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=12.5, spaceBefore=12, spaceAfter=4, textColor=ACENTO)
    peq = ParagraphStyle("peq", parent=corpo, fontSize=8.5, textColor=MUDO)

    def P(t, e=corpo):
        if t.startswith("<b><font"):  # marcação interna fixa (gabarito), já segura
            return Paragraph(t, e)
        return Paragraph(_limpa(t), e)

    def tabela(cabecalho, linhas, larguras):
        dados = [[P(c, cab) for c in cabecalho]] + [[P(c, cel) for c in lin] for lin in linhas]
        t = Table(dados, colWidths=larguras, repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), SOFT),
            ("LINEBELOW", (0, 0), (-1, 0), 1, ACENTO),
            ("INNERGRID", (0, 1), (-1, -1), 0.4, BORDA),
            ("BOX", (0, 0), (-1, -1), 0.6, BORDA),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [CARD, CARD2]),
        ]))
        return t

    larg = A4[0] - 3.6 * cm
    topo = Table([[Image(str(ICONE), 1.1 * cm, 1.1 * cm),
                   [P("Trilha PRF", ParagraphStyle("marca", parent=peq, fontName="Helvetica-Bold", textColor=ACENTO, fontSize=9)),
                    P(r["titulo"] + ": resumo de estudo", h1)]]], colWidths=[1.5 * cm, larg - 1.5 * cm])
    topo.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEBELOW", (0, 0), (-1, 0), 1.2, ACENTO),
                              ("BOTTOMPADDING", (0, 0), (-1, -1), 8), ("LEFTPADDING", (0, 0), (0, 0), 0)]))
    s = [topo, Spacer(1, 6), P(r["nota"], peq), P("Pegadinhas: item, gabarito e motivo", h2)]
    linhas = []
    for it in r["pegadinhas"]:
        frente = it["frente"].replace("Certo ou Errado? ", "")
        linhas.append([frente, "<b><font color=\"#f07f78\">" + _limpa(it["gabarito"].capitalize()) + "</font></b>", it["motivo"] + " (" + it["fonte"] + ")"])
    s.append(tabela(["Se a questão diz...", "Gabarito", "Por quê"], linhas, [larg * .42, larg * .13, larg * .45]))

    s.append(P("Decorar", h2))
    s.append(ListFlowable([ListItem(Paragraph("<b>" + _limpa(it["frente"]) + "</b> " + _limpa(it["gabarito"]), corpo), leftIndent=12) for it in r["decorar"]],
                          bulletType="bullet", start="-", leftIndent=12, bulletColor=ACENTO))
    for t in r["tabelas"]:
        s.append(P(t["titulo"], h2))
        if t["nota"]:
            s.append(P(t["nota"]))
        n = len(t["colunas"])
        s.append(tabela(t["colunas"], t["linhas"], [larg / n] * n))
        if t["rodape"]:
            s.append(Spacer(1, 3)); s.append(P(t["rodape"]))
    for lst in r["listas"]:
        s.append(P(lst["titulo"], h2))
        s.append(ListFlowable([ListItem(P(i), leftIndent=12) for i in lst["itens"]], bulletType="bullet", start="-", leftIndent=12, bulletColor=ACENTO))

    s.append(P("Itens em dúvida: antes e agora", h2))
    s.append(tabela(["Item", "Antes (suas notas)", "Agora (texto oficial)", "Situação"],
                    [[d["item"], d["antes"], d["agora"], d["situacao"]] for d in r["duvidas"]],
                    [larg * .17, larg * .2, larg * .43, larg * .2]))

    if r["erros"]:
        s.append(P("Erros coletados no Gran: ficha de conferência", h2))
        linhas = []
        for e in r["erros"]:
            c = e["conferencia"]
            linhas.append([e["id"] + ": " + e["frente"].replace("Certo ou Errado? ", "") + " (" + e["fonte"] + ")",
                           e["gabarito"].capitalize(),
                           VEREDITOS.get(c["veredito"], c["veredito"]) + ". Referência: " + c["referencia"] + ". " + c["observacao"]
                           + " Gabarito do Gran: " + c["gabarito_gran"] + "."])
        s.append(tabela(["Questão", "Gabarito pela lei", "Conferência"], linhas, [larg * .4, larg * .12, larg * .48]))

    f = r["fonte"]
    s.append(Spacer(1, 8))
    s.append(Paragraph(_limpa("Fonte: ") + f'<link href="{escape(f["url"])}" color="#3cc9bf">{_limpa(f["texto"])}</link>'
                       + _limpa(f", lido em {f['lido_em']}. {f['lidos_em_resumo']}"), peq))
    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm, topMargin=1.6 * cm,
                      bottomMargin=1.6 * cm, title=r["titulo"], author="Coordenadas").build(s, onFirstPage=_fundo, onLaterPages=_fundo)
    return buf.getvalue()
