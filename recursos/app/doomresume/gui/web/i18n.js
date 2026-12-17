// Idioma da interface (Português / English).
//
// O app é escrito em português. Em inglês, este arquivo troca os textos da tela na hora em que
// eles aparecem, usando o dicionário de i18n_en.js (texto em português -> texto em inglês).
// Assim o app.js continua igual: qualquer texto novo em português que não estiver no dicionário
// só aparece em português, sem quebrar nada.
//
// No dicionário, "{}" casa com qualquer trecho (um número, um nome...) e reaparece no mesmo lugar
// da tradução ("{0}", "{1}"... trocam a ordem). I18N_EN_REGRAS cobre os casos com plural.
// Textos que a pessoa escreveu (caixas de texto, títulos, falas) não são traduzidos.
(function () {
  "use strict";
  const CHAVE = "idioma_ui";
  const ATRIBUTOS = ["placeholder", "title", "aria-label"];
  const IGNORAR = new Set(["SCRIPT", "STYLE", "TEXTAREA", "CODE", "INPUT"]);

  function inicial() {
    const s = localStorage.getItem(CHAVE);
    if (s === "pt" || s === "en") return s;
    return /^pt/i.test(navigator.language || "pt") ? "pt" : "en";  // 1ª vez: segue o idioma do Windows
  }
  let lingua = inicial();

  // ---------------------------------------------------------------- dicionário
  const exatos = new Map();
  const modelos = [];
  const escRe = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const modelosAtributo = [];  // "@...": só em title/placeholder/aria-label
  for (const [chave, en] of Object.entries(window.I18N_EN || {})) {
    const pt = chave.replace(/^@/, "");
    if (chave[0] === "@") {
      modelosAtributo.push([new RegExp("^" + pt.split("{}").map(escRe).join("([\\s\\S]+?)") + "$"), en]);
    } else if (pt.includes("{}")) {
      modelos.push([new RegExp("^" + pt.split("{}").map(escRe).join("([\\s\\S]+?)") + "$"), en, pt.replace(/\{\}/g, "").length]);
    } else {
      exatos.set(pt, en);
      const junto = pt.replace(/\s+/g, " ");
      if (junto !== pt && !exatos.has(junto)) exatos.set(junto, en);
    }
  }
  // títulos de grupo em maiúsculas ("TEMPERAMENTO") usam a mesma tradução
  for (const [pt, en] of [...exatos]) {
    const up = pt.toUpperCase();
    if (up !== pt && !exatos.has(up) && pt.length < 40) exatos.set(up, en.toUpperCase());
  }
  // regras com plural vêm antes dos modelos genéricos
  modelos.sort((a, b) => b[2] - a[2]);  // o modelo mais específico (mais texto fixo) primeiro
  const regras = (window.I18N_EN_REGRAS || []).concat(modelos);

  const cache = new Map();
  function trecho(s) {
    // o pedaço que um "{}" pegou: traduz se for um texto conhecido (ex.: o nome de uma etapa)
    const m = s.match(/^(\s*)([\s\S]*?)(\s*)$/);
    const t = m[2].length < 120 ? traduzirNucleo(m[2]) : exatos.get(m[2]);
    return t === undefined ? s : m[1] + t + m[3];
  }
  function preencher(en, grupos) {
    let i = 0;
    return en.replace(/\{(\d*)\}/g, (_, n) => {
      const g = grupos[n === "" ? i++ : Number(n)];
      return g == null ? "" : trecho(g);
    });
  }
  function traduzirNucleo(s) {
    let t = exatos.get(s);
    if (t !== undefined) return t;
    const junto = s.replace(/\s+/g, " ");
    t = exatos.get(junto);
    if (t !== undefined) return t;
    for (const [re, en] of regras) {
      const g = s.match(re);
      if (g) return typeof en === "function" ? en(...g.slice(1)) : preencher(en, g.slice(1));
    }
    const emoji = s.match(/^([^\p{L}\p{N}"'(+⚠]+)(\p{L}[\s\S]*)$/u);  // "🧠 Brainrot clássico"
    if (emoji) {
      const t = traduzirNucleo(emoji[2]);
      if (t !== undefined) return emoji[1] + t;
    }
    if (s.includes(" · ")) {  // ex.: "3 páginas · 12 mil caracteres": traduz cada parte
      const partes = s.split(" · ").map((p) => { const t = traduzirNucleo(p); return t === undefined ? p : t; });
      const r = partes.join(" · ");
      if (r !== s) return r;
    }
    return undefined;
  }
  function traduzir(s, emAtributo = false) {
    if (lingua !== "en" || !s || !/[A-Za-zÀ-ú]/.test(s)) return s;
    const chaveCache = (emAtributo ? "@" : "") + s;
    if (cache.has(chaveCache)) return cache.get(chaveCache);
    const m = s.match(/^(\s*)([\s\S]*?)(\s*)$/);
    let t = traduzirNucleo(m[2]);
    if (t === undefined && emAtributo) {
      for (const [re, en] of modelosAtributo) {
        const g = m[2].match(re);
        if (g) { t = preencher(en, g.slice(1)); break; }
      }
    }
    const r = t === undefined ? s : m[1] + t + m[3];
    if (cache.size > 5000) cache.clear();
    cache.set(chaveCache, r);
    return r;
  }

  // ---------------------------------------------------------------- tela
  function ignorado(el) {
    return !el || IGNORAR.has(el.nodeName) || (el.closest && el.closest("[data-sem-traducao]"));
  }
  function texto(n) {
    if (ignorado(n.parentNode)) return;
    const atual = n.nodeValue;
    if (n.__en !== undefined && atual === n.__en) return;  // já está traduzido
    n.__pt = atual;
    const en = traduzir(atual);
    n.__en = en;
    if (en !== atual) n.nodeValue = en;
  }
  function atributo(el, nome) {
    const campo = el.nodeName === "TEXTAREA" || el.nodeName === "INPUT";  // o texto não, mas a dica sim
    if (campo ? el.closest("[data-sem-traducao]") : ignorado(el)) return;
    const atual = el.getAttribute(nome);
    if (atual == null) return;
    el.__ptA = el.__ptA || {};
    el.__enA = el.__enA || {};
    if (el.__enA[nome] !== undefined && atual === el.__enA[nome]) return;
    el.__ptA[nome] = atual;
    const en = traduzir(atual, true);
    el.__enA[nome] = en;
    if (en !== atual) el.setAttribute(nome, en);
  }
  function percorrer(raiz) {
    if (raiz.nodeType === 3) return texto(raiz);
    if (raiz.nodeType !== 1) return;
    for (const a of ATRIBUTOS) if (raiz.hasAttribute(a)) atributo(raiz, a);
    if (IGNORAR.has(raiz.nodeName) && raiz.nodeName !== "INPUT") return;
    const w = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
    let n;
    while ((n = w.nextNode())) {
      if (n.nodeType === 3) texto(n);
      else for (const a of ATRIBUTOS) if (n.hasAttribute(a)) atributo(n, a);
    }
  }
  function voltarParaPortugues(raiz) {
    const w = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
    let n;
    while ((n = w.nextNode())) {
      if (n.nodeType === 3) {
        if (n.__pt !== undefined && n.nodeValue === n.__en) n.nodeValue = n.__pt;
        n.__en = undefined;
      } else if (n.__ptA) {
        for (const a of Object.keys(n.__ptA)) if (n.getAttribute(a) === n.__enA[a]) n.setAttribute(a, n.__ptA[a]);
        n.__enA = {};
      }
    }
  }

  const observador = new MutationObserver((lista) => {
    if (lingua !== "en") return;
    for (const m of lista) {
      if (m.type === "characterData") texto(m.target);
      else if (m.type === "attributes") atributo(m.target, m.attributeName);
      else m.addedNodes.forEach(percorrer);
    }
  });

  function aplicar() {
    document.documentElement.lang = lingua === "en" ? "en" : "pt-BR";
    document.querySelectorAll("[data-lingua]").forEach((b) => b.classList.toggle("on", b.dataset.lingua === lingua));
    if (lingua === "en") percorrer(document.body);
    else voltarParaPortugues(document.body);
  }

  function trocar(nova) {
    if (nova !== "pt" && nova !== "en") return;
    lingua = nova;
    localStorage.setItem(CHAVE, nova);
    cache.clear();
    aplicar();
    // o servidor usa isso nos avisos do Windows
    fetch("/api/preferencias", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ idioma_ui: nova }) }).catch(() => {});
  }

  // confirm/alert também passam pelo dicionário
  const confirmar = window.confirm.bind(window), alertar = window.alert.bind(window);
  window.confirm = (m) => confirmar(traduzir(String(m)));
  window.alert = (m) => alertar(traduzir(String(m)));

  window.I18N = { traduzir, trocar, lingua: () => lingua };

  document.addEventListener("DOMContentLoaded", () => {
    observador.observe(document.body, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATRIBUTOS });
    document.querySelectorAll("[data-lingua]").forEach((b) => (b.onclick = () => trocar(b.dataset.lingua)));
    aplicar();
    if (localStorage.getItem(CHAVE) === null) localStorage.setItem(CHAVE, lingua);
    fetch("/api/preferencias", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ idioma_ui: lingua }) }).catch(() => {});
  });
})();
