"use strict";
const $ = (s) => document.querySelector(s);
const main = $("#conteudo");
const ICONES = {
  coordenadas: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M15.5 8.5l-2 5-5 2 2-5z"/></svg>',
  diario: '<svg viewBox="0 0 24 24"><rect x="4" y="5" width="16" height="15" rx="2"/><path d="M8 3v4M16 3v4M4 10h16"/></svg>',
  resumo: '<svg viewBox="0 0 24 24"><path d="M5 20V10M12 20V4M19 20v-7"/></svg>',
  resumos: '<svg viewBox="0 0 24 24"><path d="M6 3h9l4 4v14H6z"/><path d="M14 3v5h5M9 13h7M9 17h7"/></svg>'
};
const MENU = [["coordenadas", "Coordenadas"], ["diario", "Diário"], ["resumo", "Resumo"], ["resumos", "Resumos e Anki"]];
const VEREDITOS = { confere: ["Confere com a lei", "ok"], erro_gran: ["Erro do Gran", "erro"], informacao_antiga: ["Informação antiga", "aviso"], a_confirmar: ["A confirmar", "aviso"] };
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
        h("div", {}, h("div", { class: "nome" }, c.nome), h("div", { class: "mut" }, "Código " + c.codigo + ". " + c.base + " " + c.observacao)),
        externo(c.link, "Abrir curso no Gran", "botao")),
      h("div", { class: "aviso-ed" }, perfil.aviso_edital)));
  const dias = {};
  perfil.coordenadas.forEach((x) => (dias[x.dia] = dias[x.dia] || []).push(x));
  Object.keys(dias).forEach((d) => {
    const min = dias[d].reduce((s, x) => s + x.duracao, 0);
    raiz.append(h("div", { class: "card dia" },
      h("div", { class: "dia-topo" }, "Dia " + d, h("span", {}, min + " min de vídeo e revisão")),
      dias[d].map((x) => h("div", { class: "tarefa" },
        h("div", { class: "t-mat" }, h("b", {}, x.materia), h("span", { class: "mut" }, x.onde),
          x.meta === "Enviar" ? h("span", { class: "tag env" }, "Enviar foto") : null,
          x.resumo ? h("div", {}, h("a", { class: "botao sec peq", href: "#resumos/" + x.resumo }, "Meu resumo")) : null),
        h("div", {}, h("span", { class: "rot" }, "Assistir · " + x.duracao + " min"), x.videos),
        h("div", {}, h("span", { class: "rot" }, "Material"), x.pdf),
        h("div", {}, h("span", { class: "rot" }, "Questões"), x.caderno)))));
  });
  raiz.append(h("details", {}, h("summary", {}, "Temas de redação"),
    h("div", { style: "margin-top:10px" }, tabela(["Quando", "Origem", "Tema", "Aspectos a abordar", "Situação"], perfil.temas_redacao.map((t) => h("tr", {}, t.map((v) => h("td", {}, v)))))),
    h("p", { class: "mut" }, perfil.obs_redacao)));
  return raiz;
}

/* ---------- Diário ---------- */
function calcLinha(i) {
  const e = perfil.estado[String(i)] || {};
  return e.questoes ? (e.acertos || 0) / e.questoes : null;
}
function pintar(i) {
  const td = document.querySelector(`[data-p="${i}"]`);
  if (!td) return;
  const p = calcLinha(i);
  td.textContent = pct(p); td.className = "num " + classePct(p, perfil.calculo.meta);
}
function viewDiario() {
  const linhas = []; let ultimo = null;
  perfil.diario.forEach((l, i) => {
    if (l.dia !== ultimo) { ultimo = l.dia; linhas.push(h("tr", { class: "grupo" }, h("td", { colspan: 6 }, "Dia " + l.dia + " · " + l.data.split("-").reverse().join("/")))); }
    const e = perfil.estado[String(i)] || {};
    const q = h("input", { type: "number", min: 0, max: 1000, value: e.questoes ?? "", "aria-label": "Questões feitas" });
    const a = h("input", { type: "number", min: 0, max: 1000, value: e.acertos ?? "", "aria-label": "Acertos" });
    const o = h("input", { type: "text", class: "obs", value: e.obs ?? "", "aria-label": "Observação", placeholder: "erros, dúvidas" });
    const salvar = async () => {
      try {
        perfil = await api(`/api/perfil/${perfilId}/diario/${i}`, { method: "PUT", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ questoes: q.value, acertos: a.value, obs: o.value }) });
        pintar(i); aviso("Salvo.", true);
      } catch (err) {
        const s = perfil.estado[String(i)] || {};
        q.value = s.questoes ?? ""; a.value = s.acertos ?? ""; o.value = s.obs ?? "";
        aviso(err.message);
      }
    };
    [q, a, o].forEach((x) => x.addEventListener("change", salvar));
    setTimeout(() => pintar(i));
    linhas.push(h("tr", {}, h("td", {}, h("b", {}, l.materia), h("div", { class: "mut" }, l.atividade)), h("td", { class: "num" }, l.min_previstos),
      h("td", { class: "num" }, q), h("td", { class: "num" }, a), h("td", { "data-p": i, class: "num" }), h("td", {}, o)));
  });
  return h("div", {}, h("h1", {}, "Diário"), h("p", { class: "sub" }, "Anote as questões feitas e os acertos. Salva sozinho. Verde = 80% ou mais."),
    tabela(["Aula / atividade", "Min.", "Questões", "Acertos", "%", "Observação"], linhas, [1, 2, 3, 4]));
}

