"use strict";
const $ = (s) => document.querySelector(s);
const main = $("#conteudo");
const ICONES = {
  coordenadas: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M15.5 8.5l-2 5-5 2 2-5z"/></svg>',
  diario: '<svg viewBox="0 0 24 24"><rect x="4" y="5" width="16" height="15" rx="2"/><path d="M8 3v4M16 3v4M4 10h16"/></svg>',
  resumo: '<svg viewBox="0 0 24 24"><path d="M5 20V10M12 20V4M19 20v-7"/></svg>',
  backup: '<svg viewBox="0 0 24 24"><path d="M4 7c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3z"/><path d="M4 7v5c0 1.7 3.6 3 8 3s8-1.3 8-3V7M4 12v5c0 1.7 3.6 3 8 3s8-1.3 8-3v-5"/></svg>',
  tutorial: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.7.3-1 .9-1 1.7M12 17h.01"/></svg>',
  resumos: '<svg viewBox="0 0 24 24"><path d="M6 3h9l4 4v14H6z"/><path d="M14 3v5h5M9 13h7M9 17h7"/></svg>'
};
const MENU = [["coordenadas", "Coordenadas"], ["diario", "Diário"], ["resumo", "Resumo"], ["resumos", "Resumo inteligente e flashcards Anki"], ["backup", "Backup"], ["tutorial", "Tutorial"]];
const VEREDITOS = { confere: ["Confere com a lei", "ok"], erro_gran: ["Erro do Gran", "erro"], informacao_antiga: ["Informação antiga", "aviso"], a_confirmar: ["A confirmar", "aviso"] };
const NIVEIS = [["muito_facil", "Muito fácil", 1.0], ["facil", "Fácil", 0.8], ["medio", "Médio", 0.6], ["dificil", "Difícil", 0.4], ["muito_dificil", "Muito difícil", 0.2]];
let perfis = [], perfilId = null, perfil = null;

function h(tag, attrs, ...filhos) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "href") e.setAttribute("href", /^(https:\/\/|\/baixar\/|#)/.test(v) ? v : "#");
    else e.setAttribute(k, v === true ? "" : v);
  }
  for (const f of filhos.flat()) {
    if (f === null || f === undefined || f === false) continue;
    e.append(f.nodeType ? f : document.createTextNode(String(f)));
  }
  return e;
}
function icone(nome) { const s = document.createElement("span"); s.innerHTML = ICONES[nome]; return s.firstChild; } // constantes internas, sem dados do usuário
function externo(url, texto, cls) { return h("a", { href: url, target: "_blank", rel: "noopener noreferrer", class: cls }, texto); }
const pct = (p) => (p === null || p === undefined ? "" : Math.round(p * 100) + "%");
function aviso(msg, bom) {
  const m = $("#msg"); m.textContent = msg; m.className = bom ? "bom" : ""; m.style.display = "block";
  clearTimeout(aviso.t); aviso.t = setTimeout(() => (m.style.display = "none"), bom ? 1500 : 4500);
}
async function api(url, opts) {
  const r = await fetch(url, opts);
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.erro || "falha na requisição");
  return j;
}
function tabela(colunas, linhas, numericas = []) {
  return h("div", { class: "tab-wrap" }, h("table", {},
    h("thead", {}, h("tr", {}, colunas.map((c, i) => h("th", { class: numericas.includes(i) ? "num" : "" }, c)))),
    h("tbody", {}, linhas)));
}
const classePct = (p, meta) => (p === null ? "" : p >= meta ? "ok" : "erro");

/* ---------- Coordenadas ---------- */
function viewCoordenadas() {
  const c = perfil.curso;
  const raiz = h("div", {}, h("h1", {}, "Coordenadas"),
    h("p", { class: "sub" }, "Perfil " + perfil.nome + ". Meta de cada dia: 80% de acertos."),
    h("div", { class: "card" },
      h("div", { class: "curso" },
        h("div", {}, h("div", { class: "nome" }, c.nome), h("div", { class: "mut" }, (c.codigo ? "Código " + c.codigo + ". " : "") + c.base + " " + c.observacao)),
        c.link ? externo(c.link, "Abrir curso no Gran", "botao") : null),
      h("div", { class: "aviso-ed" }, perfil.aviso_edital + " " + statusConferencia(perfil.edital_conferido_em))));
  if (perfil.prova) raiz.append(cartaoProva(perfil.prova));
  if (!perfil.coordenadas.length) raiz.append(h("div", { class: "card" }, h("b", {}, "Plano por dia: ainda não montado."), h("p", { class: "mut" }, "Ele vem do curso do Gran, vídeo por vídeo, como no PRF. Enquanto isso, use a prova e as metas acima.")));
  const dias = {};
  perfil.coordenadas.forEach((x) => (dias[x.dia] = dias[x.dia] || []).push(x));
  Object.keys(dias).forEach((d) => {
    const min = dias[d].reduce((s, x) => s + x.duracao, 0);
    raiz.append(h("div", { class: "card dia" },
      h("div", { class: "dia-topo" }, "Dia " + d, h("span", {}, min + " min de vídeo e revisão")),
      dias[d].map((x) => h("div", { class: "tarefa" },
        h("div", { class: "t-mat" }, h("b", {}, x.materia), h("span", { class: "mut" }, x.onde),
          x.resumo ? h("div", {}, h("a", { class: "botao sec peq", href: "#resumos/" + x.resumo }, "Meu resumo")) : null),
        h("div", {}, h("span", { class: "rot" }, "Assistir · " + x.duracao + " min"), x.videos),
        h("div", {}, h("span", { class: "rot" }, "Material"), x.pdf),
        h("div", {}, h("span", { class: "rot" }, "Questões"), x.caderno)))));
  });
  if (perfil.temas_redacao.length) raiz.append(h("details", {}, h("summary", {}, "Temas de redação"),
    h("div", { style: "margin-top:10px" }, tabela(["Quando", "Origem", "Tema", "Aspectos a abordar", "Situação"], perfil.temas_redacao.map((t) => h("tr", {}, t.map((v) => h("td", {}, v)))))),
    h("p", { class: "mut" }, perfil.obs_redacao)));
  return raiz;
}

