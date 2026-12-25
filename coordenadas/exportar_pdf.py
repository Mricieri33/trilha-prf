"""Gera o PDF do resumo inteligente (mesmo padrão aprovado: pegadinhas, decorar, tabelas, dúvidas, fonte)."""
import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

VEREDITOS = {"confere": "Confere com a lei", "erro_gran": "Erro do Gran",
             "informacao_antiga": "Informação antiga", "a_confirmar": "A confirmar"}


def _limpa(t: str) -> str:
    return escape(t.replace("\u2011", "-").replace("\u2013", "-").replace("\u2192", "->"))


def gerar_bytes(r: dict) -> bytes:
    ss = getSampleStyleSheet()
    corpo = ParagraphStyle("corpo", parent=ss["BodyText"], fontSize=9.5, leading=12.5)
    cel = ParagraphStyle("cel", parent=corpo, fontSize=9, leading=11.5)
    cab = ParagraphStyle("cab", parent=cel, fontName="Helvetica-Bold", textColor=colors.white)
    h1 = ParagraphStyle("h1", parent=ss["Heading1"], fontSize=17, spaceAfter=6)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=12.5, spaceBefore=10, spaceAfter=4)
    peq = ParagraphStyle("peq", parent=corpo, fontSize=8.5, textColor=colors.HexColor("#555555"))

    def P(t, e=corpo):
        return Paragraph(_limpa(t), e)

    def tabela(cabecalho, linhas, larguras):
        dados = [[P(c, cab) for c in cabecalho]] + [[P(c, cel) for c in lin] for lin in linhas]
        t = Table(dados, colWidths=larguras, repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f3a5f")),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#b8c0cc")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f5f8")]),
        ]))
        return t

    larg = A4[0] - 3.6 * cm
    s = [P(r["titulo"] + ": resumo de estudo", h1), P(r["nota"], peq), P("Pegadinhas: item, gabarito e motivo", h2)]
    linhas = []
    for it in r["pegadinhas"]:
        frente = it["frente"].replace("Certo ou Errado? ", "")
        linhas.append([frente, it["gabarito"].capitalize(), it["motivo"] + " (" + it["fonte"] + ")"])
    s.append(tabela(["Se a questão diz...", "Gabarito", "Por quê"], linhas, [larg * .42, larg * .13, larg * .45]))

    s.append(P("Decorar", h2))
    s.append(ListFlowable([ListItem(P(it["frente"] + " " + it["gabarito"], corpo), leftIndent=12) for it in r["decorar"]],
                          bulletType="bullet", start="-", leftIndent=12))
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
        s.append(ListFlowable([ListItem(P(i), leftIndent=12) for i in lst["itens"]], bulletType="bullet", start="-", leftIndent=12))

    s.append(P("Itens em dúvida: antes e agora", h2))
    s.append(tabela(["Item", "Antes (suas notas)", "Agora (texto oficial)", "Situação"],
                    [[d["item"], d["antes"], d["agora"], d["situacao"]] for d in r["duvidas"]],
                    [larg * .17, larg * .2, larg * .43, larg * .2]))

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
    s.append(Paragraph(_limpa("Fonte: ") + f'<link href="{escape(f["url"])}" color="blue">{_limpa(f["texto"])}</link>'
                       + _limpa(f", lido em {f['lido_em']}. {f['lidos_em_resumo']}"), peq))
    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm, topMargin=1.6 * cm,
                      bottomMargin=1.6 * cm, title=r["titulo"], author="Coordenadas").build(s)
    return buf.getvalue()
