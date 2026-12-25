"use strict";
const $ = (s) => document.querySelector(s);
const main = $("#conteudo");
const MENU = [["coordenadas", "Coordenadas"], ["diario", "Diário"], ["resumo", "Resumo"], ["resumos", "Resumos e Anki"]];
const VEREDITOS = {
  confere: ["Confere com a lei", "ok"], erro_gran: ["Erro do Gran", "rui"],
  informacao_antiga: ["Informação antiga", "av"], a_confirmar: ["A confirmar", "av"]
};
let perfis = [], perfilId = null, perfil = null;

function h(tag, attrs, ...filhos) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "href") e.setAttribute("href", seguro(v));
    else e.setAttribute(k, v === true ? "" : v);
  }
  for (const f of filhos.flat()) {
    if (f === null || f === undefined || f === false) continue;
    e.append(f.nodeType ? f : document.createTextNode(String(f)));
  }
  return e;
}
function seguro(url) {
  return /^(https:\/\/|\/baixar\/|#)/.test(url) ? url : "#";
}
function externo(url, texto, cls) {
  return h("a", { href: url, target: "_blank", rel: "noopener noreferrer", class: cls }, texto);
}
function pct(p) { return p === null || p === undefined ? "" : Math.round(p * 100) + "%"; }
function aviso(msg) {
  const m = $("#msg"); m.textContent = msg; m.style.display = "block";
  clearTimeout(aviso.t); aviso.t = setTimeout(() => (m.style.display = "none"), 4500);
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

/* ---------- Coordenadas ---------- */
function viewCoordenadas() {
  const c = perfil.curso;
  const raiz = h("div", {},
    h("h1", {}, "Coordenadas: PRF " + perfil.nome),
    h("p", { class: "sub" }, "Onde clicar no Gran, quais aulas e qual caderno de questões, dia a dia."),
    h("div", { class: "card" },
      h("h3", {}, "Curso do perfil " + perfil.nome),
      h("div", {}, c.nome, " ", h("span", { class: "mut" }, "(código " + c.codigo + ")")),
      h("p", { class: "mut" }, c.base, " ", c.observacao),
      externo(c.link, "Abrir curso no Gran", "botao"),
      h("div", { class: "aviso" }, perfil.aviso_edital),
      perfil.outros_cursos.length ? h("div", {},
        h("div", { class: "mut" }, "Outros cursos da sua conta:"),
        h("ul", { class: "lista" }, perfil.outros_cursos.map((o) =>
          h("li", {}, externo(o.link, o.nome), " ", h("span", { class: "mut" }, "(código " + o.codigo + "). " + o.base))))) : null));
  const linhas = [];
  let ultimo = null;
  perfil.coordenadas.forEach((x) => {
    if (x.dia !== ultimo) { ultimo = x.dia; linhas.push(h("tr", { class: "dia" }, h("td", { colspan: 7 }, "Dia " + x.dia))); }
    const meta = typeof x.meta === "number" ? pct(x.meta) : x.meta;
    linhas.push(h("tr", {},
      h("td", {}, h("b", {}, x.materia)), h("td", {}, x.onde), h("td", {}, x.videos), h("td", { class: "num" }, x.duracao + " min"),
      h("td", {}, x.pdf), h("td", {}, x.caderno),
      h("td", {}, meta, x.resumo ? h("div", {}, h("a", { class: "botao sec", href: "#resumos/" + x.resumo }, "Meu resumo")) : null)));
  });
  raiz.append(tabela(["Matéria", "Onde clicar no Gran", "Vídeo(s)", "Duração", "PDF e trecho", "Caderno de questões", "Meta"], linhas, [3]));
  raiz.append(h("h2", {}, "Temas de redação"));
  raiz.append(tabela(["Quando", "Origem", "Tema", "Aspectos a abordar", "Situação"], perfil.temas_redacao.map((t) => h("tr", {}, t.map((v) => h("td", {}, v))))));
  raiz.append(h("p", { class: "mut" }, perfil.obs_redacao));
  return raiz;
}

/* ---------- Diário ---------- */
function celulasCalculadas(i) {
  const e = perfil.estado[String(i)] || {};
  const p = e.questoes ? (e.acertos || 0) / e.questoes : null;
  const meta = p === null ? "" : p >= perfil.calculo.meta ? "Atingida" : "Repetir";
  return [pct(p), meta, p === null ? "" : p >= perfil.calculo.meta ? "ok" : "rui"];
}
function viewDiario() {
  const linhas = perfil.diario.map((l, i) => {
    const e = perfil.estado[String(i)] || {};
    const q = h("input", { type: "number", min: 0, max: 1000, value: e.questoes ?? "", "aria-label": "Questões feitas" });
    const a = h("input", { type: "number", min: 0, max: 1000, value: e.acertos ?? "", "aria-label": "Acertos" });
    const o = h("input", { type: "text", class: "obs", value: e.obs ?? "", "aria-label": "Observação" });
    const pc = h("td", { class: "num", "data-p": i }), mt = h("td", { "data-m": i });
    const salvar = async () => {
      try {
        perfil = await api(`/api/perfil/${perfilId}/diario/${i}`, { method: "PUT", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ questoes: q.value, acertos: a.value, obs: o.value }) });
        pintar(i); aviso("Salvo.");
      } catch (err) {
        const s = perfil.estado[String(i)] || {};
        q.value = s.questoes ?? ""; a.value = s.acertos ?? ""; o.value = s.obs ?? "";
        aviso(err.message);
      }
    };
    [q, a, o].forEach((x) => x.addEventListener("change", salvar));
    setTimeout(() => pintar(i));
    return h("tr", {}, h("td", { class: "num" }, l.dia), h("td", {}, l.data.split("-").reverse().join("/")), h("td", {}, h("b", {}, l.materia)),
      h("td", {}, l.atividade), h("td", { class: "num" }, l.min_previstos), h("td", { class: "num" }, q), h("td", { class: "num" }, a), pc, mt, h("td", {}, o));
  });
  return h("div", {}, h("h1", {}, "Diário: PRF " + perfil.nome),
    h("p", { class: "sub" }, "Anote as questões feitas e os acertos. O % e a meta de 80% saem sozinhos, e tudo fica salvo neste computador."),
    tabela(["Dia", "Data", "Matéria", "Aula / atividade", "Min.", "Questões", "Acertos", "% acertos", "Meta 80%", "Observação / erros"], linhas, [0, 4, 5, 6, 7]));
}
function pintar(i) {
  const [p, m, cls] = celulasCalculadas(i);
  const pc = document.querySelector(`[data-p="${i}"]`), mt = document.querySelector(`[data-m="${i}"]`);
  if (!pc || !mt) return;
  pc.textContent = p; mt.textContent = m; mt.className = cls;
}

