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
    """Acertos do Diário já com os acertos agregados (vindos do reforço) que o aluno digitou em cada linha.

    O agregado só pode vir de questões que estavam erradas, então nunca passa de (questões - acertos) da linha.
    Retorna {"<idx>": {"acertos", "bonus"}}.
    """
    saida = {}
    for idx, _ in enumerate(diario):
        e = estado.get(str(idx), {})
        if not e.get("questoes"):
            continue
        base = e.get("acertos") or 0
        ganho = max(0, min(e.get("agregados") or 0, e["questoes"] - base))
        saida[str(idx)] = {"acertos": base + ganho, "bonus": ganho}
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

    baralhos: {matéria: nome do baralho no Anki}. As caixas de questões/acertos do reforço são só anotação:
    quem muda o Diário é a coluna "Agregados". Fecha com o PDF estudado, o dia a 80% ou mais e os flashcards revistos.
    """
    grupos = {}
    ef = efetivos(diario, estado)
    for idx, linha in enumerate(diario):
        e = estado.get(str(idx), {})
        if not e.get("questoes"):
            continue
        g = grupos.setdefault((linha["dia"], linha["materia"]), {"q": 0, "a": 0, "b": 0})
        g["q"] += e["questoes"]
        g["a"] += e.get("acertos") or 0
        g["b"] += ef[str(idx)]["bonus"]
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
        bonus = g["b"]
        depois = percentual(g["a"] + bonus, g["q"])
        # O reforço não tem % próprio: os acertos entram na matéria do dia e ele fecha quando o dia chega a 80%.
        feito = leitura and (flash or not baralho) and depois >= META
        faltam = max(0, -(-int(META * 100) * g["q"] // 100) - (g["a"] + bonus))
        lista.append({"dia": dia, "materia": materia, "percentual": p, "questoes": g["q"], "acertos": g["a"],
                      "erradas": g["q"] - g["a"], "refazer": g["q"] - g["a"], "caderno": coord.get("caderno", "") if coord else "",
                      "baralho": baralho, "flashcards": flash, "leitura": leitura, "material": coord.get("pdf", "") if coord else "", "novo_questoes": q, "novo_acertos": a,
                      "feito": feito, "bonus": bonus, "faltam": faltam, "restantes": g["q"] - g["a"] - bonus, "percentual_depois": depois})
    return lista


# Redação não tem gabarito: o aluno escolhe como foi o tema e cada nível vale um %.
NIVEIS = {"muito_facil": 1.0, "facil": 0.8, "medio": 0.6, "dificil": 0.4, "muito_dificil": 0.2}
NOMES_NIVEL = {"muito_facil": "Muito fácil", "facil": "Fácil", "medio": "Médio", "dificil": "Difícil", "muito_dificil": "Muito difícil"}


def niveis(diario: list, estado: dict) -> dict:
    """% de cada linha de Redação: o nível refeito (se houver) vale no lugar do primeiro."""
    saida = {}
    for idx, linha in enumerate(diario):
        if linha.get("materia") != "Redação":
            continue
        n = estado.get(str(idx), {}).get("nivel")
        if n not in NIVEIS:
            continue
        refeito = estado.get("reforcos", {}).get(f"{linha['dia']}|Redação", {}).get("nivel_refeito")
        saida[str(idx)] = {"nivel": n, "original": NIVEIS[n],
                           "percentual": NIVEIS[refeito] if refeito in NIVEIS else NIVEIS[n]}
    return saida


def resumo_redacao(diario: list, estado: dict) -> dict:
    v = [x["percentual"] for x in niveis(diario, estado).values()]
    return {"textos": len(v), "media": sum(v) / len(v) if v else None}


def reforcos_redacao(diario: list, coordenadas: list, temas: list, estado: dict) -> list:
    """Redação abaixo de 80%: rever os pontos de dificuldade e refazer o texto. Fecha quando o texto refeito chega a 80%."""
    import re
    lista = []
    for idx, x in sorted(niveis(diario, estado).items(), key=lambda kv: int(kv[0])):
        if x["original"] >= META:
            continue
        linha = diario[int(idx)]
        sv = estado.get("reforcos", {}).get(f"{linha['dia']}|Redação", {})
        coord = next((c for c in coordenadas if c["dia"] == linha["dia"] and c["materia"] == "Redação"), None)
        m = re.search(r"tema (\d+)", coord.get("pdf", "")) if coord else None
        tema = ""
        if m and 0 < int(m.group(1)) <= len(temas):
            tema = temas[int(m.group(1)) - 1][2]
        revisado, refeito = bool(sv.get("revisado")), bool(sv.get("refeito"))
        nr = sv.get("nivel_refeito") if sv.get("nivel_refeito") in NIVEIS else None
        lista.append({"tipo": "redacao", "dia": linha["dia"], "materia": "Redação", "tema": tema,
                      "nivel": x["nivel"], "nivel_nome": NOMES_NIVEL[x["nivel"]], "percentual": x["original"],
                      "pontos": sv.get("pontos", ""), "revisado": revisado, "refeito": refeito, "nivel_refeito": nr,
                      "percentual_depois": NIVEIS[nr] if nr else x["original"],
                      "feito": revisado and refeito and nr is not None and NIVEIS[nr] >= META})
    return lista