function cartaoProva(pv) {
  const lin = pv.materias.map((m) => h("tr", {}, h("td", {}, m.nome), h("td", { class: "num" }, String(m.questoes)), h("td", { class: "num" }, m.minimo), h("td", { class: "num" }, m.meta)));
  lin.push(h("tr", {}, h("td", {}, h("b", {}, "Total da objetiva")), h("td", { class: "num" }, h("b", {}, String(pv.total.questoes))), h("td", { class: "num" }, h("b", {}, pv.total.minimo)), h("td", { class: "num" }, h("b", {}, pv.total.meta))));
  return h("div", { class: "card" }, h("h3", {}, pv.titulo),
    h("ul", { class: "lista" }, pv.situacao.map((t) => h("li", {}, t))),
    tabela(["Matéria", "Questões", "Mínimo (estimativa)", "Meta segura (estimativa)"], lin, [1, 2, 3]),
    h("p", { class: "mut" }, pv.nota_metas),
    h("h3", {}, "A confirmar no edital"), h("ul", { class: "lista" }, pv.a_confirmar.map((t) => h("li", {}, t))),
    h("details", {}, h("summary", {}, "O que estudar nas leis"),
      pv.estudo.map((e) => [h("h3", {}, e.materia), h("ul", { class: "lista" }, e.itens.map((t) => h("li", {}, t)))]),
      h("p", {}, h("b", {}, "Como estudar: "), pv.como_estudar)),
    h("p", { class: "mut" }, "Fontes: " + pv.fonte));
}

/* ---------- Diário ---------- */
function calcLinha(i) {
  const e = perfil.estado[String(i)] || {};
  const nv = (perfil.niveis || {})[String(i)];
  if (nv) return nv.percentual;
  const ef = (perfil.efetivos || {})[String(i)];
  return e.questoes ? (ef ? ef.acertos : e.acertos || 0) / e.questoes : null;
}
function pintar(i) {
  const td = document.querySelector(`[data-p="${i}"]`);
  if (!td) return;
  const p = calcLinha(i);
  td.textContent = pct(p); td.className = "num " + classePct(p, perfil.calculo.meta);
}
function bannerReforco() {
  const pend = pendentes();
  return pend ? h("div", { class: "card aviso-reforco" }, h("b", {}, pend + (pend === 1 ? " reforço pendente. " : " reforços pendentes. ")), h("a", { href: "#resumo" }, "Ver os passos no Resumo")) : null;
}
function atualizarBannerReforco() { const b = $("#banner-reforco"); if (b) b.replaceChildren(...[bannerReforco()].filter(Boolean)); }
function dicaRedacao(i) {
  const nv = (perfil.niveis || {})[String(i)];
  if (!nv) return "";
  if (nv.percentual >= 0.8) return "Pode passar para o próximo tema.";
  return "Revise os principais pontos de dificuldade e refaça o texto (veja o reforço no Resumo).";
}
function viewDiario() {
  const linhas = []; let ultimo = null;
  perfil.diario.forEach((l, i) => {
    if (l.dia !== ultimo) { ultimo = l.dia; linhas.push(h("tr", { class: "grupo" }, h("td", { colspan: 6 }, "Dia " + l.dia))); }
    const e = perfil.estado[String(i)] || {};
    const q = h("input", { type: "number", min: 0, max: 1000, value: e.questoes ?? "", "aria-label": "Questões feitas" });
    const a = h("input", { type: "number", min: 0, max: 1000, value: e.acertos ?? "", "aria-label": "Acertos" });
    const g = h("input", { type: "number", min: 0, max: 1000, value: e.agregados ?? "", "aria-label": "Erros refeitos (acertos no reforço)" });
    const salvar = async () => {
      try {
        perfil = await api(`/api/perfil/${perfilId}/diario/${i}`, { method: "PUT", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ questoes: q.value, acertos: a.value, agregados: g.value, obs: (perfil.estado[String(i)] || {}).obs ?? "" }) });
        pintar(i); atualizarNav(); atualizarBannerReforco(); aviso("Salvo.", true);
      } catch (err) {
        const s = perfil.estado[String(i)] || {};
        q.value = s.questoes ?? ""; a.value = s.acertos ?? ""; g.value = s.agregados ?? "";
        aviso(err.message);
      }
    };
    [q, a, g].forEach((x) => x.addEventListener("change", salvar));
    setTimeout(() => pintar(i));
    if (l.materia === "Redação") {
      const sel = h("select", { "aria-label": "Como foi o tema", class: "nivel" },
        h("option", { value: "" }, "Como foi o tema?"),
        NIVEIS.map(([k, nome, v]) => h("option", { value: k, selected: e.nivel === k ? true : null }, nome + " (" + Math.round(v * 100) + "%)")));
      sel.addEventListener("change", async () => {
        try {
          perfil = await api(`/api/perfil/${perfilId}/diario/${i}`, { method: "PUT", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ nivel: sel.value, obs: e.obs ?? "" }) });
          pintar(i); atualizarNav(); atualizarBannerReforco(); dica.replaceChildren(dicaRedacao(i)); aviso("Salvo.", true);
        } catch (err) { sel.value = e.nivel ?? ""; aviso(err.message); }
      });
      const dica = h("div", { class: "mut" }, dicaRedacao(i));
      linhas.push(h("tr", {}, h("td", {}, h("b", {}, l.materia), h("div", { class: "mut" }, l.atividade)), h("td", { class: "num" }, l.min_previstos),
        h("td", { colspan: 3 }, sel, dica), h("td", { "data-p": i, class: "num" })));
      return;
    }
    linhas.push(h("tr", {}, h("td", {}, h("b", {}, l.materia), h("div", { class: "mut" }, l.atividade)), h("td", { class: "num" }, l.min_previstos),
      h("td", { class: "num" }, q), h("td", { class: "num" }, a), h("td", { class: "num" }, g), h("td", { "data-p": i, class: "num" })));
  });
  return h("div", {}, h("h1", {}, "Diário"), h("p", { class: "sub" }, "Anote as questões feitas e os acertos. Na Redação, escolha como foi o tema. Erros refeitos: quantas das que você errou acertou ao refazer (o reforço preenche sozinho, e você pode ajustar). Salva sozinho. Verde = 80% ou mais."),
    h("div", { id: "banner-reforco" }, bannerReforco()),
    tabela(["Aula / atividade", "Min.", "Questões", "Acertos", "Erros refeitos", "%"], linhas, [1, 2, 3, 4, 5]));
}

