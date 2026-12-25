"""Pasta local de arquivos: PDFs e flashcards Anki guardados no projeto, por matéria e tema.

- Fica em arquivos/ ao lado de dados/ e backup/ (COORDENADAS_ARQUIVOS troca o local).
- Estrutura: arquivos/PDFs/<Matéria>/<Tema> - Resumo.pdf e arquivos/FLASHCARDS/<Matéria>/<Tema> - Flashcards.apkg
- Os arquivos são gerados ao abrir o app, ao baixar e pelo botão "Atualizar arquivos".
- Tudo na máquina da pessoa. Pasta ignorada pelo Git (dá para gerar de novo a qualquer hora).
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from datetime import datetime
from pathlib import Path

from . import dados, exportar_anki, exportar_pdf

_trava = threading.RLock()
TIPOS = {"pdf": "Resumo.pdf", "apkg": "Flashcards.apkg"}
SUBPASTAS = {"pdf": "PDFs", "apkg": "FLASHCARDS"}


def pasta_arquivos() -> Path:
    env = os.environ.get("COORDENADAS_ARQUIVOS")
    if env:
        p = Path(env)
    elif os.environ.get("COORDENADAS_DADOS"):
        p = Path(os.environ["COORDENADAS_DADOS"]) / "arquivos"
    else:
        p = Path(__file__).resolve().parent.parent / "arquivos"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _nome(texto: str) -> str:
    """Nome seguro para arquivo: só letras, números, espaço, ponto, sublinhado e hífen."""
    t = re.sub(r"[ºª°]", "", texto)
    t = re.sub(r"[^\w .\-]", " ", t)
    t = re.sub(r"\s+", " ", t).strip(" .")
    return t or "Sem nome"


def caminho(resumo: dict, tipo: str) -> Path:
    return pasta_arquivos() / SUBPASTAS[tipo] / _nome(resumo["materia"]) / f"{_nome(resumo['titulo'])} - {TIPOS[tipo]}"


def pasta(qual: str) -> Path:
    """qual: raiz | pdfs | flashcards. Cria a pasta se ainda não existir."""
    mapa = {"raiz": pasta_arquivos(), "pdfs": pasta_arquivos() / SUBPASTAS["pdf"], "flashcards": pasta_arquivos() / SUBPASTAS["apkg"]}
    if qual not in mapa:
        raise ValueError("pasta inválida")
    mapa[qual].mkdir(parents=True, exist_ok=True)
    return mapa[qual]


def abrir(qual: str) -> Path:
    """Abre a pasta no gerenciador de arquivos do computador (só as pastas fixas acima)."""
    p = pasta(qual)
    if sys.platform.startswith("win"):
        os.startfile(str(p))  # noqa: S606
    else:
        cmd = ["open", str(p)] if sys.platform == "darwin" else ["xdg-open", str(p)]
        try:
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        except FileNotFoundError:
            raise OSError("não encontrei como abrir pastas neste computador; abra o caminho mostrado na tela")
    return p


def _migrar_layout_antigo():
    """Versão anterior guardava em arquivos/<Matéria>/. Move para PDFs/ e FLASHCARDS/ sem apagar nada."""
    raiz = pasta_arquivos()
    for mat in [d for d in raiz.iterdir() if d.is_dir() and d.name not in SUBPASTAS.values()]:
        for arq in list(mat.glob("*")):
            if arq.suffix in (".pdf", ".apkg") and arq.is_file():
                novo = raiz / (SUBPASTAS["pdf"] if arq.suffix == ".pdf" else SUBPASTAS["apkg"]) / mat.name / arq.name
                novo.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(arq), str(novo))
        try:
            mat.rmdir()  # só remove se ficou vazia
        except OSError:
            pass


def _gravar(destino: Path, corpo: bytes):
    destino.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(destino.parent), prefix=".tmp-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(corpo)
        os.replace(tmp, destino)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def salvar(resumo: dict, tipo: str, corpo: bytes | None = None) -> Path:
    """Grava (ou regrava) um arquivo na pasta. Se o conteúdo já foi gerado, passe em corpo."""
    if corpo is None:
        corpo = exportar_pdf.gerar_bytes(resumo) if tipo == "pdf" else exportar_anki.gerar_bytes(resumo)[0]
    destino = caminho(resumo, tipo)
    with _trava:
        _gravar(destino, corpo)
    return destino


def atualizar_todos() -> int:
    """Gera PDF e APKG de todos os resumos. Retorna quantos arquivos foram gravados."""
    n = 0
    _migrar_layout_antigo()
    pasta("pdfs"), pasta("flashcards")
    for r in dados.resumos().values():
        for tipo in TIPOS:
            salvar(r, tipo)
            n += 1
    return n


def listar() -> list:
    raiz = pasta_arquivos()
    itens = []
    for arq in sorted(raiz.rglob("*")):
        if not arq.is_file() or arq.name.startswith("."):
            continue
        st = arq.stat()
        itens.append({"materia": arq.parent.name, "pasta": str(arq.parent.relative_to(raiz)), "nome": arq.name,
                      "tipo": "PDF" if arq.suffix == ".pdf" else "Anki (APKG)",
                      "bytes": st.st_size,
                      "data": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
                      "caminho": str(arq.relative_to(raiz))})
    return itens
