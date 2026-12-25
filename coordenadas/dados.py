"""Carrega os dados embutidos no pacote (perfis e resumos). Nada é importado à mão."""
import json
from functools import lru_cache
from pathlib import Path

RAIZ = Path(__file__).resolve().parent / "dados"


@lru_cache(maxsize=None)
def perfis() -> dict:
    lista = json.loads((RAIZ / "perfis.json").read_text(encoding="utf-8"))
    return {p["id"]: p for p in lista}


@lru_cache(maxsize=None)
def resumos() -> dict:
    saida = {}
    for arq in sorted((RAIZ / "resumos").glob("*.json")):
        r = json.loads(arq.read_text(encoding="utf-8"))
        saida[r["id"]] = r
    return saida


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