/* ---------- Reforço (matéria abaixo de 80%) ---------- */
function pendentes() { return (perfil.reforcos || []).filter((r) => !r.feito).length; }
async function salvarReforco(r, campos) {
  try {
    perfil = await api(`/api/perfil/${perfilId}/reforco`, { method: "PUT", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ dia: r.dia, materia: r.materia, ...campos }) });
    aviso("Salvo.", true);
    await rotear(true);
  } catch (err) { aviso(err.message); await rotear(true); }
}
function cartaoRedacao(r) {
  const rv = h("input", { type: "checkbox", id: `rv-${r.dia}`, checked: r.revisado ? true : null });
  const rf = h("input", { type: "checkbox", id: `rf-${r.dia}`, checked: r.refeito ? true : null });
  const pt = h("input", { type: "text", class: "obs", maxlength: 1000, value: r.pontos || "", placeholder: "ex.: estrutura da conclusão, coesão entre parágrafos", "aria-label": "Pontos de dificuldade" });
  const nr = h("select", { "aria-label": "Como ficou o texto refeito", disabled: r.refeito ? null : true },
    h("option", { value: "" }, "Como ficou o texto refeito?"),
    NIVEIS.map(([k, nome, v]) => h("option", { value: k, selected: r.nivel_refeito === k ? true : null }, nome + " (" + Math.round(v * 100) + "%)")));
  const enviar = () => salvarReforco(r, { revisado: rv.checked, refeito: rf.checked, pontos: pt.value, nivel_refeito: nr.value });
  [rv, rf, pt, nr].forEach((x) => x.addEventListener("change", enviar));
  return h("div", { class: "card reforco" },
    h("div", { class: "dia-topo", style: "margin:-16px -18px 12px;border-radius:14px 14px 0 0" }, "Redação · Dia " + r.dia,
      h("span", { class: r.feito ? "ok" : "erro" }, r.feito ? "Reforço feito" : "Pendente · " + r.nivel_nome + " (" + pct(r.percentual) + ")")),
    r.tema ? h("p", { class: "mut", style: "margin-top:0" }, "Tema: " + r.tema) : null,
    h("ol", { class: "passos" },
      h("li", {}, h("b", {}, "Revise os principais pontos de dificuldade"), h("div", { class: "mut" }, "Anote o que pesou e releia o PDF da aula nesses pontos."), pt,
        h("label", { class: "marca-feito", for: rv.id }, rv, " Pontos revistos")),
      h("li", {}, h("b", {}, "Refaça o texto"), h("div", { class: "mut" }, "Escreva de novo, aplicando o que revisou (até 30 linhas)."),
        h("label", { class: "marca-feito", for: rf.id }, rf, " Texto refeito")),
      h("li", {}, h("b", {}, "Avalie o texto refeito"), h("div", { class: "linha-nova" }, nr),
        h("div", { class: "pct-dia " + classePct(r.percentual_depois, 0.8) }, "% do tema agora: " + pct(r.percentual_depois), r.nivel_refeito ? h("span", { class: "mut" }, " (era " + pct(r.percentual) + ")") : null),
        h("div", { class: "mut" }, "O reforço fecha quando o texto refeito chegar a Fácil (80%) ou mais."))));
}
function cartaoReforco(r) {
  if (r.tipo === "redacao") return cartaoRedacao(r);
  // Ordem: 1) ler o artigo no PDF, 2) refazer as erradas até o dia chegar a 80%, 3) rever os flashcards.
  const travaF = !(r.percentual_depois >= 0.8);
  const lt = h("input", { type: "checkbox", id: `lt-${r.dia}-${r.materia}`, checked: r.leitura ? true : null });
  const fl = h("input", { type: "checkbox", id: `fl-${r.dia}-${r.materia}`, checked: r.flashcards ? true : null, disabled: travaF && !r.flashcards ? true : null });
  const q = h("input", { type: "number", min: 0, max: 1000, value: r.novo_questoes ?? "", "aria-label": "Questões refeitas" });
  const a = h("input", { type: "number", min: 0, max: 1000, value: r.bonus || "", "aria-label": "Acertos nos erros refeitos" });
  const enviar = () => salvarReforco(r, { leitura: lt.checked, flashcards: fl.checked, questoes: q.value, acertos: a.value });
  [lt, fl, q, a].forEach((x) => x.addEventListener("change", enviar));
  const semPdf = /^sem pdf/i.test(r.material || "");
  const passos = [];
  passos.push(h("li", {}, h("b", {}, semPdf ? "Primeiro, rever suas anotações do vídeo" : "Primeiro, estudar o PDF da aula"),
    h("div", { class: "mut" }, r.material || "Releia o trecho da aula deste dia."),
    h("label", { class: "marca-feito", for: lt.id }, lt, semPdf ? " Anotações revistas" : " PDF estudado")));
  passos.push(h("li", {}, h("b", {}, "Refaça somente as que errou"),
    h("div", { class: "mut" }, r.bonus
      ? "Você errou " + r.erradas + " no Dia " + r.dia + ". Ainda erradas: " + r.restantes + "."
      : "Você errou " + r.erradas + (r.erradas === 1 ? " questão" : " questões") + " no Dia " + r.dia + "."),
    h("div", { class: "mut", style: "margin-top:6px" }, h("b", {}, "Como filtrar no Gran:")),
    h("ol", { class: "mini-passos mut" },
      h("li", {}, "Abra o caderno do dia (texto na aba Coordenadas)."),
      h("li", {}, "No filtro, em Minhas questões, troque Não resolvidas por Erradas."),
      h("li", {}, "Mantenha Disciplina, Assunto e Tipo de questão (Certo e errado)."),
      h("li", {}, "Clique em Filtrar questões. O topo mostra quantas foram encontradas.")),
    h("div", { class: "mut" }, "O Gran lista todas as que você já errou nesse assunto. Refaça as do dia e confira com o número acima."),
    h("div", { class: "linha-nova" }, h("label", {}, "Questões refeitas ", q), h("label", {}, "Acertos ", a)),
    h("div", { class: "mut" }, "Os acertos daqui vão para a coluna Erros refeitos do ", h("a", { href: "#diario" }, "Diário"), " e atualizam o % do dia. Os flashcards liberam quando o dia chegar a 80%."),
    h("div", { class: "pct-dia " + classePct(r.percentual_depois, 0.8) }, "% do dia agora: " + pct(r.percentual_depois), r.bonus ? h("span", { class: "mut" }, " (era " + pct(r.percentual) + ")") : null),
    r.faltam ? h("div", { class: "aviso" }, "Faltam " + r.faltam + (r.faltam === 1 ? " acerto" : " acertos") + " nos erros refeitos para chegar a 80%.") : null));
  if (r.baralho) passos.push(h("li", { class: travaF && !r.flashcards ? "travado" : "" }, h("b", {}, "Por fim, rever os flashcards no Anki"),
    h("div", { class: "mut" }, "Baralho: " + r.baralho),
    h("label", { class: "marca-feito", for: fl.id }, fl, " Flashcards revistos"),
    travaF && !r.flashcards ? h("div", { class: "mut" }, "Libera quando o dia chegar a 80% ou mais.") : null));
  else passos.push(h("li", {}, h("span", { class: "mut" }, "Ainda não há baralho no Anki para esta matéria.")));
  return h("div", { class: "card reforco" },
    h("div", { class: "dia-topo", style: "margin:-16px -18px 12px;border-radius:14px 14px 0 0" }, r.materia + " · Dia " + r.dia,
      h("span", { class: r.feito ? "ok" : "erro" }, r.feito ? "Reforço feito" : "Pendente · " + pct(r.percentual_depois) + " no dia" + (r.bonus ? " (era " + pct(r.percentual) + ")" : ""))),
    h("ol", { class: "passos" }, passos));
}
function blocoReforcos() {
  const lista = perfil.reforcos || [];
  if (!lista.length) return null;
  const n = pendentes();
  return h("div", {}, h("h2", {}, n ? "Reforço: " + n + (n === 1 ? " pendente" : " pendentes") : "Reforço: tudo feito"),
    h("p", { class: "sub" }, "Matérias que fecharam o dia abaixo de 80%. Refazer as erradas e rever os flashcards."), lista.map(cartaoReforco));
}

