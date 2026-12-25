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


def efetivos(diario: list, estado: dict) -> dict:
    """Acertos já corrigidos pelo reforço: quem refez as erradas e acertou passa a contar como acerto no Diário.

    Os acertos do reforço (só podem vir de questões que estavam erradas) entram na matéria e no dia do reforço,
    distribuídos pelas linhas até o limite das erradas de cada linha. Retorna {"<idx>": {"acertos", "bonus"}}.
    """
    salvos = estado.get("reforcos", {})
    grupos = {}
    for idx, linha in enumerate(diario):
        e = estado.get(str(idx), {})
        if e.get("questoes"):
            grupos.setdefault((linha["dia"], linha.get("materia", "")), []).append(idx)
    saida = {}
    for (dia, materia), idxs in grupos.items():
        sobra = (salvos.get(f"{dia}|{materia}", {}).get("acertos") or 0)
        for idx in idxs:
            e = estado[str(idx)]
            erradas = e["questoes"] - (e.get("acertos") or 0)
            ganho = max(0, min(sobra, erradas))
            sobra -= ganho
            saida[str(idx)] = {"acertos": (e.get("acertos") or 0) + ganho, "bonus": ganho}
    return saida


def resumo_dias(diario: list, estado: dict) -> dict:
    """diario: linhas do perfil. estado: {"<idx>": {"questoes","acertos","obs"}}."""
    dias = {}
    ef = efetivos(diario, estado)
    for idx, linha in enumerate(diario):
        e = estado.get(str(idx), {})
        d = dias.setdefault(linha["dia"], {"dia": linha["dia"], "questoes": 0, "acertos": 0, "min_previstos": 0})
        d["min_previstos"] += linha["min_previstos"]
        if e.get("questoes"):
            d["questoes"] += e["questoes"]
            d["acertos"] += ef[str(idx)]["acertos"]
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


def chave_reforco(dia, materia) -> str:
    return f"{dia}|{materia}"


def reforcos(diario: list, coordenadas: list, estado: dict, baralhos: dict) -> list:
    """Reforço por matéria e dia: aparece quando o % da matéria no dia fica abaixo de 80%.

    baralhos: {matéria: nome do baralho no Anki}. Fecha quando os flashcards foram revistos
    e as questões refeitas chegaram a 80% ou mais. O estado do reforço fica em estado["reforcos"].
    """
    grupos = {}
    for idx, linha in enumerate(diario):
        e = estado.get(str(idx), {})
        if not e.get("questoes"):
            continue
        g = grupos.setdefault((linha["dia"], linha["materia"]), {"q": 0, "a": 0})
        g["q"] += e["questoes"]
        g["a"] += e.get("acertos") or 0
    salvos = estado.get("reforcos", {})
    lista = []
    for (dia, materia), g in sorted(grupos.items()):
        p = percentual(g["a"], g["q"])
        if p is None or p >= META:
            continue
        coord = next((c for c in coordenadas if c["dia"] == dia and c["materia"] == materia), None)
        sv = salvos.get(chave_reforco(dia, materia), {})
        q, a = sv.get("questoes"), sv.get("acertos")
        flash = bool(sv.get("flashcards"))
        leitura = bool(sv.get("leitura"))
        baralho = baralhos.get(materia)
        bonus = max(0, min(a or 0, g["q"] - g["a"]))
        depois = percentual(g["a"] + bonus, g["q"])
        # O reforço não tem % próprio: os acertos entram na matéria do dia e ele fecha quando o dia chega a 80%.
        feito = leitura and (flash or not baralho) and bool(q) and depois >= META
        faltam = max(0, -(-int(META * 100) * g["q"] // 100) - (g["a"] + bonus))
        lista.append({"dia": dia, "materia": materia, "percentual": p, "questoes": g["q"], "acertos": g["a"],
                      "erradas": g["q"] - g["a"], "refazer": g["q"] - g["a"], "caderno": coord.get("caderno", "") if coord else "",
                      "baralho": baralho, "flashcards": flash, "leitura": leitura, "material": coord.get("pdf", "") if coord else "", "novo_questoes": q, "novo_acertos": a,
                      "feito": feito, "bonus": bonus, "faltam": faltam, "restantes": g["q"] - g["a"] - bonus, "percentual_depois": depois})
    return lista