/* ---------- Resumo ---------- */
function viewResumo() {
  const c = perfil.calculo;
  const barra = (p) => h("div", { class: "barra" }, h("i", { class: p !== null && p < c.meta ? "baixo" : "", style: `width:${Math.round((p || 0) * 100)}%` }), h("span", { class: "meta80" }));
  const linhas = c.dias.map((d) => h("tr", {}, h("td", {}, "Dia " + d.dia), h("td", { class: "num" }, d.questoes), h("td", { class: "num" }, d.acertos),
    h("td", { class: "num" }, pct(d.percentual)), h("td", {}, barra(d.percentual)), h("td", { class: d.percentual === null ? "" : d.percentual >= c.meta ? "ok" : "rui" }, d.resultado), h("td", { class: "num" }, d.min_previstos)));
  const s = c.semana;
  linhas.push(h("tr", { class: "dia" }, h("td", {}, "Semana 1"), h("td", { class: "num" }, s.questoes), h("td", { class: "num" }, s.acertos),
    h("td", { class: "num" }, pct(s.percentual)), h("td", {}, barra(s.percentual)), h("td", {}, s.resultado), h("td", { class: "num" }, s.min_previstos)));
  return h("div", {}, h("h1", {}, "Resumo: PRF " + perfil.nome),
    h("p", { class: "sub" }, "O dia é medido pelo % de acertos. Meta: 80%. A linha preta na barra marca os 80%."),
    h("div", { class: "grade" },
      h("div", { class: "card" }, h("div", { class: "mut" }, "Acertos na semana"), h("div", { class: "num-grande" }, pct(s.percentual) || "sem dados")),
      h("div", { class: "card" }, h("div", { class: "mut" }, "Questões feitas"), h("div", { class: "num-grande" }, s.questoes)),
      h("div", { class: "card" }, h("div", { class: "mut" }, "Minutos previstos"), h("div", { class: "num-grande" }, s.min_previstos))),
    tabela(["Dia", "Questões", "Acertos", "% do dia", "", "Resultado", "Min. previstos"], linhas, [1, 2, 3, 6]));
}