/* ---------- Resumo ---------- */
function viewResumo() {
  const c = perfil.calculo, s = c.semana;
  const barra = (p) => h("div", { class: "barra" }, h("i", { class: p !== null && p < c.meta ? "baixo" : "", style: `width:${Math.round((p || 0) * 100)}%` }), h("span", { class: "m80" }));
  const linhas = c.dias.map((d) => h("tr", {}, h("td", {}, "Dia " + d.dia), h("td", { class: "num" }, d.questoes), h("td", { class: "num" }, d.acertos),
    h("td", { class: "num " + classePct(d.percentual, c.meta) }, pct(d.percentual)), h("td", {}, barra(d.percentual)), h("td", { class: classePct(d.percentual, c.meta) }, d.resultado)));
  return h("div", {}, h("h1", {}, "Resumo"), h("p", { class: "sub" }, "O dia é medido pelo % de acertos. A linha na barra marca os 80%."),
    blocoReforcos(),
    h("div", { class: "grade" },
      h("div", { class: "card" }, h("div", { class: "meta" }, "Acertos na semana"), h("div", { class: "grande " + classePct(s.percentual, c.meta) }, pct(s.percentual) || "sem dados")),
      h("div", { class: "card" }, h("div", { class: "meta" }, "Questões feitas"), h("div", { class: "grande" }, s.questoes)),
      h("div", { class: "card" }, h("div", { class: "meta" }, "Minutos previstos"), h("div", { class: "grande" }, s.min_previstos)),
      c.redacao && c.redacao.textos ? h("div", { class: "card" }, h("div", { class: "meta" }, "Redação: média de " + c.redacao.textos + (c.redacao.textos === 1 ? " texto" : " textos")),
        h("div", { class: "grande " + classePct(c.redacao.media, c.meta) }, pct(c.redacao.media))) : null),
    tabela(["Dia", "Questões", "Acertos", "%", "", "Resultado"], linhas, [1, 2, 3]));
}