/* ---------- Resumo ---------- */
function viewResumo() {
  const c = perfil.calculo, s = c.semana;
  const barra = (p) => h("div", { class: "barra" }, h("i", { class: p !== null && p < c.meta ? "baixo" : "", style: `width:${Math.round((p || 0) * 100)}%` }), h("span", { class: "m80" }));
  const linhas = c.dias.map((d) => h("tr", {}, h("td", {}, "Dia " + d.dia), h("td", { class: "num" }, d.questoes), h("td", { class: "num" }, d.acertos),
    h("td", { class: "num " + classePct(d.percentual, c.meta) }, pct(d.percentual)), h("td", {}, barra(d.percentual)), h("td", { class: classePct(d.percentual, c.meta) }, d.resultado)));
  return h("div", {}, h("h1", {}, "Resumo"), h("p", { class: "sub" }, "O dia é medido pelo % de acertos. A linha na barra marca os 80%."),
    h("div", { class: "grade" },
      h("div", { class: "card" }, h("div", { class: "meta" }, "Acertos na semana"), h("div", { class: "grande " + classePct(s.percentual, c.meta) }, pct(s.percentual) || "sem dados")),
      h("div", { class: "card" }, h("div", { class: "meta" }, "Questões feitas"), h("div", { class: "grande" }, s.questoes)),
      h("div", { class: "card" }, h("div", { class: "meta" }, "Minutos previstos"), h("div", { class: "grande" }, s.min_previstos))),
    tabela(["Dia", "Questões", "Acertos", "%", "", "Resultado"], linhas, [1, 2, 3]));
}

/* ---------- Resumos e Anki ---------- */
async function viewResumos(rid) {
  const lista = await api("/api/resumos");
  const raiz = h("div", {}, h("h1", {}, "Resumos e Anki"),
    h("p", { class: "sub" }, "Só pontos importantes e pegadinhas. O APKG se importa no Anki (Arquivo, Importar)."));
  lista.forEach((r) => raiz.append(h("div", { class: "card" }, h("h3", {}, r.titulo), h("div", { class: "mut" }, r.materia + " · " + r.aula + " · " + r.n_pegadinhas + " pegadinhas, " + r.n_decorar + " para decorar, " + r.n_erros + " erros do Gran"),
    h("div", { style: "margin-top:12px;display:flex;gap:8px;flex-wrap:wrap" },
      h("a", { class: "botao", href: `/baixar/${r.id}.pdf` }, "Baixar PDF"), h("a", { class: "botao", href: `/baixar/${r.id}.apkg` }, "Baixar APKG (Anki)"),
      h("a", { class: "botao sec", href: "#resumos/" + r.id }, "Ler aqui")))));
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
  d.append(h("h2", {}, "Erros do Gran: ficha de conferência"));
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

/* ---------- Navegação ---------- */
async function rotear() {
  const [aba, arg] = (location.hash.slice(1) || "coordenadas").split("/");
  const ativa = MENU.some((m) => m[0] === aba) ? aba : "coordenadas";
  $("#nav").replaceChildren(...MENU.map(([id, nome]) => h("a", { href: "#" + id, "aria-current": id === ativa ? "page" : null }, icone(id), nome)));
  try {
    perfil = await api("/api/perfil/" + perfilId);
    const v = ativa === "coordenadas" ? viewCoordenadas() : ativa === "diario" ? viewDiario() : ativa === "resumo" ? viewResumo() : await viewResumos(arg);
    main.replaceChildren(v);
    window.scrollTo(0, 0);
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
    rotear();
  } catch (e) { main.replaceChildren(h("div", { class: "card" }, "Não consegui carregar os dados: " + e.message + ". Confira se o servidor está rodando e se a pasta coordenadas/dados existe.")); }
})();
