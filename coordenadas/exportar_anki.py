"""Gera o baralho Anki (.apkg) de um resumo: pegadinhas, o que decorar e erros do Gran.
Os identificadores dos cartões são fixos: importar de novo atualiza, não duplica."""
import hashlib
import html
import re
import tempfile
from pathlib import Path

import genanki

MODEL_ID = 1750331900

CSS = """
.card { font-family: Arial, sans-serif; font-size: 18px; text-align: left; }
.meta { font-size: 12px; opacity: .65; margin-bottom: 8px; }
.gab { font-weight: bold; font-size: 20px; margin: 8px 0; }
.mot { margin: 8px 0; }
"""

MODELO = genanki.Model(
    MODEL_ID, "PRF Resumo CTB",
    fields=[{"name": "Frente"}, {"name": "Verso"}, {"name": "Motivo"}, {"name": "Fonte"}, {"name": "Id"}],
    templates=[{
        "name": "Cartao 1",
        "qfmt": "<div class='meta'>{{Fonte}}</div><div class='q'>{{Frente}}</div>",
        "afmt": "{{FrontSide}}<hr id=answer><div class='gab'>{{Verso}}</div><div class='mot'>{{Motivo}}</div>",
    }],
    css=CSS,
)


def _esc(t: str) -> str:
    return html.escape(t, quote=False)


def _tag(t: str) -> str:
    return re.sub(r"\s+", "_", t.strip())


def _id_baralho(nome: str) -> int:
    return (1 << 30) + int(hashlib.sha1(nome.encode()).hexdigest()[:8], 16) % (1 << 30)


def _nota(ident, frente, verso, motivo, fonte, tags):
    return genanki.Note(
        model=MODELO,
        fields=[_esc(frente), _esc(verso), _esc(motivo), _esc(fonte), _esc(ident)],
        guid=genanki.guid_for("trilha-prf", ident),
        tags=[_tag(t) for t in tags],
    )


def montar(resumo: dict) -> tuple:
    nome = resumo["deck"]
    nome_erros = nome + "::Erros do Gran"
    deck = genanki.Deck(_id_baralho(nome), nome)
    erros = genanki.Deck(_id_baralho(nome_erros), nome_erros)
    n = 0
    # CTB mantém o prefixo antigo, para o Anki reconhecer as notas já importadas e só atualizá-las.
    prefixo = "ctb1a4" if resumo.get("id") == "ctb-art-1-4" else resumo.get("id", "resumo")
    etiqueta = resumo.get("tag", "CTB")
    for tipo, chave in (("pegadinha", "pegadinhas"), ("decorar", "decorar")):
        for it in resumo[chave]:
            ident = prefixo + ":" + tipo + ":" + hashlib.sha1(it["frente"].encode()).hexdigest()[:10]
            deck.add_note(_nota(ident, it["frente"], it["gabarito"], it["motivo"], it["fonte"],
                                ["PRF", etiqueta, tipo] + it["tags"]))
            n += 1
    for it in resumo["erros"]:
        conf = it["conferencia"]
        tags = ["PRF", etiqueta, "erro"] + it["tags"]
        if conf["veredito"] != "confere" or not conf.get("gabarito_conferido"):
            tags.append("conferir-gabarito")
        erros.add_note(_nota("gran:" + it["id"], it["frente"], it["gabarito"], it["motivo"], it["fonte"], tags))
        n += 1
    return genanki.Package([deck, erros] if resumo["erros"] else [deck]), n


def gerar(resumo: dict, destino: Path) -> int:
    pacote, n = montar(resumo)
    pacote.write_to_file(str(destino))
    return n


def gerar_bytes(resumo: dict) -> tuple:
    with tempfile.TemporaryDirectory() as d:
        arq = Path(d) / "baralho.apkg"
        n = gerar(resumo, arq)
        return arq.read_bytes(), n