/* ---------- Resumo inteligente e flashcards Anki ---------- */
function iconePasta() {
  const t = document.createElement("span"); t.className = "ico-pasta";
  t.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>';
  return t;
}
function statusConferencia(iso) {
  // Mostra há quantos dias o edital foi conferido, contando a partir de hoje (data do computador).
  if (!iso) return "";
  const [a, m, d] = iso.split("-").map(Number), hoje = new Date();
  const dias = Math.round((Date.UTC(hoje.getFullYear(), hoje.getMonth(), hoje.getDate()) - Date.UTC(a, m - 1, d)) / 86400000);
  const quando = dias <= 0 ? "Conferido hoje." : dias === 1 ? "Conferido ontem." : "Conferido há " + dias + " dias (" + iso.split("-").reverse().join("/") + ").";
  return quando + (dias > 30 ? " Já faz tempo: veja no site da banca se saiu edital." : "");
}
async function viewResumos(rid) {
  const [lista, arq] = await Promise.all([api("/api/resumos"), api("/api/arquivos")]);
  const raiz = h("div", {}, h("h1", {}, "Resumo inteligente e flashcards Anki"),
    h("p", { class: "sub" }, "Só pontos importantes e pegadinhas. O APKG se importa no Anki (Arquivo, Importar)."));
  const porId = Object.fromEntries(lista.map((r) => [r.id, r]));
  const botoesResumo = (r) => h("div", { style: "display:flex;gap:8px;flex-wrap:wrap;margin-top:8px" },
    h("a", { class: "botao peq", href: `/baixar/${r.id}.pdf` }, "PDF"), h("a", { class: "botao peq", href: `/baixar/${r.id}.apkg` }, "Flashcards (APKG)"),
    h("a", { class: "botao sec peq", href: "#resumos/" + r.id }, "Ler aqui"));
  // Bloco "Documentos por dia": para cada dia, os arquivos (resumo, PDF e flashcards) da matéria.
  if (perfil.prova) raiz.append(cartaoProva(perfil.prova));
  if (!perfil.coordenadas.length) raiz.append(h("div", { class: "card" }, h("b", {}, "Plano por dia: ainda não montado."), h("p", { class: "mut" }, "Ele vem do curso do Gran, vídeo por vídeo, como no PRF. Enquanto isso, use a prova e as metas acima.")));
  const dias = {};
  perfil.coordenadas.forEach((x) => (dias[x.dia] = dias[x.dia] || []).push(x));
  const blocoDias = h("div", { id: "docs-dia" }, h("h2", {}, "Documentos por dia"));
  Object.keys(dias).forEach((d) => {
    const docs = [], sem = [];
    dias[d].forEach((x) => {
      if (x.resumo && porId[x.resumo]) {
        const r = porId[x.resumo];
        docs.push(h("div", { class: "tarefa" }, h("div", { class: "t-mat" }, h("b", {}, x.materia), h("span", { class: "mut" }, r.aula)),
          h("div", {}, h("span", { class: "rot" }, "Resumo"), r.titulo, h("div", { class: "mut" }, r.n_pegadinhas + " pegadinhas · " + r.n_decorar + " para decorar" + (r.n_erros ? " · " + r.n_erros + " erros do Gran" : "")), botoesResumo(r))));
      } else if (x.materia !== "Redação") sem.push(x.materia);
    });
    if (!docs.length) return;
    blocoDias.append(h("div", { class: "card dia" }, h("div", { class: "dia-topo" }, "Dia " + d), docs,
      sem.length ? h("div", { class: "mut", style: "margin:4px 18px 14px" }, "Sem resumo ainda: " + sem.join(", ")) : null));
  });
  raiz.append(blocoDias, h("h2", {}, "Todos os resumos"));
  lista.forEach((r) => raiz.append(h("div", { class: "card" }, h("h3", {}, r.titulo), h("div", { class: "mut" }, r.materia + " · " + r.aula + " · " + r.n_pegadinhas + " pegadinhas, " + r.n_decorar + " para decorar" + (r.n_erros ? ", " + r.n_erros + " erros do Gran" : "")),
    h("div", { style: "margin-top:12px;display:flex;gap:8px;flex-wrap:wrap" },
      h("a", { class: "botao", href: `/baixar/${r.id}.pdf` }, "Baixar PDF"), h("a", { class: "botao", href: `/baixar/${r.id}.apkg` }, "Baixar flashcards (APKG)"),
      h("a", { class: "botao sec", href: "#resumos/" + r.id }, "Ler aqui")))));
  const atualizar = h("button", { type: "button", class: "botao sec peq" }, "Atualizar arquivos");
  atualizar.addEventListener("click", async () => {
    try { await api("/api/arquivos", { method: "POST" }); aviso("Arquivos atualizados na pasta.", true); await rotear(true); } catch (err) { aviso(err.message); }
  });
  const abrirPasta = (qual, rotulo) => {
    const btn = h("button", { type: "button", class: "botao sec peq btn-pasta", title: "Abrir no seu computador: " + rotulo }, iconePasta(), rotulo);
    btn.addEventListener("click", async () => {
      try { await api("/api/arquivos/abrir", { method: "POST", body: JSON.stringify({ pasta: qual }), headers: { "Content-Type": "application/json" } }); aviso("Pasta aberta no seu computador.", true); }
      catch (err) { aviso(err.message); }
    });
    return btn;
  };
  raiz.append(h("div", { class: "card" }, h("h3", {}, "Pasta de arquivos"),
    h("p", { class: "mut" }, "Cada PDF e cada flashcard fica guardado no seu computador, em duas pastas: PDFs e FLASHCARDS (arquivos do Anki). Dentro de cada uma há uma pasta por matéria, e o arquivo leva o nome do tema. Atualiza ao abrir o app e a cada download."),
    h("code", {}, arq.pasta),
    h("div", { class: "pastas" }, abrirPasta("raiz", "Abrir arquivos"), abrirPasta("pdfs", "Abrir PDFs"), abrirPasta("flashcards", "Abrir FLASHCARDS")),
    arq.itens.length ? tabela(["Pasta", "Arquivo", "Tipo", "Tamanho", "Atualizado"], arq.itens.map((a) => h("tr", {}, h("td", {}, a.pasta), h("td", {}, a.nome), h("td", {}, a.tipo), h("td", { class: "num" }, Math.max(1, Math.round(a.bytes / 1024)) + " KB"), h("td", {}, a.data.split(" ")[0].split("-").reverse().join("/") + " " + a.data.split(" ")[1])))) : h("p", { class: "mut" }, "A pasta ainda está vazia. Clique em Atualizar arquivos."),
    h("div", { style: "margin-top:10px" }, atualizar)));
  if (rid) raiz.append(await detalheResumo(rid));
  return raiz;
}
const cap = (t) => t.charAt(0) + t.slice(1).toLowerCase();
async function detalheResumo(rid) {
  const r = await api("/api/resumo/" + encodeURIComponent(rid));
  const d = h("div", {}, h("h2", {}, "Pegadinhas"),
    tabela(["Se a questão diz...", "Gabarito", "Por quê"], r.pegadinhas.map((p) => h("tr", {}, h("td", {}, p.frente.replace("Certo ou Errado? ", "")), h("td", { class: "erro" }, cap(p.gabarito)), h("td", {}, p.motivo + " (" + p.fonte + ")")))),
    h("h2", {}, "Decorar"), h("ul", { class: "lista" }, r.decorar.map((x) => h("li", {}, h("b", {}, x.frente), " ", x.gabarito))));
  r.tabelas.forEach((t) => {
    d.append(h("h2", {}, t.titulo)); if (t.nota) d.append(h("p", { class: "mut" }, t.nota));
    d.append(tabela(t.colunas, t.linhas.map((l) => h("tr", {}, l.map((v) => h("td", {}, v))))));
    if (t.rodape) d.append(h("p", { class: "mut" }, t.rodape));
  });
  r.listas.forEach((l) => d.append(h("h2", {}, l.titulo), h("ul", { class: "lista" }, l.itens.map((i) => h("li", {}, i)))));
  d.append(h("h2", {}, "Itens em dúvida: antes e agora"),
    tabela(["Item", "Antes (suas notas)", "Agora (texto oficial)", "Situação"], r.duvidas.map((x) => h("tr", {}, h("td", {}, x.item), h("td", {}, x.antes), h("td", {}, x.agora), h("td", {}, x.situacao)))));
  if (r.erros.length) d.append(h("h2", {}, "Erros do Gran: ficha de conferência"));
  r.erros.forEach((e) => {
    const c = e.conferencia, [rot, cls] = VEREDITOS[c.veredito] || [c.veredito, "aviso"];
    d.append(h("div", { class: "card" }, h("div", { class: "mut" }, e.id + " · " + e.fonte), h("p", { style: "margin:6px 0" }, e.frente.replace("Certo ou Errado? ", "")),
      h("div", {}, h("b", {}, "Gabarito: " + cap(e.gabarito)), " ", h("span", { class: "selo " + cls }, rot)),
      h("div", { style: "margin-top:6px" }, h("b", {}, "Referência oficial: "), c.referencia + ". " + c.observacao),
      h("div", { class: "mut", style: "margin-top:4px" }, "Gran: " + c.gabarito_gran + ". " + c.marcas_gran + ".")));
  });
  d.append(h("p", { class: "mut" }, "Fonte: ", externo(r.fonte.url, r.fonte.texto), ", lido em " + r.fonte.lido_em + ". " + r.fonte.lidos_em_resumo));
  return d;
}