/* ---------- Resumos e Anki ---------- */
async function viewResumos(rid) {
  const lista = await api("/api/resumos");
  const raiz = h("div", {}, h("h1", {}, "Resumos e Anki"),
    h("p", { class: "sub" }, "Resumo inteligente de cada aula: só pontos importantes e pegadinhas. Baixe o PDF para ler e o APKG para importar no Anki (arquivo, Importar) e treinar os cartões."));
  lista.forEach((r) => raiz.append(h("div", { class: "card" },
    h("h3", {}, r.titulo), h("div", { class: "mut" }, r.materia + " · " + r.aula),
    h("p", {}, r.n_pegadinhas + " pegadinhas · " + r.n_decorar + " para decorar · " + r.n_erros + " erros do Gran"),
    h("a", { class: "botao", href: `/baixar/${r.id}.pdf` }, "Baixar PDF"), " ",
    h("a", { class: "botao", href: `/baixar/${r.id}.apkg` }, "Baixar APKG (Anki)"), " ",
    h("a", { class: "botao sec", href: "#resumos/" + r.id }, "Ler aqui"))));
  if (rid) raiz.append(await detalheResumo(rid));
  return raiz;
}
async function detalheResumo(rid) {
  const r = await api("/api/resumo/" + encodeURIComponent(rid));
  const d = h("div", {}, h("h2", {}, r.titulo), h("p", { class: "mut" }, r.nota), h("h2", {}, "Pegadinhas: item, gabarito e motivo"),
    tabela(["Se a questão diz...", "Gabarito", "Por quê"], r.pegadinhas.map((p) => h("tr", {},
      h("td", {}, p.frente.replace("Certo ou Errado? ", "")), h("td", { class: "rui" }, p.gabarito.charAt(0) + p.gabarito.slice(1).toLowerCase()), h("td", {}, p.motivo + " (" + p.fonte + ")")))),
    h("h2", {}, "Decorar"), h("ul", { class: "lista" }, r.decorar.map((x) => h("li", {}, h("b", {}, x.frente), " ", x.gabarito))));
  r.tabelas.forEach((t) => {
    d.append(h("h2", {}, t.titulo)); if (t.nota) d.append(h("p", { class: "mut" }, t.nota));
    d.append(tabela(t.colunas, t.linhas.map((l) => h("tr", {}, l.map((v) => h("td", {}, v))))));
    if (t.rodape) d.append(h("p", { class: "mut" }, t.rodape));
  });
  r.listas.forEach((l) => d.append(h("h2", {}, l.titulo), h("ul", { class: "lista" }, l.itens.map((i) => h("li", {}, i)))));
  d.append(h("h2", {}, "Itens em dúvida: antes e agora"),
    tabela(["Item", "Antes (suas notas)", "Agora (texto oficial)", "Situação"], r.duvidas.map((x) => h("tr", {}, h("td", {}, x.item), h("td", {}, x.antes), h("td", {}, x.agora), h("td", {}, x.situacao)))));
  d.append(h("h2", {}, "Erros do Gran: ficha de conferência"),
    h("p", { class: "mut" }, "Cada erro é comparado com a referência oficial. O veredito diz se confere com a lei, se é erro do Gran, se é informação antiga ou se ainda precisa de confirmação."));
  r.erros.forEach((e) => {
    const c = e.conferencia, [rot, cls] = VEREDITOS[c.veredito] || [c.veredito, "av"];
    d.append(h("div", { class: "card" }, h("h3", {}, e.id + " · " + e.fonte), h("p", {}, e.frente.replace("Certo ou Errado? ", "")),
      h("p", {}, h("b", {}, "Gabarito pela lei: "), e.gabarito.charAt(0) + e.gabarito.slice(1).toLowerCase(), " · ", h("span", { class: "selo " + cls }, rot)),
      h("p", {}, h("b", {}, "Referência oficial: "), c.referencia, ". ", c.observacao),
      h("p", { class: "mut" }, "Gabarito do Gran: " + c.gabarito_gran + ". Marcas do Gran: " + c.marcas_gran + ".")));
  });
  d.append(h("p", { class: "mut" }, "Fonte: ", externo(r.fonte.url, r.fonte.texto), ", lido em " + r.fonte.lido_em + ". " + r.fonte.lidos_em_resumo));
  return d;
}

/* ---------- Navegação ---------- */
async function rotear() {
  const [aba, arg] = (location.hash.slice(1) || "coordenadas").split("/");
  const ativa = MENU.some((m) => m[0] === aba) ? aba : "coordenadas";
  $("#nav").replaceChildren(...MENU.map(([id, nome]) => h("a", { href: "#" + id, class: id === ativa ? "ativo" : "" }, nome)));
  try {
    perfil = await api("/api/perfil/" + perfilId);
    const v = ativa === "coordenadas" ? viewCoordenadas() : ativa === "diario" ? viewDiario() : ativa === "resumo" ? viewResumo() : await viewResumos(arg);
    main.replaceChildren(v);
  } catch (e) { main.replaceChildren(h("div", { class: "card" }, "Erro ao carregar: " + e.message)); }
}
function pintarPerfis() {
  $("#perfil").replaceChildren(...perfis.map((p) => h("button", { class: p.id === perfilId ? "ativo" : "", type: "button",
    onclick: () => { perfilId = p.id; try { localStorage.setItem("perfil", p.id); } catch (_) {} pintarPerfis(); rotear(); } }, p.nome)));
}
(async function iniciar() {
  document.body.append(h("div", { id: "msg", role: "status" }));
  perfis = await api("/api/perfis");
  let salvo = null; try { salvo = localStorage.getItem("perfil"); } catch (_) {}
  perfilId = perfis.some((p) => p.id === salvo) ? salvo : perfis[0].id;
  pintarPerfis();
  window.addEventListener("hashchange", rotear);
  rotear();
})();
