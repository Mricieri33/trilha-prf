"""Pasta local de arquivos: PDFs e flashcards Anki guardados no projeto, por matéria e tema.

- Fica em arquivos/ ao lado de dados/ e backup/ (COORDENADAS_ARQUIVOS troca o local).
- Estrutura: arquivos/<Matéria>/<Tema> - Resumo.pdf e arquivos/<Matéria>/<Tema> - Flashcards.apkg
- Os arquivos são gerados ao abrir o app, ao baixar e pelo botão "Atualizar arquivos".
- Tudo na máquina da pessoa. Pasta ignorada pelo Git (dá para gerar de novo a qualquer hora).
"""
import os
import re
import tempfile
import threading
from datetime import datetime
from pathlib import Path

from . import dados, exportar_anki, exportar_pdf

_trava = threading.RLock()
TIPOS = {"pdf": "Resumo.pdf", "apkg": "Flashcards.apkg"}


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
    return pasta_arquivos() / _nome(resumo["materia"]) / f"{_nome(resumo['titulo'])} - {TIPOS[tipo]}"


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
        itens.append({"materia": arq.parent.name, "nome": arq.name,
                      "tipo": "PDF" if arq.suffix == ".pdf" else "Anki (APKG)",
                      "bytes": st.st_size,
                      "data": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
                      "caminho": str(arq.relative_to(raiz))})
    return itens