/* ---------- Tutorial passo a passo (caixa em foco) ---------- */
const PASSOS = [
  { grupo: "Geral", hash: "coordenadas", sel: () => $("#nav"), titulo: "Menu", texto: "Seis telas: Coordenadas (o que estudar), Diário (suas questões), Resumo (seu % de acertos e o reforço), Resumo inteligente e flashcards Anki (material pronto), Backup (cópias dos seus dados) e Tutorial (esta ajuda, para rever quando quiser)." },
  { grupo: "Geral", hash: "coordenadas", sel: () => $("#perfil"), titulo: "Perfil", texto: "Escolha o perfil: Inglês e Espanhol (PRF) ou PMPR. Cada perfil tem o seu Diário, o seu Resumo e os seus reforços." },
  { grupo: "Geral", hash: "coordenadas", sel: () => $("#tema"), titulo: "Tema", texto: "Noite (escuro) ou Dia (claro). A escolha fica guardada." },
  { grupo: "Coordenadas", hash: "coordenadas", view: "coordenadas", sel: () => main.querySelector(".curso")?.closest(".card"), titulo: "Curso do Gran", texto: "O botão abre o curso certo no Gran. O aviso em amarelo diz se já saiu edital novo." },
  { grupo: "Coordenadas", hash: "coordenadas", view: "coordenadas", sel: () => main.querySelector(".dia"), titulo: "Um dia de estudo", texto: "Cada bloco é um dia, com o total de minutos. Faça as tarefas de cima para baixo." },
  { grupo: "Coordenadas", hash: "coordenadas", view: "coordenadas", sel: () => main.querySelector(".tarefa"), titulo: "Uma tarefa", texto: "Assistir: qual vídeo ver. Material: o PDF (quando não há PDF, use só o vídeo e anote os pontos importantes). Questões: qual caderno abrir e quantas fazer." },
  { grupo: "Diário", hash: "diario", view: "diario", sel: () => main.querySelector("tbody tr:not(.grupo)"), titulo: "Questões e acertos", texto: "Depois de resolver, digite quantas questões fez e quantas acertou. Salva sozinho, e os dados ficam no seu computador." },
  { grupo: "Diário", hash: "diario", view: "diario", sel: () => main.querySelectorAll("thead th")[4], titulo: "Erros refeitos", texto: "Quando você refaz as questões que errou, digite aqui quantas acertou. Esse número soma nos acertos do dia. O cartão de reforço do Resumo preenche esta coluna sozinho, e você pode ajustar." },
  { grupo: "Diário", hash: "diario", view: "diario", sel: () => main.querySelector('[data-p="0"]'), titulo: "Seu percentual", texto: "O % aparece na hora, já com os erros refeitos. Verde = 80% ou mais, que é a meta do dia. Vermelho = abaixo da meta." },
  { grupo: "Diário", hash: "diario", view: "diario", sel: () => main.querySelector("select.nivel")?.closest("tr"), titulo: "Redação", texto: "Redação não tem gabarito. Escolha como foi o tema: Muito fácil (100%), Fácil (80%), Médio (60%), Difícil (40%) ou Muito difícil (20%). Fácil ou mais: pode passar para o próximo tema. Abaixo disso: revise os pontos de dificuldade e refaça o texto." },
  { grupo: "Resumo", hash: "resumo", view: "resumo", sel: () => main.querySelector(".grade"), titulo: "Resumo da semana", texto: "Seu % de acertos na semana, o total de questões, os minutos previstos e a média da Redação." },
  { grupo: "Resumo", hash: "resumo", view: "resumo", sel: () => main.querySelector(".tab-wrap"), titulo: "Dia por dia", texto: "A linha clara na barra marca os 80%. Passou da linha, o dia está atingido." },
  { grupo: "Resumo", hash: "resumo", view: "resumo", opcional: true, sel: () => main.querySelector(".reforco"), titulo: "Reforço", texto: "Quando uma matéria fecha o dia abaixo de 80%, aparece um cartão aqui (e um número vermelho no menu). Passo 1: estudar o PDF da aula. Passo 2: refazer só as que errou, filtrando por Erradas no Gran, e digitar os acertos, que viram Erros refeitos no Diário. Passo 3: com o dia em 80% ou mais, rever os flashcards no Anki. Na Redação: revisar os pontos de dificuldade, refazer o texto e reavaliar." },
  { grupo: "Resumo inteligente e flashcards Anki", hash: "resumos", view: "resumos", sel: () => main.querySelector(".card"), titulo: "Resumo inteligente e flashcards Anki", texto: "Baixar PDF para ler e imprimir. Baixar flashcards (APKG) para importar no Anki (Arquivo, Importar). Ler aqui abre o resumo na tela, com as pegadinhas e os erros do Gran conferidos." },
  { grupo: "Resumo inteligente e flashcards Anki", hash: "resumos", view: "resumos", sel: () => document.querySelector("#docs-dia"), titulo: "Documentos por dia", texto: "Para cada dia, os arquivos da matéria: resumo (leitura na tela), PDF e flashcards do Anki. Só aparecem os dias que têm arquivos. Matérias sem resumo aparecem como Sem resumo ainda." },
  { grupo: "Resumo inteligente e flashcards Anki", hash: "resumos", view: "resumos", sel: () => [...main.querySelectorAll(".card")].find((c) => c.querySelector("h3")?.textContent === "Pasta de arquivos"), titulo: "Pasta de arquivos", texto: "Todo PDF e todo flashcard fica guardado no seu computador, na pasta arquivos do projeto. Os PDFs vão para a pasta PDFs e os arquivos do Anki para a pasta FLASHCARDS, cada uma com uma pasta por matéria e o nome do tema (por exemplo: PDFs, Trânsito CTB, CTB arts. 1 a 4 e Anexo I - Resumo.pdf). Os botões com ícone de pasta abrem cada pasta no seu computador. Atualizar arquivos refaz tudo na hora." },
  { grupo: "Backup", hash: "backup", view: "backup", sel: () => main.querySelector(".card"), titulo: "Backup", texto: "O app salva a cada alteração na pasta de dados do projeto e guarda cópias datadas na pasta de backup. Dá para fazer um backup na hora e restaurar uma cópia antiga (o app guarda antes o estado atual)." }
];
const tut = { i: 0, ativo: false };
function tutEsperar(p) {
  return new Promise((ok) => {
    const t0 = Date.now();
    (function tenta() {
      const el = p.sel();
      const vista = !p.view || main.dataset.view === p.view;
      if ((el && vista) || (p.opcional && vista) || Date.now() - t0 > 4000) return ok(vista ? el : null);
      setTimeout(tenta, 80);
    })();
  });
}
function tutPosicionar(el) {
  const foco = $("#tut-foco"), cx = $("#tut-caixa");
  if (!foco || !cx) return;
  if (!el) { foco.style.display = "none"; cx.style.cssText = "left:50%;top:50%;transform:translate(-50%,-50%)"; return; }
  const r = el.getBoundingClientRect(), pad = 6;
  foco.style.display = "block";
  Object.assign(foco.style, { left: r.left - pad + "px", top: r.top - pad + "px", width: r.width + 2 * pad + "px", height: r.height + 2 * pad + "px" });
  const W = window.innerWidth, H = window.innerHeight, cw = Math.min(340, W - 24);
  cx.style.width = cw + "px"; cx.style.transform = "none";
  const ch = cx.offsetHeight;
  let top = r.bottom + pad + 12;
  if (top + ch > H - 12) top = r.top - pad - 12 - ch;
  if (top < 12) top = Math.max(12, Math.min(H - ch - 12, H - ch - 12));
  let left = Math.min(Math.max(12, r.left), W - cw - 12);
  cx.style.left = left + "px"; cx.style.top = top + "px";
}
async function tutMostrar(i) {
  tut.i = i;
  const p = PASSOS[i];
  if ((location.hash.slice(1) || "coordenadas").split("/")[0] !== p.hash) location.hash = "#" + p.hash;
  const el = await tutEsperar(p);
  if (!tut.ativo) return;
  if (el) el.scrollIntoView({ block: "center", behavior: "auto" });
  const cx = $("#tut-caixa");
  cx.replaceChildren(
    h("div", { class: "tut-cont" }, "Passo " + (i + 1) + " de " + PASSOS.length),
    h("h3", { id: "tut-tit" }, p.titulo), h("p", {}, p.texto),
    h("div", { class: "tut-bt" },
      h("button", { type: "button", class: "botao sec peq", onclick: tutFechar }, "Pular"),
      h("span", { class: "tut-esp" }),
      i > 0 ? h("button", { type: "button", class: "botao sec peq", onclick: () => tutMostrar(i - 1) }, "Voltar") : null,
      h("button", { type: "button", class: "botao peq", id: "tut-prox", onclick: () => (i + 1 < PASSOS.length ? tutMostrar(i + 1) : tutFechar()) }, i + 1 < PASSOS.length ? "Próximo" : "Concluir")));
  tutPosicionar(el);
  tut.el = el;
  $("#tut-prox").focus({ preventScroll: true });
}
function tutTecla(e) {
  if (!tut.ativo) return;
  if (e.key === "Escape") tutFechar();
  else if (e.key === "ArrowRight") { e.preventDefault(); $("#tut-prox")?.click(); }
  else if (e.key === "ArrowLeft" && tut.i > 0) { e.preventDefault(); tutMostrar(tut.i - 1); }
}
const tutReposicionar = () => tut.ativo && tutPosicionar(tut.el);
function tutFechar() {
  tut.ativo = false;
  $("#tut")?.remove();
  document.removeEventListener("keydown", tutTecla);
  window.removeEventListener("resize", tutReposicionar);
  window.removeEventListener("scroll", tutReposicionar, true);
  try { localStorage.setItem("tutorial_visto_7", "1"); } catch (_) {}
}
function tutIniciar(inicio) {
  if (tut.ativo) return;
  tut.ativo = true;
  document.body.append(h("div", { id: "tut" }, h("div", { id: "tut-foco" }),
    h("div", { id: "tut-caixa", role: "dialog", "aria-modal": "true", "aria-labelledby": "tut-tit" })));
  document.addEventListener("keydown", tutTecla);
  window.addEventListener("resize", tutReposicionar);
  window.addEventListener("scroll", tutReposicionar, true);
  tutMostrar(Number.isInteger(inicio) ? inicio : 0);
}

