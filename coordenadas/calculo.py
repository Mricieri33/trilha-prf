"""Cálculo do % de acertos por dia e na semana. Meta: 80%."""
META = 0.8


def percentual(acertos, questoes):
    if not questoes or questoes <= 0 or acertos is None:
        return None
    return acertos / questoes


def resultado(p):
    if p is None:
        return ""
    return "Meta atingida" if p >= META else "Repetir o trecho"


def resumo_dias(diario: list, estado: dict) -> dict:
    """diario: linhas do perfil. estado: {"<idx>": {"questoes","acertos","obs"}}."""
    dias = {}
    for idx, linha in enumerate(diario):
        e = estado.get(str(idx), {})
        d = dias.setdefault(linha["dia"], {"dia": linha["dia"], "questoes": 0, "acertos": 0, "min_previstos": 0})
        d["min_previstos"] += linha["min_previstos"]
        if e.get("questoes"):
            d["questoes"] += e["questoes"]
            d["acertos"] += e.get("acertos") or 0
    lista = []
    for dia in sorted(dias):
        d = dias[dia]
        p = percentual(d["acertos"], d["questoes"])
        d["percentual"] = p
        d["resultado"] = resultado(p)
        lista.append(d)
    q = sum(d["questoes"] for d in lista)
    a = sum(d["acertos"] for d in lista)
    p = percentual(a, q)
    semana = {"questoes": q, "acertos": a, "percentual": p, "resultado": resultado(p),
              "min_previstos": sum(d["min_previstos"] for d in lista)}
    return {"dias": lista, "semana": semana, "meta": META}
