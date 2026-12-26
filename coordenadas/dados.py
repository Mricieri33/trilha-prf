"""Carrega os dados embutidos no pacote (perfis e resumos). Nada é importado à mão."""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent / "dados"
_cache = {}


def _assinatura(arquivos) -> tuple:
    return tuple((str(a), a.stat().st_mtime_ns, a.stat().st_size) for a in arquivos)


def _carregar(chave, arquivos, montar):
    """Guarda em memória, mas relê sozinho quando um arquivo muda (ex.: depois de um git pull),
    para o conteúdo novo valer sem precisar reiniciar o servidor."""
    arquivos = list(arquivos)
    sig = _assinatura(arquivos)
    antigo = _cache.get(chave)
    if antigo and antigo[0] == sig:
        return antigo[1]
    valor = montar()
    _cache[chave] = (sig, valor)
    return valor


def perfis() -> dict:
    arq = RAIZ / "perfis.json"
    return _carregar("perfis", [arq], lambda: {p["id"]: p for p in json.loads(arq.read_text(encoding="utf-8"))})


def resumos() -> dict:
    arquivos = sorted((RAIZ / "resumos").glob("*.json"))

    def montar():
        saida = {}
        for arq in arquivos:
            r = json.loads(arq.read_text(encoding="utf-8"))
            saida[r["id"]] = r
        return saida
    return _carregar("resumos", arquivos, montar)


def perfil(pid: str) -> dict:
    try:
        return perfis()[pid]
    except KeyError:
        raise KeyError(f"perfil desconhecido: {pid}")


def resumo(rid: str) -> dict:
    try:
        return resumos()[rid]
    except KeyError:
        raise KeyError(f"resumo desconhecido: {rid}")