/* ---------- Backup ---------- */
const MOTIVOS = { inicio: "Ao abrir o app", auto: "Automático", manual: "Manual", restaurar: "Antes de restaurar" };
async function viewBackup() {
  const info = await api("/api/backup");
  const executar = async (url, ok) => {
    try { const r = await api(url, { method: "POST" }); aviso(ok(r), true); await rotear(true); } catch (err) { aviso(err.message); }
  };
  const linhas = info.itens.map((b) => {
    const btn = h("button", { type: "button", class: "botao sec peq" }, "Restaurar");
    btn.addEventListener("click", () => {
      if (btn.dataset.confirma !== "1") { btn.dataset.confirma = "1"; btn.textContent = "Confirmar restauração"; setTimeout(() => { btn.dataset.confirma = ""; btn.textContent = "Restaurar"; }, 6000); return; }
      executar(`/api/backup/${b.id}/restaurar`, () => "Restaurado. Um backup do estado anterior foi guardado.");
    });
    return h("tr", {}, h("td", {}, b.data.split("-").reverse().join("/") + " " + b.hora), h("td", {}, MOTIVOS[b.motivo] || b.motivo),
      h("td", { class: "num" }, b.arquivos), h("td", { class: "num" }, Math.max(1, Math.round(b.bytes / 1024)) + " KB"), h("td", {}, btn));
  });
  const agora = h("button", { type: "button", class: "botao" }, "Fazer backup agora");
  agora.addEventListener("click", () => executar("/api/backup", () => "Backup criado."));
  return h("div", {}, h("h1", {}, "Backup"),
    h("p", { class: "sub" }, "Seus dados ficam só neste computador. O app salva a cada alteração e guarda cópias datadas numa pasta do projeto."),
    h("div", { class: "card" },
      h("div", {}, h("span", { class: "rot" }, "Dados (salvamento automático)"), h("code", {}, info.pasta_dados)),
      h("div", { style: "margin-top:10px" }, h("span", { class: "rot" }, "Backups"), h("code", {}, info.pasta_backup)),
      h("p", { class: "mut" }, "Backup automático: ao abrir o app e depois de salvar (no máximo a cada 5 minutos). Guardamos os últimos " + info.manter + "; os mais antigos saem sozinhos."),
      agora),
    info.itens.length ? tabela(["Data e hora", "Tipo", "Arquivos", "Tamanho", ""], linhas, [2, 3]) : h("p", { class: "mut" }, "Ainda não há backups. Preencha o Diário e clique em Fazer backup agora."),
    h("p", { class: "mut" }, "Restaurar volta os dados daquele momento. Antes disso, o app guarda uma cópia do estado atual, então dá para desfazer."));
}

