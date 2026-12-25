"""Backup local: cópias datadas dos dados do aluno numa pasta dentro do projeto (backup/).

- Os dados vivem em dados/ (um arquivo por perfil). Cada backup é uma pasta com cópia desses arquivos.
- Automático: ao abrir o app e depois de salvar (no máximo 1 a cada 5 minutos). Manual: botão na tela Backup.
- Guarda os últimos 30; os mais antigos saem sozinhos. Restaurar faz antes um backup de segurança do estado atual.
- Tudo fica na máquina da pessoa: nada vai para a internet.
"""
import os
import re
import shutil
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

MANTER = 30
INTERVALO_AUTO = 300  # segundos entre backups automáticos
_trava = threading.RLock()
_ultimo_auto = None  # None = ainda não fez nenhum backup automático nesta execução
ID_VALIDO = re.compile(r"^\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}(-\d+)?-[a-z-]+$")


def pasta_dados() -> Path:
    from .estado import pasta_dados as pd
    return pd()


def pasta_backup() -> Path:
    env = os.environ.get("COORDENADAS_BACKUP")
    if env:
        p = Path(env)
    elif os.environ.get("COORDENADAS_DADOS"):
        p = pasta_dados() / "backup"
    else:
        p = pasta_dados().parent / "backup"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _arquivos_dados() -> list:
    return sorted(pasta_dados().glob("diario_*.json"))


def criar(motivo: str = "manual"):
    """Copia os arquivos de dados para backup/<data>_<hora>-<motivo>/. Retorna o id, ou None se não há dados."""
    motivo = re.sub(r"[^a-z-]", "", motivo.lower()) or "manual"
    with _trava:
        arquivos = _arquivos_dados()
        if not arquivos:
            return None
        base = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        raiz = pasta_backup()
        nome, n = f"{base}-{motivo}", 1
        while (raiz / nome).exists():
            n += 1
            nome = f"{base}-{n}-{motivo}"
        tmp = Path(tempfile.mkdtemp(dir=str(raiz), prefix=".tmp-"))
        for a in arquivos:
            shutil.copy2(a, tmp / a.name)
        os.replace(tmp, raiz / nome)
        _rotacionar()
        return nome


def _rotacionar() -> None:
    itens = sorted(d for d in pasta_backup().iterdir() if d.is_dir() and ID_VALIDO.match(d.name))
    for antigo in itens[:-MANTER]:
        shutil.rmtree(antigo, ignore_errors=True)


def automatico() -> None:
    """Chamado depois de cada salvamento: faz backup se o último automático tem mais de 5 minutos."""
    global _ultimo_auto
    agora = time.monotonic()
    if _ultimo_auto is not None and agora - _ultimo_auto < INTERVALO_AUTO:
        return
    _ultimo_auto = agora
    try:
        criar("auto")
    except OSError:
        pass  # backup é extra: nunca pode impedir o salvamento


def listar() -> list:
    itens = []
    for d in sorted((x for x in pasta_backup().iterdir() if x.is_dir() and ID_VALIDO.match(x.name)), reverse=True):
        arqs = list(d.glob("diario_*.json"))
        data, hora = d.name[:10], d.name[11:19].replace("-", ":")
        itens.append({"id": d.name, "data": data, "hora": hora, "motivo": d.name.rsplit("-", 1)[-1],
                      "arquivos": len(arqs), "bytes": sum(a.stat().st_size for a in arqs)})
    return itens


def restaurar(bid: str) -> dict:
    if not ID_VALIDO.match(bid):
        raise ValueError("backup inválido")
    origem = pasta_backup() / bid
    if not origem.is_dir():
        raise KeyError("backup não encontrado")
    with _trava:
        seguranca = criar("antes-de-restaurar")
        n = 0
        for a in origem.glob("diario_*.json"):
            fd, tmp = tempfile.mkstemp(dir=str(pasta_dados()), suffix=".tmp")
            os.close(fd)
            shutil.copy2(a, tmp)
            os.replace(tmp, pasta_dados() / a.name)
            n += 1
        return {"restaurados": n, "seguranca": seguranca}


def recuperar(pid: str, arq: Path) -> dict:
    """Arquivo de dados ilegível: guarda a cópia ruim e volta o backup mais recente (ou começa vazio)."""
    import json
    with _trava:
        ruim = arq.with_name(arq.name + f".corrompido-{int(time.time())}")
        try:
            shutil.copy2(arq, ruim)
        except OSError:
            pass
        for item in listar():
            c = pasta_backup() / item["id"] / arq.name
            if c.exists():
                try:
                    dados = json.loads(c.read_text(encoding="utf-8"))
                except (json.JSONDecodeError, OSError):
                    continue
                shutil.copy2(c, arq)
                return dados
        return {}
