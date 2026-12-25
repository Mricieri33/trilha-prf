"""Guarda o que o aluno anota no Diário (questões, acertos, observação), um arquivo por perfil."""
import json
import os
import tempfile
import threading
from pathlib import Path

_trava = threading.Lock()
NIVEIS_VALIDOS = {"muito_facil", "facil", "medio", "dificil", "muito_dificil"}


def pasta_dados() -> Path:
    p = Path(os.environ.get("COORDENADAS_DADOS") or Path(__file__).resolve().parent.parent / "dados")
    p.mkdir(parents=True, exist_ok=True)
    return p


def _arquivo(pid: str) -> Path:
    if not pid.isalnum():
        raise ValueError("perfil inválido")
    return pasta_dados() / f"diario_{pid}.json"


def ler(pid: str) -> dict:
    arq = _arquivo(pid)
    if not arq.exists():
        return {}
    try:
        return json.loads(arq.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _inteiro(v, nome):
    if v in (None, ""):
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float, str)):
        raise ValueError(f"{nome} inválido")
    try:
        n = int(v)
    except (TypeError, ValueError):
        raise ValueError(f"{nome} inválido")
    if n < 0 or n > 1000:
        raise ValueError(f"{nome} deve ficar entre 0 e 1000")
    return n


def salvar_linha(pid: str, idx: int, total_linhas: int, corpo: dict) -> dict:
    if not 0 <= idx < total_linhas:
        raise ValueError("linha inexistente")
    questoes = _inteiro(corpo.get("questoes"), "questões")
    acertos = _inteiro(corpo.get("acertos"), "acertos")
    if acertos is not None and questoes is None:
        raise ValueError("informe as questões feitas antes dos acertos")
    if questoes is not None and acertos is not None and acertos > questoes:
        raise ValueError("acertos não pode ser maior que as questões feitas")
    agregados = _inteiro(corpo.get("agregados"), "agregados")
    if agregados:
        if not questoes:
            raise ValueError("informe as questões feitas antes dos erros refeitos")
        if agregados > questoes - (acertos or 0):
            raise ValueError("erros refeitos não pode passar das questões que você errou")
    nivel = corpo.get("nivel") or None
    if nivel is not None and nivel not in NIVEIS_VALIDOS:
        raise ValueError("nível inválido")
    obs = str(corpo.get("obs") or "")[:2000]
    with _trava:
        estado = ler(pid)
        estado[str(idx)] = {"questoes": questoes, "acertos": acertos, "agregados": agregados, "nivel": nivel, "obs": obs}
        arq = _arquivo(pid)
        fd, tmp = tempfile.mkstemp(dir=str(arq.parent), suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(estado, f, ensure_ascii=False, indent=1)
        os.replace(tmp, arq)
    return estado[str(idx)]


def salvar_reforco(pid: str, dia: int, materia: str, corpo: dict) -> dict:
    """Guarda o andamento do reforço de uma matéria num dia (flashcards revistos e questões refeitas)."""
    questoes = _inteiro(corpo.get("questoes"), "questões")
    acertos = _inteiro(corpo.get("acertos"), "acertos")
    if acertos is not None and questoes is None:
        raise ValueError("informe as questões refeitas antes dos acertos")
    if questoes is not None and acertos is not None and acertos > questoes:
        raise ValueError("acertos não pode ser maior que as questões refeitas")
    flash = corpo.get("flashcards")
    if not isinstance(flash, bool):
        raise ValueError("flashcards deve ser verdadeiro ou falso")
    leitura = corpo.get("leitura")
    if not isinstance(leitura, bool):
        raise ValueError("leitura deve ser verdadeiro ou falso")
    chave = f"{dia}|{materia}"
    with _trava:
        estado = ler(pid)
        estado.setdefault("reforcos", {})[chave] = {"leitura": leitura, "flashcards": flash, "questoes": questoes, "acertos": acertos}
        arq = _arquivo(pid)
        fd, tmp = tempfile.mkstemp(dir=str(arq.parent), suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(estado, f, ensure_ascii=False, indent=1)
        os.replace(tmp, arq)
    return estado["reforcos"][chave]


def distribuir_erros_refeitos(pid: str, diario: list, dia: int, materia: str, acertos) -> int:
    """Liga o reforço ao Diário: grava os acertos do reforço na coluna Erros refeitos da matéria no dia.

    Reparte pelas linhas da matéria (na ordem) até o limite das questões erradas de cada linha.
    Retorna quantos acertos foram gravados.
    """
    sobra = acertos or 0
    with _trava:
        estado = ler(pid)
        gravados = 0
        for idx, linha in enumerate(diario):
            if linha["dia"] != dia or linha.get("materia") != materia:
                continue
            e = estado.get(str(idx))
            if not e or not e.get("questoes"):
                continue
            erradas = e["questoes"] - (e.get("acertos") or 0)
            ganho = max(0, min(sobra, erradas))
            sobra -= ganho
            gravados += ganho
            e["agregados"] = ganho or None
        arq = _arquivo(pid)
        fd, tmp = tempfile.mkstemp(dir=str(arq.parent), suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(estado, f, ensure_ascii=False, indent=1)
        os.replace(tmp, arq)
    return gravados


def salvar_reforco_redacao(pid: str, dia: int, corpo: dict) -> dict:
    """Andamento do reforço de Redação: pontos de dificuldade, texto refeito e como ficou o novo texto."""
    for campo in ("revisado", "refeito"):
        if not isinstance(corpo.get(campo), bool):
            raise ValueError(f"{campo} deve ser verdadeiro ou falso")
    nr = corpo.get("nivel_refeito") or None
    if nr is not None and nr not in NIVEIS_VALIDOS:
        raise ValueError("nível inválido")
    if nr is not None and not corpo["refeito"]:
        raise ValueError("marque que refez o texto antes de avaliar o novo texto")
    pontos = str(corpo.get("pontos") or "")[:1000]
    chave = f"{dia}|Redação"
    with _trava:
        estado = ler(pid)
        estado.setdefault("reforcos", {})[chave] = {"revisado": corpo["revisado"], "refeito": corpo["refeito"],
                                                    "nivel_refeito": nr, "pontos": pontos}
        arq = _arquivo(pid)
        fd, tmp = tempfile.mkstemp(dir=str(arq.parent), suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(estado, f, ensure_ascii=False, indent=1)
        os.replace(tmp, arq)
    return estado["reforcos"][chave]