/* ---------- Aba Tutorial (para rever) ---------- */
function viewTutorial() {
  const grupos = [];
  PASSOS.forEach((p, i) => {
    let g = grupos.find((x) => x.nome === p.grupo);
    if (!g) grupos.push((g = { nome: p.grupo, itens: [] }));
    g.itens.push([i, p]);
  });
  const comecar = h("button", { type: "button", class: "botao" }, "Iniciar o tutorial passo a passo");
  comecar.addEventListener("click", () => tutIniciar(0));
  const raiz = h("div", {}, h("h1", {}, "Tutorial"),
    h("p", { class: "sub" }, "Releia aqui quando quiser. O passo a passo destaca cada parte na tela. Setas do teclado avançam e voltam, Esc fecha."), comecar);
  grupos.forEach((g) => raiz.append(h("div", { class: "card" }, h("h3", {}, g.nome),
    g.itens.map(([i, p]) => {
      const ver = h("button", { type: "button", class: "botao sec peq" }, "Ver na tela");
      ver.addEventListener("click", () => tutIniciar(i));
      return h("div", { class: "tut-item" }, h("div", {}, h("b", {}, p.titulo), h("div", { class: "mut" }, p.texto)), ver);
    }))));
  return raiz;
}

/* ---------- Navegação ---------- */
function abaAtiva() {
  const [aba, arg] = (location.hash.slice(1) || "coordenadas").split("/");
  return [MENU.some((m) => m[0] === aba) ? aba : "coordenadas", arg];
}
function atualizarNav() {
  const [ativa] = abaAtiva(), n = pendentes();
  $("#nav").replaceChildren(...MENU.map(([id, nome]) => h("a", { href: "#" + id, "aria-current": id === ativa ? "page" : null }, icone(id), nome,
    id === "resumo" && n ? h("span", { class: "badge", title: n + " reforço(s) pendente(s)" }, n) : null)));
}
async function rotear(manterRolagem) {
  const [ativa, arg] = abaAtiva();
  try {
    perfil = await api("/api/perfil/" + perfilId);
    atualizarNav();
    const v = ativa === "coordenadas" ? viewCoordenadas() : ativa === "diario" ? viewDiario() : ativa === "resumo" ? viewResumo() : ativa === "backup" ? await viewBackup() : ativa === "tutorial" ? viewTutorial() : await viewResumos(arg);
    main.replaceChildren(v);
    main.dataset.view = ativa;
    if (manterRolagem !== true) window.scrollTo(0, 0);
  } catch (e) { main.replaceChildren(h("div", { class: "card" }, "Erro ao carregar: " + e.message)); }
}
function pintarPerfis() {
  $("#perfil").replaceChildren(...perfis.map((p) => h("button", { type: "button", class: p.id === perfilId ? "on" : "",
    onclick: () => { perfilId = p.id; try { localStorage.setItem("perfil", p.id); } catch (_) {} pintarPerfis(); rotear(); } }, p.nome)));
}
function pintarTema() {
  const atual = document.documentElement.dataset.tema === "dia" ? "dia" : "noite";
  $("#tema").replaceChildren(...[["noite", "Noite"], ["dia", "Dia"]].map(([id, nome]) => h("button", { type: "button", class: id === atual ? "on" : "",
    onclick: () => { document.documentElement.dataset.tema = id; try { localStorage.setItem("tema", id); } catch (_) {} pintarTema(); } }, nome)));
}
(async function iniciar() {
  document.body.append(h("div", { id: "msg", role: "status" }));
  pintarTema();
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
  try {
    perfis = await api("/api/perfis");
    let salvo = null; try { salvo = localStorage.getItem("perfil"); } catch (_) {}
    perfilId = perfis.some((p) => p.id === salvo) ? salvo : perfis[0].id;
    pintarPerfis();
    window.addEventListener("hashchange", rotear);
    await rotear();
    let visto = "1"; try { visto = localStorage.getItem("tutorial_visto_7"); } catch (_) {}
    if (!visto) tutIniciar();
  } catch (e) { main.replaceChildren(h("div", { class: "card" }, "Não consegui carregar os dados: " + e.message + ". Confira se o servidor está rodando e se a pasta coordenadas/dados existe.")); }
})();
