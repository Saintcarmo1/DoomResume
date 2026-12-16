"use strict";
// Tela do DoomResume. Conversa só com o servidor local (servidor.py).

const $ = (s) => document.querySelector(s);
const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const S = {
  tela: "novo", sistema: null, projetos: [], op: {}, projeto: localStorage.getItem("projeto") || null,
  info: null, ep: 1, vid: 1, trabalho: null, upload: null,
};

const NOMES_ESTILO = { brainrot: "Brainrot", fofoca: "Fofoca", professor_maluco: "Professor maluco" };
const nomeEstilo = (e) => NOMES_ESTILO[e] || e.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
const CORES = ["#F2994A", "#6FCF97", "#BB6BD9", "#56CCF2", "#EB5757", "#F2C94C", "#9C86FF"];
const cor = (t) => CORES[[...t].reduce((a, c) => a + c.charCodeAt(0), 0) % CORES.length];
const fmtDur = (s) => (s == null ? "" : s < 60 ? `${Math.round(s)} s` : `${Math.floor(s / 60)} min ${String(Math.round(s % 60)).padStart(2, "0")} s`);
const fmtTempo = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;

// ------------------------------------------------------------------ servidor
async function api(caminho, opcoes = {}) {
  const r = await fetch(caminho, opcoes);
  if (!r.ok) {
    let msg = `Erro ${r.status}`;
    try {
      const d = (await r.json()).detail;
      // erro de validação do FastAPI vem como lista: mostra só os textos
      msg = Array.isArray(d) ? d.map((x) => x.msg || String(x)).join("; ") : (d || msg);
    } catch (_) { /* sem corpo */ }
    throw new Error(msg);
  }
  return r.headers.get("content-type")?.includes("json") ? r.json() : r;
}
const enviarJSON = (caminho, metodo, dados) =>
  api(caminho, { method: metodo, headers: { "Content-Type": "application/json" }, body: JSON.stringify(dados) });

let timerAviso;
function aviso(msg, erro = false) {
  const el = $("#aviso");
  el.textContent = msg;
  el.className = "aviso on" + (erro ? " erro" : "");
  clearTimeout(timerAviso);
  timerAviso = setTimeout(() => (el.className = "aviso"), erro ? 6000 : 3000);
}

// ------------------------------------------------------------------ navegação
const TITULOS = {
  novo: ["Novo material", "Escolha o arquivo e como os vídeos vão ficar"],
  roteiros: ["Roteiros", "Revise e edite antes de gerar"],
  gerando: ["Gerando", ""],
  videos: ["Vídeos", ""],
  personalidades: ["Personalidades", "Como o narrador fala e se comporta"],
  vozes: ["Vozes", "Escolha, crie ou clone a voz do narrador"],
  biblioteca: ["Biblioteca", "Gameplay, músicas e imagens que entram nos vídeos"],
};

function ir(tela) {
  S.tela = tela;
  document.querySelectorAll(".tela").forEach((t) => t.classList.toggle("on", t.id === `tela-${tela}`));
  document.querySelectorAll("[data-ir]").forEach((b) => b.classList.toggle("on", b.dataset.ir === tela));
  desenharTopo();
  if (tela === "roteiros") { desenharRoteiros(); carregarListaImagens(); }
  if (tela === "videos") desenharVideos();
  if (tela === "gerando") desenharTrabalho();
  if (tela === "personalidades") abrirPersonalidades();
  if (tela === "vozes") carregarVozes();
  if (tela === "biblioteca") carregarBiblioteca();
  else if (BIB.tocando) { $("#audio-amostra").pause(); BIB.tocando = null; }
}

function desenharTopo() {
  const [t, sub] = TITULOS[S.tela];
  $("#titulo").textContent = t;
  $("#subtitulo").textContent = ["novo", "personalidades", "vozes", "biblioteca"].includes(S.tela) ? sub : (S.info ? S.info.titulo : sub);
}

// ------------------------------------------------------------------ sistema e projetos
// Trocar a placa troca os modelos padrão: guarda a escolha e pega o modelo novo do servidor.
async function trocarPlaca(v) {
  S.op.placa = v;
  await enviarJSON("/api/preferencias", "POST", { placa: v }).catch(() => {});
  const s = await api("/api/sistema").catch(() => null);
  if (s) { S.sistema = s; S.op.modelo = s.padrao.modelo; }
  desenharOpcoes();
}
async function carregarSistema(primeira = false) {
  try {
    S.sistema = await api("/api/sistema");
  } catch (e) {
    $("#txt-status").textContent = "Servidor fora do ar";
    return;
  }
  const s = S.sistema;
  if (primeira) S.op = { ...s.padrao };
  $("#luz-ollama").classList.toggle("ok", s.ollama);
  $("#txt-status").textContent = (s.ollama ? "Ollama ativo" : "Ollama desligado") + (s.gpu ? ` · ${s.gpu.nome}` : "");
  const vram = $("#vram");
  vram.hidden = !s.gpu;
  if (s.gpu) vram.textContent = `VRAM ${(s.gpu.usado_mb / 1024).toFixed(1).replace(".", ",")} / ${Math.round(s.gpu.total_mb / 1024)} GB`;
  // Vozes, estilos ou modelos mudaram (ex.: acabou de criar as vozes): redesenha as opções.
  const assinatura = JSON.stringify([s.vozes, s.estilos, s.modelos]);
  if (primeira || assinatura !== S.assinaturaSistema) desenharOpcoes();
  else desenharInfosAssets();
  S.assinaturaSistema = assinatura;
}

async function carregarProjetos() {
  try { S.projetos = await api("/api/projetos"); } catch (_) { return; }
  const box = $("#recentes");
  box.innerHTML = S.projetos.filter((p) => !p.oculto).slice(0, 12).map((p) =>
    `<div class="recente"><button class="nav${p.nome === S.projeto ? " on" : ""}" data-projeto="${esc(p.nome)}" title="${esc(p.material || p.nome)}">
      <span class="ponto" style="background:${cor(p.nome)}"></span><span class="texto">${esc(p.titulo)}</span></button>
      <button class="tirar-recente" data-tirar-recente="${esc(p.nome)}" title="Tirar dos Recentes ou apagar" aria-label="Tirar ${esc(p.titulo)} dos Recentes">×</button></div>`).join("")
    || `<div class="dica" style="padding: 0 12px">Nada ainda</div>`;
}

// Limpar a lista Recentes: só tirar da lista (os arquivos ficam) ou apagar o material e os vídeos de vez.
function tirarRecente(nome) {
  const p = (S.projetos || []).find((x) => x.nome === nome) || { titulo: nome, videos: 0 };
  $("#recente-nome").textContent = p.titulo;
  $("#recente-info").textContent = p.videos ? `${p.videos} vídeo${p.videos > 1 ? "s" : ""} na pasta saida\\${nome}. Tirar dos Recentes só esconde da lista: os arquivos ficam.` : `Pasta saida\\${nome}. Tirar dos Recentes só esconde da lista: os arquivos ficam.`;
  const fim = async (rota, opcoes, msg) => {
    $("#dlg-recente").close();
    try {
      await api(rota, opcoes);
      if (S.projeto === nome) { S.projeto = null; S.info = null; localStorage.removeItem("projeto"); }
      await carregarProjetos();
      if (S.tela !== "novo" && !S.projeto) ir("novo");
      aviso(msg);
    } catch (e) { aviso(e.message, true); }
  };
  $("#recente-ocultar").onclick = () => fim(`/api/projetos/${encodeURIComponent(nome)}/ocultar`, { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" },
    "Tirado dos Recentes. Os arquivos continuam na pasta saida.");
  $("#recente-apagar").onclick = () => {
    if (!confirm(`Apagar "${p.titulo}" de vez? O material, os roteiros e os vídeos somem da pasta saida. Não dá para desfazer.`)) return;
    fim(`/api/projetos/${encodeURIComponent(nome)}`, { method: "DELETE" }, "Material e vídeos apagados.");
  };
  $("#dlg-recente").showModal();
}

async function carregarProjeto(nome) {
  S.projeto = nome;
  if (!nome) { S.info = null; return; }
  localStorage.setItem("projeto", nome);
  try {
    S.info = await api(`/api/projetos/${encodeURIComponent(nome)}`);
  } catch (_) {
    S.info = null; S.projeto = null; localStorage.removeItem("projeto");
  }
  if (S.info) {
    const n = S.info.lista.length;
    if (S.ep > n) S.ep = 1;
    if (S.vid > n) S.vid = 1;
  }
}

async function abrirProjeto(nome) {
  await carregarProjeto(nome);
  await carregarProjetos();
  mostrarArquivo();
  if (!S.info) return ir("novo");
  const pronto = (S.info.lista || []).find((e) => e.video);  // abre no primeiro vídeo que já existe
  if (pronto && !(S.info.lista || []).some((e) => e.numero === S.vid && e.video)) S.vid = pronto.numero;
  ir(S.info.videos ? "videos" : S.info.roteiros ? "roteiros" : "novo");
}

// ------------------------------------------------------------------ novo material
function pilulas(el, itens, atual, aoEscolher) {
  el.innerHTML = itens.map(([v, rot]) => `<button data-v="${esc(v)}" class="${String(v) === String(atual) ? "on" : ""}">${esc(rot)}</button>`).join("");
  el.querySelectorAll("button").forEach((b) => (b.onclick = () => aoEscolher(b.dataset.v)));
}

function desenharOpcoes() {
  const s = S.sistema, op = S.op;
  const modelos = s.modelos.length ? s.modelos : [op.modelo];
  if (!modelos.includes(op.modelo)) modelos.unshift(op.modelo);
  $("#modelo").innerHTML = modelos.map((m) => `<option ${m === op.modelo ? "selected" : ""}>${esc(m)}</option>`).join("");
  pilulas($("#modos"), [["serie", "Série de vídeos"], ["unico", "Vídeo único"]], op.modo, (v) => { op.modo = v; desenharOpcoes(); });
  // Idioma e sotaque: muda o roteiro, as legendas e quais vozes aparecem (cada idioma tem as suas).
  const idiomas = s.idiomas || [{ id: "pt-BR", nome: "Português (Brasil)" }];
  op.idioma = idiomas.some((i) => i.id === op.idioma) ? op.idioma : "pt-BR";
  $("#idioma").innerHTML = idiomas.map((i) => `<option value="${esc(i.id)}" ${i.id === op.idioma ? "selected" : ""}>${esc(i.nome)}</option>`).join("");
  const nomeIdioma = (idiomas.find((i) => i.id === op.idioma) || idiomas[0]).nome;
  const vozesIdioma = s.vozes.filter((v) => (v.idioma || "pt-BR") === op.idioma);
  // A voz salva pode não existir mais (ou ainda não ter sido criada): fica com a primeira pronta.
  if (vozesIdioma.length && !vozesIdioma.some((v) => v.id === op.voz)) op.voz = vozesIdioma[0].id;
  $("#ouvir").hidden = !vozesIdioma.length;
  if (!vozesIdioma.length) {
    $("#vozes").innerHTML = `<span class="dica">${op.idioma === "pt-BR" ? "Vozes novas ainda não criadas" : `Nenhuma voz em ${esc(nomeIdioma)} ainda`}: usando a voz reserva (Kokoro)</span><button class="btn peq" data-ir="vozes">Criar vozes</button>`;
    $("#vozes").querySelector("[data-ir]").onclick = () => ir("vozes");
  } else if (vozesIdioma.length <= 4) {
    pilulas($("#vozes"), vozesIdioma.map((v) => [v.id, v.nome]), op.voz, (v) => { op.voz = v; desenharOpcoes(); });
    $("#vozes").querySelectorAll("button").forEach((b, i) => (b.title = vozesIdioma[i].descricao));
  } else {
    $("#vozes").innerHTML = `<select class="campo" id="voz-lista" aria-label="Voz">${vozesIdioma.map((v) =>
      `<option value="${esc(v.id)}" ${v.id === op.voz ? "selected" : ""} title="${esc(v.descricao)}">${esc(v.nome)}</option>`).join("")}</select>`;
    $("#voz-lista").onchange = (e) => (op.voz = e.target.value);
  }
  // diálogo: duas pessoas (quem explica usa a Voz acima; quem pergunta, a voz abaixo)
  op.formato = op.formato === "dialogo" ? "dialogo" : "narrador";
  pilulas($("#formatos"), [["narrador", "Um narrador"], ["dialogo", "Diálogo (professor e aluno)"]], op.formato, (v) => { op.formato = v; desenharOpcoes(); });
  $("#linha-voz-b").hidden = op.formato !== "dialogo";
  if (vozesIdioma.length && !vozesIdioma.some((v) => v.id === op.voz_dialogo)) op.voz_dialogo = (vozesIdioma.find((v) => v.id !== op.voz) || vozesIdioma[0]).id;
  $("#voz-b").innerHTML = vozesIdioma.length
    ? vozesIdioma.map((v) => `<option value="${esc(v.id)}" ${v.id === op.voz_dialogo ? "selected" : ""}>${esc(v.nome)}</option>`).join("")
    : `<option value="">Voz reserva (Kokoro)</option>`;
  op.desempenho = ["leve", "equilibrado", "maximo"].includes(op.desempenho) ? op.desempenho : "equilibrado";
  pilulas($("#desempenhos"), [["leve", "Leve"], ["equilibrado", "Equilibrado"], ["maximo", "Máximo"]], op.desempenho, (v) => { op.desempenho = v; desenharOpcoes(); });
  const dicasDes = { leve: "Dá para usar o PC normalmente enquanto gera (fica mais lento).", equilibrado: "Gera rápido e deixa o PC respondendo.", maximo: "O mais rápido: o PC fica pesado enquanto gera." };
  $("#desempenhos").querySelectorAll("button").forEach((b) => (b.title = dicasDes[b.dataset.v]));
  const placas = [["auto", "Automática (detecta a placa)"], ["3", "3 a 4 GB (mínimo)"], ["6", "6 GB"], ["8", "8 GB"],
    ["12", "12 GB"], ["24", "24 GB ou mais"], ["personalizado", "Personalizado (config.yaml)"]];
  const dicasPlaca = { auto: "Olha a memória da sua placa e escolhe sozinho.", "3": "Gemma 4 E2B e a voz 0.6B: o mínimo para rodar.",
    "6": "Gemma 4 E4B e a voz 0.6B, mais leve.", "8": "Gemma 4 E4B e a voz 1.7B.", "12": "Gemma 4 12B e a voz 1.7B.",
    "24": "Gemma 4 26B e a voz 1.7B: o melhor.", personalizado: "Não troca nada: vale o modelo escolhido acima e o recursos\\config.yaml." };
  op.placa = placas.some(([v]) => v === String(op.placa)) ? String(op.placa) : "auto";
  $("#placa").innerHTML = placas.map(([v, r]) => `<option value="${v}" ${v === op.placa ? "selected" : ""} title="${esc(dicasPlaca[v])}">${r}</option>`).join("");
  $("#placa").title = dicasPlaca[op.placa];
  $("#placa").onchange = (e) => trocarPlaca(e.target.value);
  op.quiz = op.quiz !== false;
  $("#quiz").classList.toggle("on", op.quiz);
  $("#quiz").setAttribute("aria-checked", String(op.quiz));
  desenharSelectPerfil();
  if (document.activeElement !== $("#instrucoes")) $("#instrucoes").value = op.instrucoes || "";
  const n = parseInt(op.episodios, 10);
  $("#qtd").textContent = op.modo === "unico" ? "1 vídeo longo" : n > 0 ? `${n} vídeo${n > 1 ? "s" : ""}` : "Automático";
  $("#menos").disabled = $("#mais").disabled = op.modo === "unico";
  desenharVelocidade();
  $("#musica").classList.toggle("on", !!op.musica);
  $("#musica").setAttribute("aria-checked", String(!!op.musica));
  $("#voz-troca").innerHTML = s.vozes.map((v) => `<option value="${esc(v.id)}" ${v.id === op.voz ? "selected" : ""}>${esc(v.nome)}</option>`).join("");
  desenharInfosAssets();
  desenharEstimativa();
  desenharFavoritos();
  desenharResumoAvancadas();
}

function desenharResumoAvancadas() {
  const op = S.op, n = parseInt(op.episodios, 10);
  const formato = op.modo === "unico" ? "vídeo único" : n > 0 ? `série de ${n} vídeo${n > 1 ? "s" : ""}` : "série automática";
  const idi = op.idioma && op.idioma !== "pt-BR" ? ((S.sistema.idiomas || []).find((i) => i.id === op.idioma) || {}).nome : "";
  $("#avancadas-resumo").textContent = [idi, op.modelo, formato, op.formato === "dialogo" ? "diálogo" : "",
    op.quiz === false ? "" : "com quiz", op.musica ? "com música" : "sem música"].filter(Boolean).join(" · ");
}

// Com uma personalidade escolhida, a velocidade (e talvez a voz) vêm dela: a tela mostra isso
// em vez de deixar o controle parecendo que funciona.
const perfilAtivo = () => todosPerfis().find((p) => p.id === S.op.perfil) || null;
let previaPerfilAtivo = { id: null, dados: null };

async function compilarPerfilAtivo() {
  const p = perfilAtivo();
  if (!p) return null;
  if (previaPerfilAtivo.id !== p.id) {
    try { previaPerfilAtivo = { id: p.id, dados: await enviarJSON("/api/personalidades/previa", "POST", p) }; }
    catch (_) { return null; }
  }
  return previaPerfilAtivo.dados;
}

async function desenharVelocidade() {
  const op = S.op, p = perfilAtivo();
  const slider = $("#velocidade"), txt = $("#vel-txt"), dica = $("#perfil-dica");
  slider.disabled = !!p;
  if (!p) {
    slider.value = op.velocidade;
    txt.textContent = `${Number(op.velocidade).toFixed(2).replace(".", ",")}×`;
    txt.title = "";
    $("#perfil-dica-linha").hidden = true;
    return;
  }
  const c = await compilarPerfilAtivo();
  if ((perfilAtivo() || {}).id !== p.id) return; // trocou de novo enquanto calculava
  const vel = c && c.velocidade ? Number(c.velocidade) : op.velocidade;
  slider.value = vel;
  txt.textContent = `${vel.toFixed(2).replace(".", ",")}×`;
  txt.title = `Definida pelo ritmo da personalidade "${p.nome}"`;
  if (dica) {
    const voz = p.voz && S.sistema.vozes.find((v) => v.id === p.voz);
    $("#perfil-dica-linha").hidden = false;
    dica.textContent = `Com "${p.nome}", a velocidade vem do ritmo da personalidade`
      + (voz ? ` e a voz usada é ${voz.nome}.` : ".");
  }
}

function desenharInfosAssets() {
  const s = S.sistema;
  const g = $("#gameplay-info");
  g.textContent = s.gameplay ? `Sortear de recursos/gameplay (${s.gameplay} vídeo${s.gameplay > 1 ? "s" : ""})` : "Nenhum vídeo em recursos/gameplay";
  g.classList.toggle("alerta", !s.gameplay);
  $("#musica-info").textContent = s.musicas ? `${s.musicas} música${s.musicas > 1 ? "s" : ""}` : "pasta vazia";
}

function mostrarArquivo() {
  const info = S.upload && S.upload.nome === S.projeto ? S.upload : S.info;
  const tem = !!(info && info.material);
  $("#cartao-arquivo").hidden = !tem;
  $("#gerar-direto").disabled = $("#escrever").disabled = !tem;
  if (tem) {
    const ext = info.material.split(".").pop();
    const fotos = ext.toLowerCase() === "fotos";
    $("#ext-arquivo").textContent = fotos ? "📷" : ext;
    $("#ext-arquivo").style.background = { pdf: "#E5484D", docx: "#2F6FDB", pptx: "#D24726", fotos: "#2E9E57" }[ext.toLowerCase()] || "#6E6D78";
    $("#nome-arquivo").textContent = fotos ? `Fotos: ${info.titulo || info.nome}` : info.material;
    const partes = [];
    if (info.fotos) partes.push(`${info.fotos} foto${info.fotos > 1 ? "s" : ""} (o texto é lido na hora dos roteiros)`);
    else if (info.paginas) partes.push(`${info.paginas} página${info.paginas > 1 ? "s" : ""}`);
    if (info.caracteres) partes.push(info.caracteres < 1000 ? `${info.caracteres} caracteres` : `${Math.round(info.caracteres / 1000)} mil caracteres`);
    if (info.roteiros) partes.push(`${info.roteiros} roteiro${info.roteiros > 1 ? "s" : ""} já escrito${info.roteiros > 1 ? "s" : ""}`);
    $("#info-arquivo").textContent = partes.join(" · ");
  }
  desenharEstimativa();
}

function desenharEstimativa() {
  const info = S.upload && S.upload.nome === S.projeto ? S.upload : S.info;
  const el = $("#estimativa");
  if (!info || !info.caracteres || !S.sistema) { el.hidden = true; return; }
  const c = info.caracteres, op = S.op;
  const n = op.modo === "unico" ? 1 : parseInt(op.episodios, 10) > 0 ? parseInt(op.episodios, 10) : Math.max(1, Math.min(12, Math.round(c / 5000) || 1)); // igual ao roteirista (caracteres_por_video)
  const ate = op.modo !== "unico" && !(parseInt(op.episodios, 10) > 0) && n > 1 ? "até " : "";
  const minRoteiro = Math.max(2, Math.round(c / 4000 + n * 1.5));
  const dur = op.modo === "unico" ? "~2,5 min" : "~1 min";
  el.hidden = false;
  el.innerHTML = `Estimativa: <b>${ate}${n} vídeo${n > 1 ? "s" : ""} de ${dur}</b>, cerca de ${minRoteiro} min para escrever os roteiros e ${n * 2} min para narrar e montar.`
    + (S.sistema.gameplay ? "" : `<br><span class="dica alerta">Coloque pelo menos um vídeo em recursos/gameplay antes de gerar os vídeos.</span>`);
}

const EXT_FOTOS = ["jpg", "jpeg", "png", "webp"];
const ehFoto = (a) => EXT_FOTOS.includes(a.name.split(".").pop().toLowerCase());

function soltouMateriais(arquivos) {
  if (!arquivos || !arquivos.length) return;
  const lista = [...arquivos];
  const fotos = lista.filter(ehFoto);
  // fotos de caderno: várias fotos viram UM material (as páginas, na ordem)
  if (fotos.length && fotos.length === lista.length) return enviarFotos(fotos);
  if (lista.length > 1) return enfileirarVarios(lista.filter((a) => !ehFoto(a)));
  enviarArquivo(lista[0]);
}

async function enviarFotos(fotos) {
  fotos.sort((a, b) => a.name.localeCompare(b.name, "pt", { numeric: true }));
  if (fotos.length > 1 && !confirm(`Juntar as ${fotos.length} fotos num material só, nesta ordem?\n\n${fotos.map((f) => "• " + f.name).join("\n")}\n\nO texto delas é lido por uma IA de visão quando você mandar escrever os roteiros.`)) return;
  let projeto = "";
  try {
    for (const [k, f] of fotos.entries()) {
      aviso(`Enviando foto ${k + 1} de ${fotos.length}…`);
      const h = { "X-Nome": encodeURIComponent(f.name) };
      if (projeto) h["X-Juntar"] = encodeURIComponent(projeto);
      S.upload = await api("/api/material", { method: "POST", headers: h, body: f });
      projeto = S.upload.nome;
    }
    await carregarProjeto(projeto);
    await carregarProjetos();
    mostrarArquivo();
    aviso(`${fotos.length} foto${fotos.length > 1 ? "s prontas" : " pronta"}. O texto é lido na hora de escrever os roteiros (precisa do modelo de visão: veja Verificar o PC).`);
  } catch (e) { aviso(e.message, true); }
}

async function enviarLink(ev) {
  ev.preventDefault();
  const url = $("#link-material").value.trim();
  if (!url) return;
  const b = $("#link-enviar");
  b.disabled = true; b.textContent = "Lendo a página…";
  try {
    S.upload = await enviarJSON("/api/material/link", "POST", { url });
    await carregarProjeto(S.upload.nome);
    await carregarProjetos();
    mostrarArquivo();
    $("#link-material").value = "";
    aviso("Página lida. Agora é só escolher as opções.");
  } catch (e) { aviso(e.message, true); }
  b.disabled = false; b.textContent = "Usar link";
}

async function enviarArquivo(arq) {
  if (!arq) return;
  const ext = arq.name.split(".").pop().toLowerCase();
  if (EXT_FOTOS.includes(ext)) return enviarFotos([arq]);
  if (!["pdf", "docx", "pptx", "txt", "md"].includes(ext)) return aviso("Use um arquivo PDF, Word, PowerPoint, TXT, MD ou fotos.", true);
  aviso(`Enviando ${arq.name}…`);
  try {
    S.upload = await api("/api/material", { method: "POST", headers: { "X-Nome": encodeURIComponent(arq.name) }, body: arq });
    await carregarProjeto(S.upload.nome);
    await carregarProjetos();
    mostrarArquivo();
    aviso("Material pronto. Agora é só escolher as opções.");
  } catch (e) { aviso(e.message, true); }
}

async function gerar({ soRoteiro = false, refazer = "", episodios = null, opcoes = null, falas = null } = {}) {
  if (!S.projeto) return aviso("Escolha um material primeiro.", true);
  if (!S.sistema.ollama && (soRoteiro || !S.info || !S.info.roteiros)) return aviso("O Ollama não está respondendo. Abra o Ollama e tente de novo.", true);
  try {
    const r = await enviarJSON("/api/gerar", "POST", {
      projeto: S.projeto, opcoes: opcoes || S.op, so_roteiro: soRoteiro, refazer, episodios, falas, fila: true,
    });
    S.trabalho = r;
    if (r.posicao_na_fila) {
      aviso(`Entrou na fila (${r.posicao_na_fila}º). Começa sozinho quando o atual terminar, e eu aviso quando ficar pronto.`);
      desenharSelo(); desenharFilaDica();
    } else {
      ir("gerando");
    }
    acompanhar();
  } catch (e) { aviso(e.message, true); }
}

// Vários materiais de uma vez: envia todos e põe cada um na fila com as opções atuais (Gerar rápido).
async function enfileirarVarios(arquivos) {
  const validos = [...arquivos].filter((a) => ["pdf", "docx", "pptx", "txt", "md"].includes(a.name.split(".").pop().toLowerCase()));
  if (!validos.length) return aviso("Use arquivos PDF, DOCX, PPTX, TXT ou MD (fotos vão sozinhas, juntas num material).", true);
  if (!S.sistema.ollama) return aviso("O Ollama não está respondendo. Abra o Ollama e tente de novo.", true);
  if (!confirm(`Gerar os vídeos de ${validos.length} materiais, um depois do outro, com as opções que estão na tela?\n\n${validos.map((a) => "• " + a.name).join("\n")}\n\nVocê pode fechar esta tela e fazer outra coisa: eu aviso quando cada um ficar pronto.`)) return;
  let ok = 0;
  for (const [k, arq] of validos.entries()) {
    aviso(`Enviando ${arq.name} (${k + 1} de ${validos.length})…`);
    try {
      const info = await api("/api/material", { method: "POST", headers: { "X-Nome": encodeURIComponent(arq.name) }, body: arq });
      S.trabalho = await enviarJSON("/api/gerar", "POST", { projeto: info.nome, opcoes: S.op, so_roteiro: false, fila: true });
      ok++;
    } catch (e) { aviso(`${arq.name}: ${e.message}`, true); }
  }
  await carregarProjetos();
  if (ok) { aviso(`${ok} material${ok > 1 ? "is" : ""} na fila.`); ir("gerando"); acompanhar(); }
}

function desenharFilaDica() {
  const t = S.trabalho, el = $("#fila-dica");
  const ocupado = !!(t && t.estado === "rodando");
  el.hidden = !ocupado;
  if (ocupado) {
    const n = t.fila.length;
    el.textContent = `Tem um trabalho rodando${n ? ` e ${n} na fila` : ""}: o que você mandar agora entra na fila e começa sozinho depois.`;
  }
}

function escrever(soRoteiro) {
  if (S.info && S.info.roteiros && soRoteiro) {
    if (!confirm("Esse material já tem roteiros. Quer jogar eles fora e escrever de novo com as opções novas?")) return ir("roteiros");
    return gerar({ soRoteiro: true, refazer: "roteiro" });
  }
  gerar({ soRoteiro });
}

// ------------------------------------------------------------------ favoritos (tela Novo)
// 3 espaços. Cada favorito = estilo do roteiro + personalidade + voz + velocidade. Um clique aplica tudo.
const FAV = { lista: [null, null, null], estilos: [], editando: -1, estiloEditando: null };
const ICONE_LAPIS = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" aria-hidden="true"><path d="M4 20h4L19 9l-4-4L4 16z"/></svg>`;
const fmtVel = (v) => `${Number(v).toFixed(2).replace(".", ",")}×`;
const nomeDoEstilo = (id) => (FAV.estilos.find((e) => e.id === id) || {}).nome || nomeEstilo(id || "");
const nomeDaVoz = (id) => ((S.sistema && S.sistema.vozes.find((v) => v.id === id)) || {}).nome || String(id || "").replace(/_/g, " ");
const nomeDoPerfil = (id) => (todosPerfis().find((p) => p.id === id) || {}).nome || "";
const vozExiste = (id) => !!(S.sistema && S.sistema.vozes.some((v) => v.id === id));

async function carregarFavoritos() {
  try {
    const d = await api("/api/favoritos");
    FAV.lista = d.favoritos;
    FAV.estilos = d.estilos;
  } catch (_) { return; }
  // O estilo guardado pode ter sido apagado: fica com o do primeiro favorito.
  if (S.op && !FAV.estilos.some((e) => e.id === S.op.estilo)) {
    const primeiro = FAV.lista.find(Boolean);
    S.op.estilo = primeiro ? primeiro.estilo : (FAV.estilos[0] || {}).id;
  }
  if (S.sistema) desenharFavoritos();
}

function resumoConfig(c) {
  const estilo = nomeDoEstilo(c.estilo);
  return [c.nome === estilo ? "" : estilo, c.perfil ? nomeDoPerfil(c.perfil) || c.perfil : "sem personalidade",
    c.voz ? nomeDaVoz(c.voz) : "voz da tela", fmtVel(c.velocidade)].filter(Boolean).join(" · ");
}

function favoritoCasa(f) {
  const op = S.op;
  return !!f && f.estilo === op.estilo && (f.perfil || "") === (op.perfil || "")
    && (!f.voz || !vozExiste(f.voz) || f.voz === op.voz) && Math.abs(Number(f.velocidade) - Number(op.velocidade)) < 0.001;
}

function desenharFavoritos() {
  const box = $("#favoritos");
  if (!box || !S.sistema) return;
  const ativo = FAV.lista.findIndex(favoritoCasa);
  box.innerHTML = FAV.lista.map((f, i) => f
    ? `<div class="fav${i === ativo ? " on" : ""}">
        <button class="fav-usar" data-usar-fav="${i}" title="Usar este favorito">
          <span class="fav-emoji" aria-hidden="true">${esc(f.emoji || "⭐")}</span><strong>${esc(f.nome)}</strong><small>${esc(resumoConfig(f))}</small></button>
        ${i === ativo ? `<span class="fav-marca">EM USO</span>` : ""}
        <button class="fav-editar" data-editar-fav="${i}" aria-label="Editar o favorito ${esc(f.nome)}" title="Editar">${ICONE_LAPIS}</button></div>`
    : `<button class="fav vazio" data-editar-fav="${i}">+ Guardar a configuração atual aqui</button>`).join("");
  box.querySelectorAll("[data-usar-fav]").forEach((b) => (b.onclick = () => usarFavorito(+b.dataset.usarFav)));
  box.querySelectorAll("[data-editar-fav]").forEach((b) => (b.onclick = () => abrirFavorito(+b.dataset.editarFav)));
  const atual = $("#fav-atual");
  if (ativo >= 0) {
    atual.innerHTML = `<span>Agora: <b>${esc(resumoConfig({ ...S.op, nome: "" }))}</b></span>`;
  } else {
    const livre = FAV.lista.findIndex((f) => !f);
    atual.innerHTML = `<span>Agora: <b>${esc(resumoConfig({ ...S.op, nome: "" }))}</b> (não está nos favoritos)</span>
      <button class="btn peq" id="fav-guardar">${livre >= 0 ? "Guardar num espaço livre" : "Guardar num favorito…"}</button>`;
    $("#fav-guardar").onclick = () => abrirFavorito(livre >= 0 ? livre : 0, true);
  }
}

function usarFavorito(i) {
  const f = FAV.lista[i];
  if (!f) return;
  const op = S.op;
  op.estilo = f.estilo;
  op.velocidade = Number(f.velocidade);
  op.perfil = f.perfil && todosPerfis().some((p) => p.id === f.perfil) ? f.perfil : "";
  if (f.voz && vozExiste(f.voz)) op.voz = f.voz;
  enviarJSON("/api/preferencias", "POST", { estilo: op.estilo, perfil: op.perfil, velocidade: op.velocidade, voz: op.voz }).catch(() => {});
  desenharOpcoes();
  const avisos = [];
  if (f.perfil && !op.perfil) avisos.push(`a personalidade "${f.perfil}" não existe mais`);
  if (f.voz && !vozExiste(f.voz)) avisos.push(`a voz "${f.voz}" ainda não foi criada`);
  aviso(avisos.length ? `Favorito "${f.nome}" em uso, mas ${avisos.join(" e ")}.` : `Favorito "${f.nome}" em uso.`, avisos.length > 0);
}

function configDaTela() {
  const op = S.op, perfil = nomeDoPerfil(op.perfil);
  return { nome: nomeDoEstilo(op.estilo) + (perfil ? ` + ${perfil}` : ""), emoji: "⭐", estilo: op.estilo,
    perfil: op.perfil || "", voz: op.voz || "", velocidade: Number(op.velocidade) };
}

function preencherFavorito(f) {
  $("#fav-emoji").value = f.emoji || "⭐";
  $("#fav-nome").value = f.nome || "";
  desenharSelectEstilos(f.estilo);
  $("#fav-perfil").innerHTML = `<option value="">Nenhuma (só o estilo)</option>` + todosPerfis().map((p) =>
    `<option value="${esc(p.id)}" ${p.id === f.perfil ? "selected" : ""}>${esc((p.emoji ? p.emoji + " " : "") + p.nome)}</option>`).join("");
  const vozes = (S.sistema && S.sistema.vozes) || [];
  $("#fav-voz").innerHTML = `<option value="">A voz escolhida na tela</option>` + vozes.map((v) =>
    `<option value="${esc(v.id)}" ${v.id === f.voz ? "selected" : ""}>${esc(v.nome)}</option>`).join("")
    + (f.voz && !vozes.some((v) => v.id === f.voz) ? `<option value="${esc(f.voz)}" selected>${esc(f.voz)} (ainda não criada)</option>` : "");
  $("#fav-velocidade").value = f.velocidade;
  $("#fav-vel-txt").textContent = fmtVel(f.velocidade);
  dicaEstilo();
}

function desenharSelectEstilos(selecionado) {
  const rot = { meu: " (meu)", editado: " (editado)" };
  $("#fav-estilo").innerHTML = FAV.estilos.map((e) =>
    `<option value="${esc(e.id)}" ${e.id === selecionado ? "selected" : ""}>${esc(e.nome + (rot[e.origem] || ""))}</option>`).join("");
}

function dicaEstilo() {
  const e = FAV.estilos.find((x) => x.id === $("#fav-estilo").value);
  const texto = e ? e.texto.replace(/^\s*#.*\n/, "").replace(/\s+/g, " ").trim() : "";
  $("#fav-dica").textContent = texto ? `Estilo: ${texto.slice(0, 220)}${texto.length > 220 ? "…" : ""}` : "";
}

function abrirFavorito(i, daTela = false) {
  FAV.editando = i;
  const f = FAV.lista[i];
  $("#dlg-fav-titulo").textContent = f ? (daTela ? `Trocar "${f.nome}" pela configuração atual` : `Editar favorito ${i + 1}`) : `Novo favorito (espaço ${i + 1})`;
  preencherFavorito(!f || daTela ? configDaTela() : f);
  $("#fav-esvaziar").hidden = !f;
  $("#dlg-fav").showModal();
  $("#fav-nome").focus();
}

async function salvarFavoritos(lista) {
  const r = await enviarJSON("/api/favoritos", "PUT", { favoritos: lista });
  FAV.lista = r.favoritos;
}

async function abrirEstilo(id) {
  const e = id ? FAV.estilos.find((x) => x.id === id) : null;
  FAV.estiloEditando = e;
  $("#dlg-estilo-titulo").textContent = e ? `Editar o estilo "${e.nome}"` : "Novo estilo de roteiro";
  $("#estilo-nome").value = e ? e.nome : "";
  $("#estilo-nome").disabled = !!(e && e.origem !== "meu"); // os de fábrica mantêm o nome
  $("#estilo-texto").value = e ? e.texto.replace(/^\s*#.*\n/, "") : "";
  const apagar = $("#estilo-apagar");
  apagar.hidden = !e || e.origem === "fabrica";
  apagar.textContent = e && e.origem === "editado" ? "Voltar ao original" : "Apagar";
  $("#dlg-estilo").showModal();
  (e ? $("#estilo-texto") : $("#estilo-nome")).focus();
}

function ligarFavoritos() {
  $("#fav-velocidade").oninput = (e) => ($("#fav-vel-txt").textContent = fmtVel(e.target.value));
  $("#fav-estilo").onchange = dicaEstilo;
  $("#fav-cancelar").onclick = () => $("#dlg-fav").close();
  $("#fav-copiar").onclick = () => { const nome = $("#fav-nome").value, emoji = $("#fav-emoji").value; preencherFavorito({ ...configDaTela(), nome, emoji }); };
  $("#fav-salvar").onclick = async () => {
    const nome = $("#fav-nome").value.trim();
    if (!nome) { $("#fav-nome").focus(); return aviso("Dê um nome ao favorito.", true); }
    const lista = [...FAV.lista];
    lista[FAV.editando] = { nome, emoji: $("#fav-emoji").value.trim() || "⭐", estilo: $("#fav-estilo").value,
      perfil: $("#fav-perfil").value, voz: $("#fav-voz").value, velocidade: Number($("#fav-velocidade").value) };
    try {
      await salvarFavoritos(lista);
      $("#dlg-fav").close();
      usarFavorito(FAV.editando);
    } catch (e) { aviso(e.message, true); }
  };
  $("#fav-esvaziar").onclick = async () => {
    const f = FAV.lista[FAV.editando];
    if (!f || !confirm(`Esvaziar o favorito "${f.nome}"? O estilo e a personalidade dele continuam existindo.`)) return;
    const lista = [...FAV.lista];
    lista[FAV.editando] = null;
    try { await salvarFavoritos(lista); $("#dlg-fav").close(); desenharFavoritos(); } catch (e) { aviso(e.message, true); }
  };
  $("#fav-estilo-editar").onclick = () => abrirEstilo($("#fav-estilo").value);
  $("#fav-estilo-novo").onclick = () => abrirEstilo(null);

  $("#estilo-cancelar").onclick = () => $("#dlg-estilo").close();
  $("#estilo-salvar").onclick = async () => {
    const e = FAV.estiloEditando;
    try {
      const salvo = await enviarJSON("/api/estilos", "PUT", { id: e ? e.id : "", nome: $("#estilo-nome").value, texto: $("#estilo-texto").value });
      await carregarFavoritos();
      desenharSelectEstilos(salvo.id);
      dicaEstilo();
      $("#dlg-estilo").close();
      aviso(`Estilo "${salvo.nome}" salvo.`);
    } catch (err) { aviso(err.message, true); }
  };
  $("#estilo-apagar").onclick = async () => {
    const e = FAV.estiloEditando;
    if (!e) return;
    const msg = e.origem === "editado" ? `Desfazer suas mudanças no estilo "${e.nome}" e voltar ao original?` : `Apagar o estilo "${e.nome}"?`;
    if (!confirm(msg)) return;
    try {
      await api(`/api/estilos/${encodeURIComponent(e.id)}`, { method: "DELETE" });
      await carregarFavoritos();
      desenharSelectEstilos(e.origem === "editado" ? e.id : (FAV.estilos[0] || {}).id);
      dicaEstilo();
      $("#dlg-estilo").close();
    } catch (err) { aviso(err.message, true); }
  };
}

// ------------------------------------------------------------------ verificar o PC (assistente da primeira vez)
const ACOES_VERIF = { instalador: "Instalar o que falta", permissoes: "Consertar", vozes: "Ir para Vozes", gameplay: "Adicionar", musica: "Adicionar", imagens: "Adicionar" };

async function verificarPC(automatico = false) {
  let d;
  try { d = await api("/api/verificacao"); } catch (e) { if (!automatico) aviso(e.message, true); return; }
  const erros = d.itens.filter((i) => i.estado === "erro").length;
  const selo = $("#selo-verificar");
  selo.hidden = !erros;
  selo.textContent = erros;
  if (automatico && (d.pronto || localStorage.getItem("naoVerificar"))) return;
  $("#verificar-sub").textContent = d.pronto
    ? "O essencial está pronto. Os avisos em amarelo deixam os vídeos melhores, mas não impedem de gerar."
    : `Falta${erros > 1 ? "m" : ""} ${erros} coisa${erros > 1 ? "s" : ""} antes de gerar vídeos. Resolva e clique em Verificar de novo.`;
  $("#verificar-itens").innerHTML = d.itens.map((i) => `<div class="verif v-${i.estado}"><span class="bola">${i.estado === "ok" ? "✓" : "!"}</span>
    <div class="corpo"><strong>${esc(i.nome)}</strong><span>${esc(i.texto)}</span></div>
    ${i.acao && i.estado !== "ok" ? `<button type="button" class="btn peq" data-acao-verif="${esc(i.acao)}">${ACOES_VERIF[i.acao] || "Abrir"}</button>` : ""}</div>`).join("");
  $("#verificar-itens").querySelectorAll("[data-acao-verif]").forEach((b) => (b.onclick = async () => {
    const acao = b.dataset.acaoVerif;
    if (acao === "permissoes") {
      b.disabled = true; b.textContent = "Confirme no Windows…";
      try { await enviarJSON("/api/permissoes/consertar", "POST", {}); aviso("Permissões consertadas. Não precisa mais abrir como Administrador."); }
      catch (e) { aviso(e.message, true); }
      return verificarPC(false);
    }
    if (acao === "instalador") {
      if (!confirm("O DoomResume vai fechar e abrir o instalador numa janela (instala o que falta: FFmpeg, Ollama, o modelo de IA...). No fim ele abre de novo sozinho. Continuar?")) return;
      try { await enviarJSON("/api/instalador/abrir", "POST", {}); aviso("Abrindo o instalador…"); } catch (e) { aviso(e.message, true); }
      return;
    }
    $("#dlg-verificar").close();
    if (acao === "vozes") return ir("vozes");
    BIB.tipo = acao;
    ir("biblioteca");
  }));
  $("#verificar-nao-mostrar").checked = !!localStorage.getItem("naoVerificar");
  const dlg = $("#dlg-verificar");
  if (!dlg.open) dlg.showModal();
}

function ligarVerificacao() {
  $("#verificar-pc").onclick = () => verificarPC(false);
  $("#verificar-de-novo").onclick = async () => { await verificarPC(false); carregarSistema(); };
  $("#autoteste").onclick = async () => {
    try {
      S.trabalho = await enviarJSON("/api/autoteste", "POST", {});
      $("#dlg-verificar").close();
      ir("gerando");
      desenharTrabalho();
    } catch (e) { aviso(e.message); }
  };
  $("#verificar-fechar").onclick = () => $("#dlg-verificar").close();
  $("#verificar-nao-mostrar").onchange = (e) => (e.target.checked ? localStorage.setItem("naoVerificar", "1") : localStorage.removeItem("naoVerificar"));
  const av = $("#avancadas");
  av.open = localStorage.getItem("avancadas") === "1";
  av.ontoggle = () => { localStorage.setItem("avancadas", av.open ? "1" : "0"); desenharResumoAvancadas(); };
}

// Toca uma frase com a voz que o vídeo vai usar (com personalidade: a voz, a emoção e o ritmo dela).
async function tocarAmostra(texto = null, botao = null) {
  if (botao) botao.disabled = true;
  aviso("Gerando a amostra… na primeira vez pode levar 1 minuto.");
  try {
    const p = perfilAtivo(), c = p ? await compilarPerfilAtivo() : null;
    const r = await enviarJSON("/api/voz/amostra", "POST", {
      voz: (p && p.voz) || S.op.voz, velocidade: (c && c.velocidade) || S.op.velocidade, emocao: (c && c.emocao) || null,
      texto: texto && texto.trim() ? texto.trim() : null,
    });
    const audio = $("#audio-amostra");
    audio.src = URL.createObjectURL(await r.blob());
    audio.play();
  } catch (e) { aviso(e.message, true); }
  if (botao) botao.disabled = false;
}

// ------------------------------------------------------------------ biblioteca (gameplay, músicas, imagens)
const BIB = { tipo: "gameplay", itens: [], tocando: null };
const ACEITA = { gameplay: ".mp4,.mkv,.webm,.mov,.avi", musica: ".mp3,.wav,.ogg,.m4a,.flac", imagens: ".png,.jpg,.jpeg,.webp" };
const ICONE_LIXO = `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/></svg>`;
const ICONE_PAUSA = `<svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M6 4h4v16H6zM14 4h4v16h-4z"/></svg>`;
const urlBib = (tipo, nome, o = "arquivo") => `/api/biblioteca/${tipo}/${o}/${encodeURIComponent(nome)}`;

async function carregarBiblioteca() {
  document.querySelectorAll("[data-biblio]").forEach((b) => { b.classList.toggle("on", b.dataset.biblio === BIB.tipo); b.setAttribute("aria-selected", String(b.dataset.biblio === BIB.tipo)); });
  $("#biblio-arquivo").accept = ACEITA[BIB.tipo];
  try { BIB.itens = (await api(`/api/biblioteca/${BIB.tipo}`)).itens; } catch (e) { return aviso(e.message, true); }
  desenharBiblioteca();
}

function desenharBiblioteca() {
  const t = BIB.tipo, itens = BIB.itens, grade = $("#biblio-grade");
  const ligados = itens.filter((i) => i.ligado).length;
  $("#biblio-info").textContent = !itens.length ? "" : t === "imagens"
    ? `${itens.length} ${itens.length > 1 ? "imagens" : "imagem"}. O nome do arquivo é a palavra-chave que o roteiro usa.`
    : `${itens.length} arquivo${itens.length > 1 ? "s" : ""}, ${ligados} no sorteio dos vídeos`;
  grade.className = "biblio-grade" + (t === "musica" ? " lista" : t === "imagens" ? " imagens" : "");
  const vazio = { gameplay: "Nenhum vídeo de gameplay ainda. Adicione vídeos de Minecraft parkour, Subway Surfers, corrida… Eles são cortados na vertical sozinhos.",
    musica: "Nenhuma música ainda. Adicione músicas sem letra: elas tocam baixinho atrás da narração.",
    imagens: "Nenhuma imagem ainda. Adicione memes e imagens com o nome da palavra-chave (ex.: chocado.png)." };
  if (!itens.length) { grade.innerHTML = `<div class="vazio"><strong>Pasta vazia</strong>${vazio[t]}</div>`; return; }
  const chave = (i) => t === "imagens" ? "" : `<button class="chave${i.ligado ? " on" : ""}" role="switch" aria-checked="${i.ligado}" data-ligar="${esc(i.nome)}" title="${i.ligado ? "Entra no sorteio dos vídeos" : "Fora do sorteio"}" aria-label="Sortear ${esc(i.nome)}"></button>`;
  const apagar = (i) => `<button class="apagar" data-apagar="${esc(i.nome)}" aria-label="Apagar ${esc(i.nome)}" title="Apagar">${ICONE_LIXO}</button>`;
  const det = (i) => [i.duracao != null ? fmtDur(i.duracao) : "", `${String(i.tamanho_mb).replace(".", ",")} MB`].filter(Boolean).join(" · ");
  grade.innerHTML = itens.map((i) => {
    if (t === "gameplay") return `<div class="bib${i.ligado ? "" : " desligado"}"><div class="thumb" data-previa="${esc(i.nome)}" title="Passe o mouse para ver"><img src="${urlBib(t, i.nome, "miniatura")}" alt="" loading="lazy">${i.duracao ? `<span class="dur">${fmtDur(i.duracao)}</span>` : ""}</div>
      <div class="info"><div class="nome" title="${esc(i.nome)}">${esc(i.nome)}<small>${det(i)}</small></div>${chave(i)}${apagar(i)}</div></div>`;
    if (t === "musica") return `<div class="bib musica${i.ligado ? "" : " desligado"}"><button class="tocar" data-tocar="${esc(i.nome)}" aria-label="Ouvir ${esc(i.nome)}">${BIB.tocando === i.nome ? ICONE_PAUSA : ICONE_PLAY}</button>
      <div class="info"><div class="nome" title="${esc(i.nome)}">${esc(i.nome)}<small>${det(i)}</small></div>${chave(i)}${apagar(i)}</div></div>`;
    return `<div class="bib"><div class="thumb"><img src="${urlBib(t, i.nome)}" alt="" loading="lazy"></div>
      <div class="info"><div class="nome" title="${esc(i.nome)}">${esc(i.nome.replace(/\.[^.]+$/, ""))}</div>${apagar(i)}</div></div>`;
  }).join("");
  grade.querySelectorAll("[data-ligar]").forEach((b) => (b.onclick = async () => {
    const item = itens.find((i) => i.nome === b.dataset.ligar);
    if (item.ligado && ligados === 1) return aviso("Deixe pelo menos um ligado: é dele que os vídeos sorteiam.", true);
    try { await enviarJSON(`/api/biblioteca/${t}/ligar`, "POST", { nome: item.nome, ligado: !item.ligado }); item.ligado = !item.ligado; desenharBiblioteca(); }
    catch (e) { aviso(e.message, true); }
  }));
  grade.querySelectorAll("[data-apagar]").forEach((b) => (b.onclick = async () => {
    if (!confirm(`Apagar "${b.dataset.apagar}" do PC? Não dá para desfazer.`)) return;
    try { await api(`/api/biblioteca/${t}/${encodeURIComponent(b.dataset.apagar)}`, { method: "DELETE" }); await carregarBiblioteca(); carregarSistema(); }
    catch (e) { aviso(e.message, true); }
  }));
  grade.querySelectorAll("[data-tocar]").forEach((b) => (b.onclick = () => {
    const audio = $("#audio-amostra"), nome = b.dataset.tocar;
    if (BIB.tocando === nome) { audio.pause(); BIB.tocando = null; }
    else { audio.src = urlBib(t, nome); audio.play(); BIB.tocando = nome; audio.onended = () => { BIB.tocando = null; desenharBiblioteca(); }; }
    desenharBiblioteca();
  }));
  // prévia do gameplay: o vídeo roda mudo enquanto o mouse está em cima
  grade.querySelectorAll("[data-previa]").forEach((d) => {
    const img = d.innerHTML;
    d.onmouseenter = () => { d.innerHTML = `<video src="${urlBib(t, d.dataset.previa)}#t=30" muted autoplay loop playsinline></video>`; };
    d.onmouseleave = () => { d.innerHTML = img; };
  });
}

function enviarComProgresso(url, arq, aoProgresso) {
  return new Promise((ok, falha) => {
    const x = new XMLHttpRequest();
    x.open("POST", url);
    x.setRequestHeader("X-Arquivo", encodeURIComponent(arq.name));
    x.upload.onprogress = (e) => e.lengthComputable && aoProgresso(e.loaded / e.total);
    x.onload = () => {
      if (x.status < 300) return ok(JSON.parse(x.responseText));
      let msg = `Erro ${x.status}`;
      try { msg = JSON.parse(x.responseText).detail || msg; } catch (_) { /* sem corpo */ }
      falha(new Error(msg));
    };
    x.onerror = () => falha(new Error("A conexão com o DoomResume caiu durante o envio."));
    x.send(arq);
  });
}

async function adicionarNaBiblioteca(arquivos) {
  const t = BIB.tipo, caixa = $("#biblio-envio"), barra = caixa.querySelector(".barra div");
  caixa.hidden = false;
  for (const [k, arq] of [...arquivos].entries()) {
    $("#biblio-envio-txt").textContent = `Adicionando ${arq.name} (${k + 1} de ${arquivos.length})…`;
    barra.style.width = "0%";
    try { await enviarComProgresso(`/api/biblioteca/${t}`, arq, (f) => (barra.style.width = `${Math.round(f * 100)}%`)); }
    catch (e) { aviso(`${arq.name}: ${e.message}`, true); }
  }
  caixa.hidden = true;
  await carregarBiblioteca();
  carregarSistema();
}

function ligarBiblioteca() {
  document.querySelectorAll("[data-biblio]").forEach((b) => (b.onclick = () => { BIB.tipo = b.dataset.biblio; BIB.tocando = null; $("#audio-amostra").pause(); carregarBiblioteca(); }));
  $("#biblio-arquivo").onchange = (e) => { const fs = [...e.target.files]; e.target.value = ""; if (fs.length) adicionarNaBiblioteca(fs); };
  $("#biblio-pasta").onclick = () => enviarJSON("/api/abrir-pasta", "POST", { recurso: BIB.tipo }).catch((e) => aviso(e.message, true));
}

// ------------------------------------------------------------------ roteiros
// Duas abas sobre o mesmo rascunho do episódio: Texto (as falas) e Imagens (a palavra-chave de cada fala).
const R = { aba: "texto", ep: null, projeto: null, rascunho: null, achadas: {}, timerAchar: null, arrastando: null, enviarPara: null };
const ICONE_PLAY = `<svg width="11" height="11" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M7 4l13 8-13 8z"/></svg>`;

function desenharRoteiros() {
  const lista = S.info ? S.info.lista.filter((e) => e.roteiro) : [];
  $("#roteiros-vazio").hidden = lista.length > 0;
  $("#lista-eps").hidden = $("#editor").hidden = lista.length === 0;
  if (!lista.length) return;
  if (!lista.find((e) => e.numero === S.ep)) S.ep = lista[0].numero;
  $("#lista-eps").innerHTML = `<div class="grupo-titulo">${lista.length} EPISÓDIO${lista.length > 1 ? "S" : ""}</div>` + lista.map((e) =>
    `<button class="ep${e.numero === S.ep ? " on" : ""}" data-ep="${e.numero}"><small>Parte ${e.numero}${e.duracao ? " · " + fmtDur(e.duracao) : ""}${e.video ? " · vídeo pronto" : ""}</small><span>${esc(e.titulo)}</span></button>`).join("");
  $("#lista-eps").querySelectorAll(".ep").forEach((b) => (b.onclick = async () => { await salvarAgora(); S.ep = +b.dataset.ep; desenharRoteiros(); }));
  const ep = lista.find((e) => e.numero === S.ep);
  // O rascunho vem do disco, a não ser que ainda tenha alteração esperando para ser salva.
  if (!timerSalvar || R.ep !== ep.numero || R.projeto !== S.projeto) {
    R.rascunho = {
      titulo: ep.roteiro.titulo, formato: ep.roteiro.formato || "narrador",
      falas: ep.roteiro.falas.map((f) => ({ texto: f.texto, imagem: f.imagem || "", quem: f.quem || "" })),
      quiz: ep.roteiro.quiz ? JSON.parse(JSON.stringify(ep.roteiro.quiz)) : null,
      ganchos: ep.roteiro.ganchos || [], titulos: ep.roteiro.titulos || [],
    };
    R.checagem = null;
    R.ep = ep.numero;
    if (R.projeto !== S.projeto) {  // fig1, fig2... são de cada material
      for (const k of Object.keys(R.achadas)) if (/^fig\d+$/.test(k)) delete R.achadas[k];
      R.figuras = null;
    }
    R.projeto = S.projeto;
  }
  $("#ep-parte").textContent = `Parte ${ep.numero} de ${S.info.lista.length}`;
  $("#ep-titulo").value = R.rascunho.titulo;
  $("#gerar-videos").textContent = lista.length > 1 ? `Gerar os ${lista.length} vídeos` : "Gerar vídeo";
  desenharFalas();
}

function desenharFalas() {
  document.querySelectorAll("[data-aba]").forEach((b) => { b.classList.toggle("on", b.dataset.aba === R.aba); b.setAttribute("aria-selected", String(b.dataset.aba === R.aba)); });
  const falas = R.rascunho.falas;
  if (R.aba === "texto") {
    $("#resumo-imagens").hidden = true;
    $("#falas").innerHTML = sugestoes() + falas.map(linhaTexto).join("") +
      `<div class="falas-pe"><button class="btn peq" id="mais-fala" style="border-style: dashed">+ Adicionar fala</button>
       <button class="btn peq" id="conferir" title="Procura no material as palavras de cada fala: o que não aparece lá pode ter sido inventado">Conferir com o material</button></div>` +
      editorQuiz();
    ligarTexto();
    ligarExtras();
  } else {
    $("#resumo-imagens").hidden = false;
    $("#falas").innerHTML = falas.map(linhaImagem).join("") || `<div class="dica">Esse roteiro ainda não tem falas.</div>`;
    ligarImagens();
  }
  buscarImagens();
}

// ---- aba Texto
function linhaTexto(f, i) {
  const dialogo = R.rascunho.formato === "dialogo";
  const chk = R.checagem && R.checagem[i];
  const suspeita = chk && chk.termos.length;
  return `<div class="fala${suspeita ? " suspeita" : ""}" data-i="${i}"><span class="alca" title="Arraste para mudar a ordem (ou Alt + setas)" aria-hidden="true">⠿</span>
    <span class="num">${i + 1}</span>
    ${dialogo ? `<button class="quem q-${f.quem === "b" ? "b" : "a"}" data-quem title="Quem fala: clique para trocar">${f.quem === "b" ? "ALUNO" : "PROF"}</button>` : ""}
    <div class="fala-corpo"><textarea rows="1" aria-label="Fala ${i + 1}" placeholder="Escreva a fala…">${esc(f.texto)}</textarea>
    ${suspeita ? `<div class="aviso-checagem">⚠ Não aparece no material: <b>${chk.termos.map(esc).join(", ")}</b>. Confira se é só uma comparação ou se o modelo inventou.</div>` : ""}</div>
    ${f.imagem ? `<button class="tag-img" data-ver-img title="Imagem desta fala: veja e troque na aba Imagens">🖼 ${esc(f.imagem)}</button>` : ""}
    <button class="ouvir-fala" aria-label="Ouvir a fala ${i + 1}" title="Ouvir esta fala com a voz escolhida">${ICONE_PLAY}</button>
    <button class="tirar" aria-label="Apagar fala ${i + 1}" title="Apagar fala">✕</button></div>`;
}

function ajustarAltura(t) { t.style.height = "auto"; t.style.height = t.scrollHeight + "px"; }

function moverFala(de, para) {
  const falas = R.rascunho.falas;
  if (de === para || para < 0 || para >= falas.length) return false;
  falas.splice(para, 0, falas.splice(de, 1)[0]);
  agendarSalvar();
  desenharFalas();
  return true;
}

function ligarTexto() {
  document.querySelectorAll("#falas .fala").forEach((d) => {
    const i = +d.dataset.i, t = d.querySelector("textarea");
    ajustarAltura(t);
    t.oninput = () => { R.rascunho.falas[i].texto = t.value; ajustarAltura(t); agendarSalvar(); };
    const quem = d.querySelector("[data-quem]");
    if (quem) quem.onclick = () => { const f = R.rascunho.falas[i]; f.quem = f.quem === "b" ? "a" : "b"; agendarSalvar(); desenharFalas(); };
    t.onkeydown = (e) => {
      if (!e.altKey || (e.key !== "ArrowUp" && e.key !== "ArrowDown")) return;
      e.preventDefault();
      const para = i + (e.key === "ArrowUp" ? -1 : 1);
      if (moverFala(i, para)) document.querySelectorAll("#falas textarea")[para].focus();
    };
    d.querySelector(".tirar").onclick = () => { R.rascunho.falas.splice(i, 1); agendarSalvar(); desenharFalas(); };
    d.querySelector(".ouvir-fala").onclick = (e) => tocarAmostra(R.rascunho.falas[i].texto, e.currentTarget);
    const tag = d.querySelector("[data-ver-img]");
    if (tag) tag.onclick = () => { R.aba = "imagens"; desenharFalas(); };
    // arrastar pela alça
    const alca = d.querySelector(".alca");
    alca.onmousedown = () => (d.draggable = true);
    d.ondragstart = (e) => { R.arrastando = i; d.classList.add("arrastando"); e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", String(i)); };
    d.ondragend = () => { d.draggable = false; d.classList.remove("arrastando"); R.arrastando = null; limparAlvos(); };
    d.ondragover = (e) => {
      if (R.arrastando === null) return;
      e.preventDefault();
      e.stopPropagation(); // não deixa a janela achar que é um arquivo sendo solto
      const r = d.getBoundingClientRect(), antes = e.clientY < r.top + r.height / 2;
      limparAlvos();
      d.classList.add(antes ? "alvo-antes" : "alvo-depois");
    };
    d.ondrop = (e) => {
      if (R.arrastando === null) return;
      e.preventDefault();
      e.stopPropagation();
      const de = R.arrastando, antes = d.classList.contains("alvo-antes");
      let para = i + (antes ? 0 : 1);
      if (de < para) para -= 1;
      limparAlvos();
      moverFala(de, para);
    };
  });
  $("#mais-fala").onclick = () => {
    const ult = R.rascunho.falas[R.rascunho.falas.length - 1];
    R.rascunho.falas.push({ texto: "", imagem: "", quem: R.rascunho.formato === "dialogo" ? (ult && ult.quem === "a" ? "b" : "a") : "" });
    desenharFalas();
    const ts = document.querySelectorAll("#falas textarea");
    ts[ts.length - 1].focus();
  };
}

// Opções de gancho (primeira fala) e de título que o roteirista sugeriu: um clique troca.
function sugestoes() {
  const rs = R.rascunho, partes = [];
  const chips = (lista, atual, tipo) => lista.map((t, k) => `<button class="chip-sug${t === atual ? " on" : ""}" data-sug="${tipo}" data-k="${k}" title="${esc(t)}">${esc(t)}</button>`).join("");
  if (rs.titulos.length > 1) partes.push(`<div class="sug"><span class="dica">Títulos:</span>${chips(rs.titulos, rs.titulo, "titulo")}</div>`);
  if (rs.ganchos.length > 1) partes.push(`<div class="sug"><span class="dica">Ganchos para abrir:</span>${chips(rs.ganchos, rs.falas[0] && rs.falas[0].texto, "gancho")}</div>`);
  return partes.length ? `<div class="sugestoes">${partes.join("")}</div>` : "";
}

function editorQuiz() {
  const q = R.rascunho.quiz;
  if (!q) return `<div class="quiz-editor vazio"><span class="dica">Sem quiz no fim deste vídeo.</span><button class="btn peq" id="quiz-criar">+ Criar quiz</button></div>`;
  return `<div class="quiz-editor"><div class="quiz-cab"><strong>Quiz no fim do vídeo</strong><span class="dica">marque a resposta certa</span>
      <button class="btn peq" id="quiz-tirar">Tirar quiz</button></div>
    <input class="campo" id="quiz-pergunta" value="${esc(q.pergunta)}" placeholder="Pergunta" aria-label="Pergunta do quiz">
    ${q.opcoes.map((o, k) => `<label class="quiz-op"><input type="radio" name="quiz-certa" value="${k}" ${k === q.correta ? "checked" : ""} aria-label="Opção ${"ABC"[k]} é a certa">
      <b>${"ABC"[k]}</b><input class="campo" data-op="${k}" value="${esc(o)}" placeholder="Opção ${"ABC"[k]}"></label>`).join("")}</div>`;
}

function ligarExtras() {
  document.querySelectorAll("[data-sug]").forEach((b) => (b.onclick = () => {
    const rs = R.rascunho, k = +b.dataset.k;
    if (b.dataset.sug === "titulo") { rs.titulo = rs.titulos[k]; $("#ep-titulo").value = rs.titulo; }
    else if (rs.falas.length) rs.falas[0].texto = rs.ganchos[k];
    else rs.falas.push({ texto: rs.ganchos[k], imagem: "", quem: rs.formato === "dialogo" ? "a" : "" });
    agendarSalvar(); desenharFalas();
  }));
  const criar = $("#quiz-criar");
  if (criar) criar.onclick = () => { R.rascunho.quiz = { pergunta: "", opcoes: ["", "", ""], correta: 0 }; desenharFalas(); $("#quiz-pergunta").focus(); };
  const tirar = $("#quiz-tirar");
  if (tirar) tirar.onclick = () => { R.rascunho.quiz = null; agendarSalvar(); desenharFalas(); };
  const q = R.rascunho.quiz;
  if (q) {
    $("#quiz-pergunta").oninput = (e) => { q.pergunta = e.target.value; agendarSalvar(); };
    document.querySelectorAll("[data-op]").forEach((c) => (c.oninput = () => { q.opcoes[+c.dataset.op] = c.value; agendarSalvar(); }));
    document.querySelectorAll("[name=quiz-certa]").forEach((c) => (c.onchange = () => { q.correta = +c.value; agendarSalvar(); }));
  }
  $("#conferir").onclick = conferirMaterial;
}

async function conferirMaterial() {
  const b = $("#conferir");
  b.disabled = true; b.textContent = "Conferindo…";
  try {
    const d = await enviarJSON(`/api/projetos/${encodeURIComponent(S.projeto)}/checagem`, "POST",
      { falas: R.rascunho.falas.map((f) => f.texto) });
    R.checagem = d.falas;
    const n = d.falas.filter((f) => f.termos.length).length;
    aviso(n ? `${n} fala${n > 1 ? "s têm" : " tem"} palavras que não aparecem no material. Elas estão marcadas.` : "Tudo o que o roteiro fala aparece no material.");
    desenharFalas();
  } catch (e) { aviso(e.message, true); b.disabled = false; b.textContent = "Conferir com o material"; }
}

function limparAlvos() { document.querySelectorAll(".alvo-antes, .alvo-depois").forEach((x) => x.classList.remove("alvo-antes", "alvo-depois")); }

// ---- aba Imagens
const chaveImg = (t) => String(t || "").trim().toLowerCase();

function linhaImagem(f, i) {
  return `<div class="fala fala-img${f.imagem ? " com" : ""}" data-i="${i}"><span class="num">${i + 1}</span>
    <div class="texto-fala" title="${esc(f.texto)}">${esc(f.texto) || "<i>(fala vazia)</i>"}</div>
    <input class="img" list="lista-imagens" value="${esc(f.imagem)}" placeholder="sem imagem" aria-label="Palavra-chave da imagem da fala ${i + 1}" title="Palavra-chave: o nome do arquivo em recursos/imagens (ex.: chocado)">
    <div class="miniatura" data-mini>${miniatura(f.imagem)}</div>
    <button class="btn peq" data-enviar style="visibility: ${f.imagem ? "visible" : "hidden"}">${rotuloEnviar(f.imagem)}</button></div>`;
}

function miniatura(chave) {
  chave = chaveImg(chave);
  if (!chave) return "—";
  const achadas = R.achadas[chave];
  if (!achadas) return "…";
  if (!achadas.length) return "não encontrada";
  return `<img src="${esc(achadas[0])}" alt="">` + (achadas.length > 1 ? `<span class="mais" title="O vídeo sorteia entre ${achadas.length} imagens">+${achadas.length - 1}</span>` : "");
}

function rotuloEnviar(chave) {
  const a = R.achadas[chaveImg(chave)];
  return a && a.length ? "+ Outra imagem" : "Escolher imagem…";
}

function atualizarLinhaImagem(d) {
  const f = R.rascunho.falas[+d.dataset.i], chave = chaveImg(f.imagem), a = R.achadas[chave];
  d.classList.toggle("com", !!chave);
  const mini = d.querySelector("[data-mini]");
  mini.innerHTML = miniatura(chave);
  mini.classList.toggle("falta", !!(chave && a && !a.length));
  const b = d.querySelector("[data-enviar]");
  b.style.visibility = chave ? "visible" : "hidden";
  b.textContent = rotuloEnviar(chave);
}

function ligarImagens() {
  document.querySelectorAll("#falas .fala-img").forEach((d) => {
    const i = +d.dataset.i, inp = d.querySelector(".img");
    inp.oninput = () => {
      R.rascunho.falas[i].imagem = inp.value;
      agendarSalvar();
      atualizarLinhaImagem(d);
      clearTimeout(R.timerAchar);
      R.timerAchar = setTimeout(buscarImagens, 350);
    };
    d.querySelector("[data-enviar]").onclick = () => { R.enviarPara = i; $("#arquivo-imagem").click(); };
    atualizarLinhaImagem(d);
  });
}

async function buscarImagens() {
  if (!R.rascunho) return;
  const chaves = [...new Set(R.rascunho.falas.map((f) => chaveImg(f.imagem)).filter(Boolean))];
  const faltam = chaves.filter((c) => !(c in R.achadas));
  if (faltam.length) {
    try { Object.assign(R.achadas, await enviarJSON("/api/imagens/achar", "POST", { chaves: faltam, projeto: R.projeto })); } catch (_) { return; }
  }
  document.querySelectorAll("#falas .fala-img").forEach(atualizarLinhaImagem);
  const falas = R.rascunho.falas, com = falas.filter((f) => chaveImg(f.imagem));
  const sem = com.filter((f) => (R.achadas[chaveImg(f.imagem)] || [1]).length === 0).length;
  const selo = $("#selo-imagens");
  selo.hidden = !sem;
  selo.textContent = sem;
  selo.title = `${sem} ${sem > 1 ? "imagens" : "imagem"} não encontrada${sem > 1 ? "s" : ""}`;
  $("#resumo-imagens").innerHTML = `<span><b>${com.length}</b> de ${falas.length} falas com imagem</span>`
    + (sem ? `<span class="dica alerta"><b style="color: inherit">${sem}</b> sem arquivo em recursos/imagens: escolha uma imagem ou troque a palavra</span>` : "")
    + `<span>Uma imagem a cada 3 falas costuma ficar bom. A imagem aparece por até 2,5 s no começo da fala.</span>`;
  if (R.figuras === null || R.figuras === undefined) {
    try { R.figuras = await api(`/api/projetos/${encodeURIComponent(R.projeto)}/figuras`); } catch (_) { R.figuras = []; }
  }
  if (R.figuras.length) {
    $("#resumo-imagens").insertAdjacentHTML("beforeend", `<div class="figuras-material"><span>Imagens do material (escreva a chave na fala):</span>`
      + R.figuras.map((f) => `<figure title="${esc(f.contexto || "")}"><img src="${esc(f.url)}" alt=""><figcaption>${esc(f.chave)}${f.pagina ? ` · p. ${f.pagina}` : ""}</figcaption></figure>`).join("")
      + `</div>`);
  }
}

async function carregarListaImagens() {
  try {
    const d = await api("/api/imagens");
    const nomes = [...new Set(d.imagens.map((x) => x.nome.replace(/\.[^.]+$/, "").replace(/_\d+$/, "").toLowerCase()))];
    $("#lista-imagens").innerHTML = nomes.map((n) => `<option value="${esc(n)}">`).join("");
  } catch (_) { /* sem pasta de imagens ainda */ }
}

async function enviarImagem(arq) {
  const i = R.enviarPara;
  if (!arq || i === null || !R.rascunho.falas[i]) return;
  const chave = chaveImg(R.rascunho.falas[i].imagem);
  try {
    await api("/api/imagens", { method: "POST", body: arq, headers: { "X-Chave": encodeURIComponent(chave), "X-Arquivo": encodeURIComponent(arq.name) } });
    delete R.achadas[chave];
    aviso(`Imagem guardada em recursos/imagens para "${chave}".`);
    await buscarImagens();
    carregarListaImagens();
  } catch (e) { aviso(e.message, true); }
}

// ---- salvar
let timerSalvar = null;
function agendarSalvar() {
  $("#salvo").textContent = "Salvando…";
  clearTimeout(timerSalvar);
  timerSalvar = setTimeout(salvarAgora, 700);
}

async function salvarAgora() {
  if (!timerSalvar) return;
  clearTimeout(timerSalvar);
  timerSalvar = null;
  const falas = R.rascunho.falas.map((f) => ({ texto: f.texto, imagem: chaveImg(f.imagem), quem: f.quem || "" })).filter((f) => f.texto.trim());
  const titulo = R.rascunho.titulo;
  // quiz: {} = tirar; incompleto (ainda digitando) = não mexe no que está salvo
  const q = R.rascunho.quiz;
  const quiz = q === null ? {} : q.pergunta.trim() && q.opcoes.every((o) => o.trim()) ? q : null;
  const ep = S.info && S.info.lista.find((e) => e.numero === R.ep);
  if (!ep || R.projeto !== S.projeto) return;
  try {
    await enviarJSON(`/api/projetos/${encodeURIComponent(R.projeto)}/roteiros/${R.ep}`, "PUT", { titulo, falas, quiz });
    ep.roteiro.titulo = ep.titulo = titulo;
    ep.roteiro.falas = falas;
    if (quiz !== null) ep.roteiro.quiz = q ? JSON.parse(JSON.stringify(q)) : null;
    $("#salvo").textContent = "Salvo. A narração e o vídeo dessa parte vão ser refeitos.";
    const botao = document.querySelector(`.ep[data-ep="${R.ep}"] span`);
    if (botao) botao.textContent = titulo;
  } catch (e) {
    // ex.: esse material está gerando agora. A edição não se perde: tenta de novo daqui a pouco.
    $("#salvo").textContent = `Ainda não salvo: ${e.message}`;
    if (e.message !== ultimoErroSalvar) aviso(e.message, true);
    ultimoErroSalvar = e.message;
    timerSalvar = setTimeout(salvarAgora, 5000);
    return;
  }
  ultimoErroSalvar = "";
}
let ultimoErroSalvar = "";

// ------------------------------------------------------------------ trabalho em andamento
// Cada trabalho que termina vai para o histórico do servidor com um número. Os que já tinham
// terminado quando a janela abriu não geram aviso; os novos, sim (mesmo se um da fila emendou no outro).
let vistos = null, timerTrabalho = null;

// O DoomResume fechou (ou o PC desligou) no meio de um trabalho: oferece continuar de onde parou.
function desenharInterrompidos() {
  const itens = (S.trabalho && S.trabalho.interrompidos) || [];
  const box = $("#interrompido");
  box.hidden = !itens.length;
  if (!itens.length) return;
  const nomes = itens.map((i) => i.tipo === "vozes" ? "criar vozes" : (S.projetos || []).find((p) => p.nome === i.projeto)?.titulo || i.projeto);
  $("#interrompido-texto").textContent = itens.length === 1
    ? `O DoomResume fechou antes de terminar: ${nomes[0]}. O que já ficou pronto está salvo.`
    : `O DoomResume fechou antes de terminar ${itens.length} trabalhos (${nomes.join(", ")}). O que já ficou pronto está salvo.`;
}

async function decidirInterrompidos(continuar) {
  try {
    const r = await enviarJSON(`/api/interrompidos/${continuar ? "continuar" : "descartar"}`, "POST", {});
    S.trabalho = r;
    desenharInterrompidos();
    if (continuar) {
      if (r.erros && r.erros.length) aviso(`Não deu para continuar: ${r.erros.join(" · ")}`, true);
      if (r.retomados) { aviso("Continuando de onde parou."); ir("gerando"); }
    }
    acompanhar();
  } catch (e) { aviso(e.message, true); }
}

async function acompanhar() {
  clearTimeout(timerTrabalho);
  try { S.trabalho = await api("/api/trabalho"); } catch (_) { /* servidor reiniciando */ }
  const t = S.trabalho;
  if (t) {
    const hist = t.historico || [];
    if (vistos === null) vistos = new Set(hist.map((h) => h.id));
    const novos = hist.filter((h) => !vistos.has(h.id)).reverse();
    novos.forEach((h) => vistos.add(h.id));
    for (const h of novos) await terminou(h, novos.length > 1 || t.estado === "rodando");
    desenharSelo();
    desenharFilaDica();
    desenharInterrompidos();
    if (S.tela === "gerando") desenharTrabalho();
  }
  timerTrabalho = setTimeout(acompanhar, t && t.estado === "rodando" ? 1000 : 4000);
}

async function terminou(t, comNome = false) {
  if (t.projeto === S.projeto) await carregarProjeto(S.projeto);
  await carregarProjetos();
  carregarSistema();
  const de = comNome && t.projeto ? `: ${tituloDoProjeto(t.projeto)}` : "";
  if (t.estado === "pronto") aviso(t.tipo === "vozes" ? "Vozes criadas!" : t.tipo === "roteiro" ? `Roteiros prontos${de}! Dá uma revisada.` : `Vídeos prontos${de}!`);
  if (t.estado === "erro") aviso(`Deu erro${de}. Veja o registro.`, true);
  if (t.tipo === "vozes" && S.tela === "vozes") carregarVozes();
  if (S.tela === "roteiros") desenharRoteiros();
  if (S.tela === "videos") desenharVideos();
}

function etapasDoTrabalho(t) {
  if (t.tipo === "vozes") return [{ id: "modelos", nome: "Baixar os modelos de voz (só na primeira vez)" }, { id: "vozes", nome: "Criar as vozes do catálogo" }];
  return t.tipo === "roteiro" ? t.etapas.slice(0, 4) : t.etapas;
}

function desenharSelo() {
  const t = S.trabalho, selo = $("#selo-gerando");
  selo.hidden = !t || t.estado !== "rodando";
  if (!selo.hidden) {
    selo.textContent = `${Math.min(t.feitas.length + 1, etapasDoTrabalho(t).length)}/${etapasDoTrabalho(t).length}` + (t.fila.length ? ` · +${t.fila.length}` : "");
    selo.title = t.fila.length ? `${t.fila.length} na fila depois deste` : "";
  }
}

const tituloDoProjeto = (nome) => (S.projetos.find((p) => p.nome === nome) || {}).titulo || nome;
const NOME_TIPO = { roteiro: "escrever roteiros", videos: "gerar vídeos", vozes: "criar vozes" };

function desenharFila() {
  const t = S.trabalho, caixa = $("#fila");
  const fila = (t && t.fila) || [], feitos = ((t && t.historico) || []).filter((h) => h.tipo !== "vozes").slice(0, 8);
  caixa.hidden = !fila.length && !feitos.length;
  $("#parar-tudo").hidden = !(t && t.estado === "rodando" && fila.length);
  $("#pausar-fila").hidden = !fila.length;
  $("#pausar-fila").textContent = t && t.pausada ? "Continuar a fila" : "Pausar a fila";
  $("#pausar-fila").classList.toggle("pri", !!(t && t.pausada));
  $("#fila-titulo").hidden = !fila.length;
  $("#fila-titulo").textContent = `NA FILA · ${fila.length}` + (t && t.pausada ? " · PAUSADA" : "");
  $("#fila-itens").innerHTML = fila.map((f, i) => `<div class="fila-item"><span class="pos">${i + 1}</span>
    <span class="nome">${esc(tituloDoProjeto(f.projeto))}</span><span class="dica">${NOME_TIPO[f.tipo] || ""}</span>
    <button class="btn peq" data-tirar="${f.id}" title="Tirar da fila">Tirar</button></div>`).join("");
  $("#feitos-titulo").hidden = !feitos.length;
  const icone = { pronto: ["ok", "✓"], erro: ["erro", "!"], cancelado: ["parado", "■"] };
  $("#feitos-itens").innerHTML = feitos.map((h) => {
    const [cls, sim] = icone[h.estado] || ["", "·"];
    const quando = `${h.hora} · ${fmtTempo(h.segundos)}${h.estado === "erro" ? " · erro" : h.estado === "cancelado" ? " · parado" : ""}`;
    const ver = h.estado === "pronto" && S.projetos.some((p) => p.nome === h.projeto)
      ? `<button class="btn peq" data-ver="${esc(h.projeto)}" data-tipo="${h.tipo}">${h.tipo === "roteiro" ? "Revisar" : "Ver vídeos"}</button>` : "";
    return `<div class="fila-item" title="${esc(h.erro || "")}"><span class="pos ${cls}">${sim}</span>
      <span class="nome">${esc(tituloDoProjeto(h.projeto))}</span><span class="dica">${quando}</span>${ver}</div>`;
  }).join("");
  caixa.querySelectorAll("[data-tirar]").forEach((b) => (b.onclick = async () => {
    try { S.trabalho = await api(`/api/fila/${b.dataset.tirar}`, { method: "DELETE" }); } catch (e) { aviso(e.message, true); }
    desenharTrabalho(); desenharSelo();
  }));
  caixa.querySelectorAll("[data-ver]").forEach((b) => (b.onclick = async () => {
    await abrirProjeto(b.dataset.ver);
    ir(b.dataset.tipo === "roteiro" ? "roteiros" : "videos");
  }));
}

function desenharTrabalho() {
  const t = S.trabalho;
  desenharFila();
  if (!t || t.estado === "parado") {
    $("#prog-titulo").textContent = "Nada rodando agora";
    $("#prog-tempo").textContent = "";
    $("#etapas").innerHTML = `<div class="dica">Quando você mandar escrever roteiros ou gerar vídeos, o andamento aparece aqui.</div>`;
    $("#linhas").innerHTML = `<div class="dica" style="opacity: .6">O registro de cada passo aparece aqui enquanto gera.</div>`;
    $("#parar").hidden = $("#depois").hidden = true;
    $("#barra div").style.width = "0%";
    return;
  }
  const etapas = etapasDoTrabalho(t);
  const feitas = etapas.filter((e) => t.feitas.includes(e.id)).length;
  const pct = t.estado === "pronto" ? 100 : Math.round(((feitas + (t.estado === "rodando" ? 0.4 : 0)) / etapas.length) * 100);
  const projeto = (S.projetos.find((p) => p.nome === t.projeto) || {}).titulo || t.projeto;
  const titulos = {
    rodando: t.tipo === "vozes" ? "Criando vozes" : t.tipo === "roteiro" ? `Escrevendo roteiros · ${projeto}` : `Gerando vídeos · ${projeto}`,
    pronto: t.tipo === "vozes" ? "Vozes prontas" : t.tipo === "roteiro" ? "Roteiros prontos" : "Vídeos prontos",
    erro: "Parou com erro", cancelado: "Parado",
  };
  $("#prog-titulo").textContent = titulos[t.estado] || "";
  $("#prog-tempo").textContent = (t.estado === "rodando" ? "rodando há " : "levou ") + fmtTempo(t.segundos);
  $("#barra").classList.toggle("erro", t.estado === "erro");
  $("#barra div").style.width = pct + "%";
  $("#etapas").innerHTML = etapas.map((e) => {
    const feita = t.feitas.includes(e.id) || t.estado === "pronto";
    const agora = !feita && t.etapa === e.id && t.estado === "rodando";
    return `<div class="etapa${feita ? " feita" : ""}${agora ? " agora" : ""}"><span class="bola">${feita ? "✓" : ""}</span>
      <span class="nome">${esc(e.nome)}</span><span class="dica">${agora ? esc(t.detalhe) : ""}</span></div>`;
  }).join("");
  const reg = $("#registro");
  const noFim = reg.scrollTop + reg.clientHeight >= reg.scrollHeight - 30;
  $("#linhas").innerHTML = t.linhas.map((l) => {
    const cls = l.msg.startsWith("ERRO") ? "err" : /^(Pronto|Roteiros prontos)/.test(l.msg) ? "ok" : "";
    return `<div class="${cls}"><span class="t">${esc(l.t)}</span>${esc(l.msg)}</div>`;
  }).join("");
  if (noFim) reg.scrollTop = reg.scrollHeight;
  $("#parar").hidden = t.estado !== "rodando";
  const depois = $("#depois");
  depois.hidden = t.estado !== "pronto";
  depois.textContent = t.tipo === "vozes" ? "Ver vozes" : t.tipo === "roteiro" ? "Revisar roteiros" : "Ver vídeos";
  depois.onclick = async () => {
    if (t.tipo === "vozes") return ir("vozes");
    await abrirProjeto(t.projeto);
    ir(t.tipo === "roteiro" ? "roteiros" : "videos");
  };
}

// ------------------------------------------------------------------ vídeos
function desenharVideos() {
  const lista = S.info ? S.info.lista : [];
  const grade = $("#grade");
  if (!lista.length) {
    grade.innerHTML = `<div class="vazio"><strong>Nenhum vídeo ainda</strong>Escreva os roteiros e clique em "Gerar vídeos".</div>`;
  } else {
    const agora = Date.now();
    grade.innerHTML = lista.map((e) => `<button class="vid${e.numero === S.vid ? " on" : ""}" data-vid="${e.numero}">
      <div class="capa">${e.capa ? `<img src="${e.capa}?t=${agora}" alt="">` : `<span class="falta">PARTE ${e.numero}</span>`}
      ${e.duracao ? `<span class="dur">${fmtDur(e.duracao)}</span>` : ""}</div>
      <div class="tit">${esc(e.titulo)}</div><div class="st">Parte ${e.numero} · ${e.video ? "Pronto" : "Falta gerar"}</div></button>`).join("");
    grade.querySelectorAll(".vid").forEach((b) => (b.onclick = () => { S.vid = +b.dataset.vid; desenharVideos(); }));
  }
  const ep = lista.find((e) => e.numero === S.vid);
  const cel = $("#celular");
  const atual = cel.querySelector("video");
  if (ep && ep.video) {
    if (!atual || atual.dataset.src !== ep.video) {
      cel.innerHTML = `<video controls playsinline data-src="${ep.video}" src="${ep.video}?t=${Date.now()}"></video>`;
    }
  } else {
    cel.innerHTML = `<div class="sem">${ep ? `Esse vídeo ainda não foi gerado<button class="btn pri peq" id="gerar-este" style="margin-top: 12px">Gerar a parte ${ep.numero}</button>` : "Nenhum vídeo pronto ainda"}</div>`;
    if ($("#gerar-este")) $("#gerar-este").onclick = () => gerar({ episodios: [ep.numero] });
  }
  const temVideo = !!(ep && ep.video);
  $("#outro-gameplay").disabled = $("#trocar-voz").disabled = !temVideo;
  $("#refazer-pedaco").disabled = !(temVideo && ep.narradas && ep.narradas.length);
  $("#postar").disabled = !temVideo;
  $("#abrir-pasta").disabled = !S.projeto;
}

// Postar: legenda do post (salva sozinha) e exportar vídeo + legenda + capa para saida/<material>/postar.
async function abrirPost() {
  const nome = S.projeto, n = S.vid;
  let d;
  try { d = await api(`/api/projetos/${encodeURIComponent(nome)}/post/${n}`); } catch (e) { return aviso(e.message, true); }
  const caixa = $("#post-texto"), dlg = $("#dlg-post");
  let timer = null;
  caixa.value = d.texto;
  const contar = () => {
    const c = caixa.value.length, tags = (caixa.value.match(/#[\p{L}\p{N}_]+/gu) || []).length;
    $("#post-conta").innerHTML = `<span class="${c > d.limite ? "alerta" : ""}">${c} de ${d.limite} caracteres</span> · ${tags} hashtag${tags === 1 ? "" : "s"}`;
  };
  const salvar = () => enviarJSON(`/api/projetos/${encodeURIComponent(nome)}/post/${n}`, "PUT", { texto: caixa.value }).catch((e) => aviso(e.message, true));
  caixa.oninput = () => { contar(); clearTimeout(timer); timer = setTimeout(salvar, 600); };
  $("#post-sugerida").onclick = () => { caixa.value = d.padrao; contar(); clearTimeout(timer); salvar(); };
  $("#post-copiar").onclick = async () => {
    try { await navigator.clipboard.writeText(caixa.value); } catch (_) { caixa.select(); document.execCommand("copy"); }
    aviso("Legenda copiada. É só colar no app.");
  };
  const exportar = async (episodios) => {
    clearTimeout(timer); await salvar();
    try {
      const r = await enviarJSON(`/api/projetos/${encodeURIComponent(nome)}/exportar`, "POST", { episodios });
      aviso(`${r.videos} vídeo${r.videos > 1 ? "s" : ""} na pasta "postar", com legenda e capa.`);
      dlg.close();
    } catch (e) { aviso(e.message, true); }
  };
  $("#post-exportar").onclick = () => exportar([n]);
  $("#post-todos").onclick = () => exportar(null);
  dlg.onclose = () => { if (timer) { clearTimeout(timer); salvar(); } };
  contar();
  dlg.showModal();
}

// Refazer só algumas falas de um vídeo: escolhe no diálogo, ouve o trecho no próprio vídeo.
let pararTrecho = null;
function abrirPedaco() {
  const ep = (S.info ? S.info.lista : []).find((e) => e.numero === S.vid);
  if (!ep || !ep.narradas || !ep.narradas.length) return;
  const marcadas = new Set();
  const video = $("#celular video");
  const lista = $("#pedaco-lista");
  lista.innerHTML = ep.narradas.map((f, i) => `<label class="pedaco" data-i="${i}">
    <input type="checkbox" data-marca="${i}"><span class="tempo">${fmtTempo(Math.floor(f.inicio))}</span>
    <span class="txt">${esc(f.texto)}</span>
    <button type="button" class="tocar" data-tocar="${i}" title="Ouvir este trecho" aria-label="Ouvir a fala ${i + 1}">▶</button></label>`).join("");
  const contar = () => {
    $("#pedaco-conta").textContent = marcadas.size ? `${marcadas.size} fala${marcadas.size > 1 ? "s" : ""} para refazer` : "";
    $("#pedaco-ok").disabled = !marcadas.size;
    lista.querySelectorAll(".pedaco").forEach((l) => l.classList.toggle("marcada", marcadas.has(+l.dataset.i)));
  };
  lista.querySelectorAll("[data-marca]").forEach((c) => (c.onchange = () => { (c.checked ? marcadas.add : marcadas.delete).call(marcadas, +c.dataset.marca); contar(); }));
  lista.querySelectorAll("[data-tocar]").forEach((b) => (b.onclick = (e) => {
    e.preventDefault();
    if (!video) return;
    const f = ep.narradas[+b.dataset.tocar];
    if (pararTrecho) video.removeEventListener("timeupdate", pararTrecho);
    pararTrecho = () => { if (video.currentTime >= f.fim + 0.15) { video.pause(); video.removeEventListener("timeupdate", pararTrecho); pararTrecho = null; } };
    video.currentTime = Math.max(0, f.inicio - 0.05);
    video.addEventListener("timeupdate", pararTrecho);
    video.play().catch(() => {});
  }));
  contar();
  const dlg = $("#dlg-pedaco");
  $("#pedaco-cancelar").onclick = () => dlg.close();
  $("#pedaco-ok").onclick = () => {
    dlg.close();
    gerar({ refazer: "falas", episodios: [ep.numero], falas: [...marcadas].sort((a, b) => a - b) });
  };
  dlg.onclose = () => { if (video) video.pause(); };
  dlg.showModal();
}

// ------------------------------------------------------------------ eventos
function ligar() {
  document.querySelectorAll("[data-ir]").forEach((b) => (b.onclick = async () => { if (S.tela === "roteiros") await salvarAgora(); ir(b.dataset.ir); }));
  $("#interrompido-continuar").onclick = () => decidirInterrompidos(true);
  $("#interrompido-descartar").onclick = () => decidirInterrompidos(false);
  $("#recentes").onclick = async (ev) => {
    const x = ev.target.closest("[data-tirar-recente]");
    if (x) return tirarRecente(x.dataset.tirarRecente);
    const b = ev.target.closest("[data-projeto]");
    if (!b) return;
    if (S.tela === "roteiros") await salvarAgora();
    S.upload = null;
    abrirProjeto(b.dataset.projeto);
  };
  $("#tema").onclick = () => {
    const escuro = document.documentElement.classList.toggle("escuro");
    localStorage.setItem("tema", escuro ? "escuro" : "claro");
  };
  $("#abrir-saida").onclick = () => enviarJSON("/api/abrir-pasta", "POST", {}).catch((e) => aviso(e.message, true));
  $("#atualizar").onclick = atualizarAgora;
  $("#versao").onclick = () => verificarAtualizacao(true);
  $("#relatar").onclick = () => {
    $("#relatar-feito").hidden = true;
    $("#relatar-github").hidden = true;
    $("#dlg-relatar").showModal();
  };
  $("#relatar-criar").onclick = async () => {
    const b = $("#relatar-criar");
    b.disabled = true;
    try {
      const r = await enviarJSON("/api/relatorio", "POST", { descricao: $("#relatar-texto").value });
      $("#relatar-feito").textContent = `Pronto: ${r.nome} (na pasta saida\\_relatorios, que acabou de abrir). Mande esse arquivo junto com a descrição do problema.`;
      $("#relatar-feito").hidden = false;
      $("#relatar-github").hidden = false;
    } catch (e) { aviso(e.message, true); }
    b.disabled = false;
  };
  $("#relatar-github").onclick = () => enviarJSON("/api/abrir-link", "POST", { url: "https://github.com/Saintcarmo1/doomresume/issues/new" }).catch(() => {});
  $("#credito").onclick = () => enviarJSON("/api/abrir-link", "POST", { url: "https://github.com/Saintcarmo1" }).catch(() => {});

  const zona = $("#soltar");
  ["dragenter", "dragover"].forEach((n) => zona.addEventListener(n, (e) => { e.preventDefault(); zona.classList.add("arrastando"); }));
  ["dragleave", "drop"].forEach((n) => zona.addEventListener(n, (e) => { e.preventDefault(); zona.classList.remove("arrastando"); }));
  zona.addEventListener("drop", (e) => { e.preventDefault(); e.stopPropagation(); soltouMateriais(e.dataTransfer.files); });
  // soltar o arquivo em qualquer lugar da janela também funciona
  window.addEventListener("dragover", (e) => e.preventDefault());
  window.addEventListener("drop", (e) => {
    e.preventDefault();
    if (!e.dataTransfer.files.length) return;
    // na Biblioteca, soltar arquivos adiciona à aba aberta (gameplay, música ou imagens)
    if (S.tela === "biblioteca") { adicionarNaBiblioteca(e.dataTransfer.files); return; }
    ir("novo"); soltouMateriais(e.dataTransfer.files);
  });
  $("#arquivo").onchange = (e) => { soltouMateriais(e.target.files); e.target.value = ""; };

  $("#form-link").onsubmit = enviarLink;
  $("#modelo").onchange = (e) => (S.op.modelo = e.target.value);
  $("#menos").onclick = () => { S.op.episodios = Math.max(0, (parseInt(S.op.episodios, 10) || 0) - 1) || "auto"; desenharOpcoes(); };
  $("#mais").onclick = () => { S.op.episodios = Math.min(12, (parseInt(S.op.episodios, 10) || 0) + 1); desenharOpcoes(); };
  $("#velocidade").oninput = (e) => { S.op.velocidade = parseFloat(e.target.value); $("#vel-txt").textContent = `${S.op.velocidade.toFixed(2).replace(".", ",")}×`; };
  $("#musica").onclick = () => { S.op.musica = !S.op.musica; desenharOpcoes(); };
  $("#quiz").onclick = () => { S.op.quiz = S.op.quiz === false; desenharOpcoes(); };
  $("#voz-b").onchange = (e) => (S.op.voz_dialogo = e.target.value);
  $("#idioma").onchange = (e) => {
    S.op.idioma = e.target.value;
    enviarJSON("/api/preferencias", "POST", { idioma: S.op.idioma }).catch(() => {});  // a página Vozes segue o idioma
    desenharOpcoes();
  };
  $("#ouvir").onclick = (e) => tocarAmostra(null, e.currentTarget);
  $("#instrucoes").oninput = (e) => (S.op.instrucoes = e.target.value);
  $("#perfil").onchange = (e) => { S.op.perfil = e.target.value; desenharVelocidade(); desenharFavoritos(); };
  ligarFavoritos();
  ligarVerificacao();
  ligarBiblioteca();
  ligarPersonalidades();
  ligarVozes();
  $("#escrever").onclick = () => escrever(true);
  $("#gerar-direto").onclick = () => escrever(false);

  $("#ep-titulo").oninput = (e) => { if (R.rascunho) R.rascunho.titulo = e.target.value; agendarSalvar(); };
  document.querySelectorAll("[data-aba]").forEach((b) => (b.onclick = () => { R.aba = b.dataset.aba; if (R.rascunho) desenharFalas(); }));
  $("#arquivo-imagem").onchange = (e) => { enviarImagem(e.target.files[0]); e.target.value = ""; };
  $("#gerar-videos").onclick = async () => { await salvarAgora(); gerar(); };
  $("#reescrever").onclick = () => {
    if (confirm("Isso joga fora todos os roteiros deste material, inclusive suas edições, e escreve de novo. Continuar?")) gerar({ soRoteiro: true, refazer: "roteiro" });
  };

  $("#pausar-fila").onclick = async () => {
    try { S.trabalho = await enviarJSON("/api/fila/pausar", "POST", { pausada: !(S.trabalho && S.trabalho.pausada) }); desenharTrabalho(); }
    catch (e) { aviso(e.message, true); }
  };
  $("#parar-tudo").onclick = () => {
    if (!confirm("Parar o trabalho atual e tirar tudo da fila?")) return;
    enviarJSON("/api/trabalho/parar", "POST", { tudo: true }).then(() => { aviso("Fila esvaziada. Parando no próximo passo…"); acompanhar(); });
  };
  $("#parar").onclick = () => enviarJSON("/api/trabalho/parar", "POST", {}).then(() => aviso("Parando no próximo passo…"));

  $("#abrir-pasta").onclick = () => enviarJSON("/api/abrir-pasta", "POST", { projeto: S.projeto }).catch((e) => aviso(e.message, true));
  $("#refazer-pedaco").onclick = abrirPedaco;
  $("#postar").onclick = abrirPost;
  $("#outro-gameplay").onclick = () => gerar({ refazer: "video", episodios: [S.vid] });
  $("#trocar-voz").onclick = () => gerar({ refazer: "narracao", episodios: [S.vid], opcoes: { ...S.op, voz: $("#voz-troca").value, voz_explicita: true } });
}

async function iniciar() {
  ligar();
  ligarTour();
  await carregarSistema(true);
  if (S.sistema) { await carregarPersonalidades(); await carregarFavoritos(); }
  if (!S.sistema) {
    setTimeout(iniciar, 2000);
    return;
  }
  await carregarProjeto(S.projeto);
  await carregarProjetos();
  mostrarArquivo();
  ir("novo");
  acompanhar();
  setInterval(carregarSistema, 15000);
  verificarAtualizacao();
  await verificarPC(true);
  // primeira vez: o tutorial abre depois que o Verificar o PC fecha (ou na hora, se ele não abriu)
  if (!localStorage.getItem("tutorialVisto")) {
    const dlg = $("#dlg-verificar");
    if (dlg.open) dlg.addEventListener("close", () => setTimeout(abrirTour, 300), { once: true });
    else abrirTour();
  }
  setInterval(verificarAtualizacao, 30 * 60 * 1000);
}

// ------------------------------------------------------------------ tutorial
// Um passeio curto pelas telas, na primeira vez (depois do Verificar o PC) e pelo "Tutorial rápido".
const TOUR = [
  { alvo: "#soltar", tela: "novo", titulo: "1. Mande o material", texto: "Arraste aqui um PDF, Word, PowerPoint, TXT ou fotos do caderno. Ou cole o link de uma página logo abaixo. Vários arquivos de uma vez entram na fila." },
  { alvo: "#favoritos", tela: "novo", titulo: "2. Escolha o jeito do vídeo", texto: "Cada favorito guarda estilo do roteiro, personalidade, voz e velocidade. Clique em um para usar, ou no lápis para editar." },
  { alvo: "#avancadas", tela: "novo", titulo: "3. Ajuste se quiser", texto: "Em Opções avançadas: idioma e sotaque, diálogo entre professor e aluno, quiz no fim, quantidade de vídeos, voz e quanto o PC fica livre enquanto gera." },
  { alvo: "#escrever", tela: "novo", titulo: "4. Roteiros primeiro, ou tudo direto", texto: "Escrever e revisar roteiros para antes de narrar, para você conferir. Gerar rápido faz tudo de uma vez." },
  { alvo: '[data-ir="roteiros"]', titulo: "5. Revise", texto: "Em Roteiros você edita as falas, escolhe título e gancho, confere com o material o que a IA pode ter inventado e associa imagens." },
  { alvo: '[data-ir="gerando"]', titulo: "6. Acompanhe", texto: "Gerando mostra cada etapa e a fila. Se o PC desligar no meio, na próxima vez dá para continuar de onde parou." },
  { alvo: '[data-ir="videos"]', titulo: "7. Assista e poste", texto: "Em Vídeos você assiste, refaz só um pedaço, troca a voz ou o gameplay e exporta com a legenda do post pronta." },
  { alvo: "#verificar-pc", titulo: "Se algo não funcionar", texto: "Verificar o PC mostra o que falta e conserta com um clique. Este tutorial fica aqui embaixo, em Tutorial rápido." },
];
let passoTour = 0;

function abrirTour() {
  passoTour = 0;
  $("#tour").hidden = false;
  mostrarPassoTour();
}

function fecharTour() {
  $("#tour").hidden = true;
  localStorage.setItem("tutorialVisto", "1");
}

function mostrarPassoTour() {
  const p = TOUR[passoTour];
  if (p.tela && S.tela !== p.tela) ir(p.tela);
  const el = document.querySelector(p.alvo);
  $("#tour-passo").textContent = `${passoTour + 1} de ${TOUR.length}`;
  $("#tour-titulo").textContent = p.titulo;
  $("#tour-texto").textContent = p.texto;
  $("#tour-voltar").disabled = passoTour === 0;
  $("#tour-proximo").textContent = passoTour === TOUR.length - 1 ? "Começar" : "Próximo";
  const buraco = $("#tour-buraco"), cartao = $("#tour-cartao");
  if (!el) { buraco.style.cssText = "left:50%;top:50%;width:0;height:0"; cartao.style.cssText = "left:50%;top:40%;transform:translateX(-50%)"; return; }
  el.scrollIntoView({ block: "nearest" });
  const r = el.getBoundingClientRect(), m = 6;
  const h = Math.min(r.height, window.innerHeight * 0.6);
  buraco.style.cssText = `left:${r.left - m}px;top:${r.top - m}px;width:${r.width + 2 * m}px;height:${h + 2 * m}px`;
  // o cartão vai à direita do alvo se couber; senão embaixo (ou em cima)
  const L = 340;
  if (r.right + L + 24 < window.innerWidth) cartao.style.cssText = `left:${r.right + 18}px;top:${Math.max(16, Math.min(r.top, window.innerHeight - 240))}px`;
  else if (r.top + h + 230 < window.innerHeight) cartao.style.cssText = `left:${Math.max(16, Math.min(r.left, window.innerWidth - L - 16))}px;top:${r.top + h + 18}px`;
  else cartao.style.cssText = `left:${Math.max(16, Math.min(r.left, window.innerWidth - L - 16))}px;top:${Math.max(16, r.top - 230)}px`;
  $("#tour-proximo").focus();
}

function ligarTour() {
  $("#ver-tutorial").onclick = abrirTour;
  $("#tour-pular").onclick = fecharTour;
  $("#tour-voltar").onclick = () => { passoTour = Math.max(0, passoTour - 1); mostrarPassoTour(); };
  $("#tour-proximo").onclick = () => { if (passoTour >= TOUR.length - 1) return fecharTour(); passoTour++; mostrarPassoTour(); };
  document.addEventListener("keydown", (e) => { if (!$("#tour").hidden && e.key === "Escape") fecharTour(); });
  window.addEventListener("resize", () => { if (!$("#tour").hidden) mostrarPassoTour(); });
}

// ------------------------------------------------------------------ atualização
async function verificarAtualizacao(manual = false) {
  if (S.atualizando || S.reabrir) return;
  const botao = $("#versao"), acao = $("#versao-acao");
  if (manual) { botao.disabled = true; acao.textContent = "Procurando…"; }
  try {
    const a = (S.atualizacao = await api("/api/atualizacao"));
    $("#versao-num").textContent = `v${a.versao}`;
    $("#atualizar").hidden = !a.nova;
    if (a.nova) {
      $("#atualizar .selo").textContent = `v${a.ultima}`;
      if (manual) aviso(`Versão ${a.ultima} disponível. Clique em Atualizar.`);
    } else if (manual) {
      aviso(a.pode ? `Você já está na versão mais nova (${a.versao}).` : a.motivo, !a.pode);
    }
  } catch (e) {
    if (manual) aviso(e.message, true);
  } finally {
    botao.disabled = false;
    acao.textContent = "Procurar atualizações";
  }
}

async function atualizarAgora() {
  const b = $("#atualizar"), texto = b.querySelector(".texto");
  if (S.atualizando) return;
  if (S.reabrir) return reabrir();
  if (S.trabalho && S.trabalho.estado === "rodando") return aviso("Espere o trabalho atual terminar antes de atualizar.", true);
  const novidades = ((S.atualizacao && S.atualizacao.novidades) || []).map((n) => "• " + n).join("\n");
  const nova = S.atualizacao && S.atualizacao.ultima ? ` ${S.atualizacao.ultima}` : "";
  if (!confirm(`DoomResume${nova} disponível.\n\n${novidades}\n\nBaixar agora? Só o código muda: vídeos, vozes, modelos e suas configurações ficam como estão.`)) return;
  S.atualizando = true;
  b.disabled = true;
  texto.textContent = "Atualizando…";
  aviso("Baixando a atualização…");
  try {
    const r = await enviarJSON("/api/atualizacao", "POST", {});
    if (!r.ok) aviso(r.erro, true);
    if (r.reiniciar) {
      S.reabrir = true;
      texto.textContent = "Reabrir agora";
      b.querySelector(".selo").textContent = "Pronto";
      const pergunta = r.instalar
        ? "Atualizado! A versão nova precisa de bibliotecas novas: ao reabrir, o DoomResume fecha, instala numa janela preta (uns minutos) e abre de novo sozinho.\n\nReabrir agora?"
        : "Atualizado! Reabrir o DoomResume agora para usar a versão nova?";
      if (r.ok && confirm(pergunta)) await reabrir();
    } else if (r.ok) {
      aviso("Você já está na versão mais nova.");
      b.hidden = true;
    } else {
      texto.textContent = "Atualizar";
    }
  } catch (e) {
    aviso(e.message, true);
    texto.textContent = "Atualizar";
  } finally {
    S.atualizando = false;
    b.disabled = false;
  }
}

async function reabrir() {
  try {
    await enviarJSON("/api/reiniciar", "POST", {});
    aviso("Reabrindo o DoomResume…");
  } catch (e) { aviso(e.message, true); }
}

// ------------------------------------------------------------------ personalidades
const P = { dados: null, atual: null, original: null, busca: "", timerPrevia: null };
const RITMOS = [["lento", "Lento"], ["normal", "Normal"], ["rapido", "Rápido"], ["frenetico", "Frenético"]];
const NIVEL_INT = ["", "bem de leve", "de leve", "marcada", "forte", "exagerada"];
const NIVEL_3 = ["nenhum", "um pouco", "bastante", "o tempo todo"];

async function carregarPersonalidades() {
  try { P.dados = await api("/api/personalidades"); } catch (_) { P.dados = { disponivel: false }; }
  previaPerfilAtivo = { id: null, dados: null }; // um perfil pode ter sido editado
  desenharSelectPerfil();
}

function todosPerfis() {
  return P.dados && P.dados.disponivel ? [...P.dados.prontos.map((p) => ({ ...p, _pronto: true })), ...P.dados.meus] : [];
}

function desenharSelectPerfil() {
  const sel = $("#perfil");
  if (!sel) return;
  const perfis = todosPerfis();
  sel.closest(".linha").hidden = !perfis.length;
  sel.innerHTML = `<option value="">Nenhuma (só o estilo)</option>` + perfis.map((p) =>
    `<option value="${esc(p.id)}" ${p.id === S.op.perfil ? "selected" : ""}>${esc((p.emoji ? p.emoji + " " : "") + p.nome)}</option>`).join("");
  if (S.sistema) { desenharVelocidade(); desenharFavoritos(); }
}

function emocoes() {
  if (P.dados.emocoes) return P.dados.emocoes;
  const g = P.dados.grupos.find((x) => x.id === "emocao" || /^emo/i.test(x.nome));
  return g ? g.tracos : [];
}

async function abrirPersonalidades() {
  if (!P.dados) await carregarPersonalidades();
  const ok = P.dados && P.dados.disponivel;
  $("#perfis-indisponivel").hidden = ok;
  $("#lista-perfis").hidden = $("#editor-perfil").hidden = !ok;
  if (!ok) return;
  if (!P.atual) escolherPerfil(todosPerfis().find((p) => p.id === S.op.perfil) || todosPerfis()[0]);
  else desenharPerfis();
}

function escolherPerfil(p) {
  P.original = p;
  P.atual = JSON.parse(JSON.stringify(p || { nome: "", tracos: [] }));
  delete P.atual._pronto;
  P.atual.tracos = P.atual.tracos || [];
  desenharPerfis();
}

function novoPerfil() {
  P.original = null;
  P.atual = { id: "", nome: "Meu perfil", emoji: "🎙️", tracos: [], emocao: "", intensidade: 3, ritmo: "normal", girias: 1, humor: 1, bordao: "", voz: "", descricao_livre: "" };
  desenharPerfis();
  $("#perfil-nome").select();
}

function desenharListaPerfis() {
  const item = (p) => `<button class="ep${P.atual && P.original && p.id === P.original.id ? " on" : ""}" data-perfil="${esc(p.id)}">
    ${p.id === S.op.perfil ? `<em class="marca">EM USO</em>` : ""}<small>${p._pronto ? "Pronto" : "Meu perfil"}</small>
    <span><i class="emoji">${esc(p.emoji || "")}</i>${esc(p.nome)}</span></button>`;
  const prontos = P.dados.prontos.map((p) => ({ ...p, _pronto: true }));
  $("#lista-perfis").innerHTML = `<button class="btn pri" id="perfil-novo" style="margin-bottom: 10px">+ Criar perfil</button>`
    + (P.dados.meus.length ? `<div class="grupo-titulo">MEUS PERFIS</div>${P.dados.meus.map(item).join("")}` : "")
    + `<div class="grupo-titulo" style="margin-top: 10px">PRONTOS</div>${prontos.map(item).join("")}`;
  $("#perfil-novo").onclick = novoPerfil;
  $("#lista-perfis").querySelectorAll("[data-perfil]").forEach((b) => (b.onclick = () => escolherPerfil(todosPerfis().find((p) => p.id === b.dataset.perfil))));
}

function desenharPerfis() {
  desenharListaPerfis();
  const a = P.atual, pronto = !!(P.original && P.original._pronto);
  $("#perfil-emoji").textContent = a.emoji || "🎙️";
  $("#perfil-tipo").textContent = !a.id ? "Perfil novo (ainda não salvo)" : pronto ? "Perfil pronto: se mudar algo, ele vira um perfil seu" : "Meu perfil";
  $("#perfil-nome").value = a.nome || "";
  desenharChips();
  $("#perfil-emocao").innerHTML = `<option value="">Automática (pelos traços)</option>` + emocoes().map((e) =>
    `<option value="${esc(e.id)}" ${e.id === a.emocao ? "selected" : ""}>${esc((e.emoji ? e.emoji + " " : "") + e.rotulo)}</option>`).join("");
  $("#perfil-intensidade").value = a.intensidade ?? 3;
  $("#perfil-girias").value = a.girias ?? 1;
  $("#perfil-humor").value = a.humor ?? 1;
  textosNiveis();
  pilulas($("#perfil-ritmo"), RITMOS, a.ritmo || "normal", (v) => { mudar({ ritmo: v }); desenharPerfis(); });
  $("#perfil-voz").innerHTML = `<option value="">A voz escolhida na tela inicial</option>` + S.sistema.vozes.map((v) =>
    `<option value="${esc(v.id)}" ${v.id === a.voz ? "selected" : ""}>${esc(v.nome)}</option>`).join("");
  $("#perfil-bordao").value = a.bordao || "";
  $("#perfil-descricao").value = a.descricao_livre || "";
  $("#perfil-apagar").hidden = !a.id || pronto;
  $("#perfil-salvar").textContent = pronto ? "Salvar como meu" : "Salvar perfil";
  $("#perfil-usar").textContent = a.id && a.id === S.op.perfil ? "Em uso nos vídeos" : "Usar nos vídeos";
  $("#perfil-status").textContent = "";
  agendarPrevia();
}

function desenharChips() {
  const a = P.atual, busca = P.busca.trim().toLowerCase();
  $("#grupos-tracos").innerHTML = P.dados.grupos.map((g) => {
    const tracos = g.tracos.filter((t) => !busca || `${t.rotulo} ${t.descricao}`.toLowerCase().includes(busca));
    if (!tracos.length) return "";
    return `<div class="grupo-tracos"><div class="grupo-titulo">${esc(g.nome.toUpperCase())}</div><div class="chips">${tracos.map((t) =>
      `<button class="chip${a.tracos.includes(t.id) ? " on" : ""}" data-traco="${esc(t.id)}" title="${esc(t.descricao)}">${t.emoji ? `<span aria-hidden="true">${esc(t.emoji)}</span>` : ""}${esc(t.rotulo)}</button>`).join("")}</div></div>`;
  }).join("") || `<div class="dica">Nenhum traço com esse nome.</div>`;
  $("#grupos-tracos").querySelectorAll("[data-traco]").forEach((b) => (b.onclick = () => {
    const id = b.dataset.traco, tr = P.atual.tracos;
    mudar({ tracos: tr.includes(id) ? tr.filter((x) => x !== id) : [...tr, id] });
    b.classList.toggle("on");
  }));
}

function textosNiveis() {
  $("#txt-intensidade").textContent = NIVEL_INT[+$("#perfil-intensidade").value];
  $("#txt-girias").textContent = NIVEL_3[+$("#perfil-girias").value];
  $("#txt-humor").textContent = NIVEL_3[+$("#perfil-humor").value];
}

// Mexer num perfil pronto transforma ele num rascunho seu (o pronto continua igual).
function mudar(campos) {
  if (P.original && P.original._pronto && P.atual.id === P.original.id) {
    P.atual.id = "";
    if (P.atual.nome === P.original.nome) P.atual.nome = `${P.original.nome} (meu)`;
    $("#perfil-nome").value = P.atual.nome;
    $("#perfil-tipo").textContent = "Perfil novo baseado num pronto (ainda não salvo)";
    $("#perfil-apagar").hidden = true;
    $("#perfil-salvar").textContent = "Salvar perfil";
  }
  Object.assign(P.atual, campos);
  $("#perfil-status").textContent = "Alterações não salvas";
  agendarPrevia();
}

function agendarPrevia() {
  clearTimeout(P.timerPrevia);
  P.timerPrevia = setTimeout(async () => {
    try {
      const r = await enviarJSON("/api/personalidades/previa", "POST", P.atual);
      $("#perfil-previa").textContent = (r.personalidade || "(sem instruções extras)")
        + (r.emocao ? `\n\nEmoção da voz: ${r.emocao}` : "") + (r.velocidade ? `\nVelocidade: ${Number(r.velocidade).toFixed(2).replace(".", ",")}×` : "");
    } catch (e) { $("#perfil-previa").textContent = e.message; }
  }, 350);
}

async function salvarPerfil() {
  try {
    const salvo = await enviarJSON("/api/personalidades", "PUT", P.atual);
    await carregarPersonalidades();
    escolherPerfil(todosPerfis().find((p) => p.id === salvo.id) || salvo);
    $("#perfil-status").textContent = "Salvo";
    return salvo;
  } catch (e) { aviso(e.message, true); return null; }
}

function ligarPersonalidades() {
  $("#busca-traco").oninput = (e) => { P.busca = e.target.value; desenharChips(); };
  $("#perfil-nome").oninput = (e) => mudar({ nome: e.target.value });
  $("#perfil-emocao").onchange = (e) => mudar({ emocao: e.target.value });
  $("#perfil-voz").onchange = (e) => mudar({ voz: e.target.value });
  $("#perfil-bordao").oninput = (e) => mudar({ bordao: e.target.value });
  $("#perfil-descricao").oninput = (e) => mudar({ descricao_livre: e.target.value });
  ["intensidade", "girias", "humor"].forEach((k) => ($(`#perfil-${k}`).oninput = (e) => { mudar({ [k]: +e.target.value }); textosNiveis(); }));
  $("#perfil-salvar").onclick = salvarPerfil;
  $("#perfil-apagar").onclick = async () => {
    if (!confirm(`Apagar o perfil "${P.atual.nome}"?`)) return;
    try {
      await api(`/api/personalidades/${encodeURIComponent(P.atual.id)}`, { method: "DELETE" });
      if (S.op.perfil === P.atual.id) S.op.perfil = "";
      await carregarPersonalidades();
      escolherPerfil(todosPerfis()[0]);
    } catch (e) { aviso(e.message, true); }
  };
  $("#perfil-usar").onclick = async () => {
    let id = P.atual.id;
    if (!id || $("#perfil-status").textContent === "Alterações não salvas") {
      const salvo = await salvarPerfil();
      if (!salvo) return;
      id = salvo.id;
    }
    S.op.perfil = id;
    desenharPerfis();
    desenharSelectPerfil();
    aviso(`"${P.atual.nome}" vai ser usado nos próximos roteiros.`);
  };
  $("#perfil-ouvir").onclick = async () => {
    const b = $("#perfil-ouvir");
    b.disabled = true;
    try {
      const prev = await enviarJSON("/api/personalidades/previa", "POST", P.atual);
      const texto = P.atual.bordao ? `${P.atual.bordao} Hoje a gente vai aprender esse assunto rapidinho.` : null;
      const r = await enviarJSON("/api/voz/amostra", "POST", {
        voz: P.atual.voz || S.op.voz, velocidade: prev.velocidade || S.op.velocidade, emocao: prev.emocao || null, texto,
      });
      const audio = $("#audio-amostra");
      audio.src = URL.createObjectURL(await r.blob());
      audio.play();
    } catch (e) { aviso(e.message, true); }
    b.disabled = false;
  };
}

// ------------------------------------------------------------------ vozes
async function carregarVozes() {
  let d;
  try { d = await api(`/api/vozes?idioma=${encodeURIComponent(S.op.idioma || "")}`); } catch (e) { return aviso(e.message, true); }
  const idi = ((S.sistema && S.sistema.idiomas) || []).find((i) => i.id === d.idioma);
  if (S.tela === "vozes") $("#subtitulo").textContent = d.idioma && d.idioma !== "pt-BR" && idi
    ? `Vozes em ${idi.nome} (troque o idioma em Novo material > Opções avançadas)` : "Escolha, crie ou clone a voz do narrador";
  $("#vozes-indisponivel").hidden = d.disponivel;
  $("#grade-vozes").hidden = $("#lateral-vozes").hidden = !d.disponivel;
  if (!d.disponivel) return;
  // "atualizar": criada numa versão antiga (sotaque de Portugal). Continua funcionando até ser recriada.
  const velhas = d.vozes.filter((v) => v.pronta && v.atualizar).length;
  const faltam = d.vozes.filter((v) => !v.pronta).length + velhas;
  S.listaVozes = d.vozes;
  const m = d.motor && !d.motor.erro ? d.motor : null;
  const instalado = !m || m.instalado;
  desenharMotor(m, d.vozes.length, faltam, velhas);
  $("#vozes-todas").hidden = !faltam || !$("#motor-vozes").hidden;
  $("#vozes-todas").textContent = velhas ? `Criar ou atualizar ${faltam} vozes` : `Criar as ${faltam} vozes que faltam`;
  $("#grade-vozes").innerHTML = d.vozes.map((v) => `<div class="voz${v.nome === S.op.voz ? " on" : ""}${v.pronta ? "" : " falta"}">
    <div class="cab"><strong>${esc(v.nome.replace(/_/g, " "))}</strong>${v.nome === S.op.voz ? `<span class="tag">EM USO</span>` : ""}${v.pronta && v.atualizar ? `<span class="tag" title="Criada antes da correção do sotaque. Clique em Refazer ou em Atualizar as vozes.">SOTAQUE ANTIGO</span>` : ""}</div>
    <div class="desc">${esc(v.descricao)}</div>
    <div class="tags">${[v.genero, v.origem === "gravacao" ? "clonada" : "", ...v.tags].filter(Boolean).map((x) => `<span class="tag">${esc(x)}</span>`).join("")}</div>
    <div class="botoes">${v.pronta
      ? `<button class="btn peq" data-ouvir="${esc(v.audio)}">Ouvir</button><button class="btn peq${v.nome === S.op.voz ? "" : " pri"}" data-usar="${esc(v.nome)}">${v.nome === S.op.voz ? "Em uso" : "Usar"}</button>${v.origem === "gravacao" ? "" : `<button class="btn peq${v.atualizar ? " pri" : ""}" data-refazer="${esc(v.nome)}">${v.atualizar ? "Atualizar esta voz" : "Refazer"}</button>`}`
      : `<button class="btn peq pri" data-refazer="${esc(v.nome)}">Criar esta voz</button>`}</div></div>`).join("");
  const g = $("#grade-vozes");
  g.querySelectorAll("[data-ouvir]").forEach((b) => (b.onclick = () => { const a = $("#audio-amostra"); a.src = b.dataset.ouvir + "?t=" + Date.now(); a.play(); }));
  g.querySelectorAll("[data-usar]").forEach((b) => (b.onclick = () => {
    S.op.voz = b.dataset.usar;
    enviarJSON("/api/preferencias", "POST", { voz: S.op.voz }).catch(() => {});
    desenharOpcoes(); carregarVozes(); aviso("Voz escolhida para os próximos vídeos.");
  }));
  // Uma voz só: roda como trabalho (baixa os modelos se faltar, andamento em Gerando), sem mexer nas outras.
  g.querySelectorAll("[data-refazer]").forEach((b) => (b.onclick = () => rodarVozes([b.dataset.refazer], true)));
  // Sem o motor instalado, criar/clonar não funciona: os botões esperam o passo 1.
  const semMotor = "Instale o motor de vozes primeiro (no topo da página).";
  [...g.querySelectorAll("[data-refazer]"), $("#voz-criar"), $("#clone-arquivo")].forEach((b) => {
    b.disabled = !instalado;
    b.title = instalado ? (b.dataset.refazer ? "Gerar de novo a partir da descrição" : "") : semMotor;
  });
  $("#clone-arquivo").parentElement.classList.toggle("desligado", !instalado);
}

function desenharMotor(m, total, faltam, velhas = 0) {
  const card = $("#motor-vozes");
  if (!m) { card.hidden = true; return; }
  const modelosOk = m.modelos.every((x) => x.baixado);
  card.hidden = m.instalado && modelosOk && !faltam && m.gpu && m.motor_config === "qwen";
  const passo = (feito, titulo, dica, botao = "") => `<div class="etapa${feito ? " feita" : ""}"><span class="bola">${feito ? "✓" : ""}</span>
    <span class="nome">${titulo}<small>${dica}</small></span>${botao}</div>`;
  const verbo = velhas ? "criar ou atualizar" : "criar";
  const criar = !modelosOk && faltam ? `Baixar e ${verbo} ${faltam} vozes` : faltam ? `${velhas ? "Criar ou atualizar" : "Criar as"} ${faltam} vozes` : "Baixar os modelos";
  $("#passos-motor").innerHTML = [
    passo(m.instalado, "Instalar o motor de vozes (Qwen3-TTS)",
      m.instalado ? "Instalado." : "O DoomResume fecha, instala numa janela preta (uns minutos) e abre de novo sozinho.",
      m.instalado ? "" : `<button class="btn pri" id="motor-instalar">Instalar</button>`),
    passo(modelosOk, "Baixar os modelos de voz (uns 9 GB)",
      modelosOk ? "Baixados em recursos/modelos." : "Baixam junto com o próximo passo, só na primeira vez."),
    passo(!faltam, "Criar as vozes do catálogo",
      (velhas ? `${velhas} voz${velhas > 1 ? "es foram criadas" : " foi criada"} antes da correção do sotaque (saíam com sotaque de Portugal): recrie para ficar com sotaque brasileiro. ` : "")
      + `${total - faltam} de ${total} prontas. Leva alguns minutos na placa de vídeo; o andamento aparece em Gerando.`,
      m.instalado && (faltam || !modelosOk) ? `<button class="btn pri" id="motor-criar">${criar}</button>` : ""),
  ].join("");
  const alertas = [];
  if (m.torch && !m.gpu) alertas.push(`O torch instalado (${m.torch}) não usa a placa de vídeo: as vozes vão funcionar, mas bem devagar.`);
  if (m.motor_config !== "qwen") alertas.push(`O seu recursos/config.yaml manda narrar com "${m.motor_config}". Para usar estas vozes, troque narracao.motor para qwen.`);
  $("#motor-alerta").hidden = !alertas.length;
  $("#motor-alerta").textContent = alertas.join(" ");
  if ($("#motor-instalar")) $("#motor-instalar").onclick = instalarMotor;
  if ($("#motor-criar")) $("#motor-criar").onclick = criarCatalogo;
}

async function instalarMotor() {
  if (!confirm("Instalar o motor de vozes agora?\n\nO DoomResume vai fechar, instalar numa janela preta (uns minutos, baixa cerca de 1 GB) e abrir de novo sozinho quando terminar. Não feche a janela preta.")) return;
  try {
    await enviarJSON("/api/vozes/instalar-motor", "POST", {});
    aviso("Fechando para instalar… o DoomResume abre de novo sozinho.");
  } catch (e) { aviso(e.message, true); }
}

// Escolher quais vozes criar ou atualizar (antes recriava todas de uma vez).
function criarCatalogo() {
  const pend = (S.listaVozes || []).filter((v) => v.origem !== "gravacao" && (!v.pronta || v.atualizar));
  if (!pend.length) return rodarVozes(null, false);
  $("#vozes-escolha").innerHTML = pend.map((v) => `<label class="voz-escolha"><input type="checkbox" value="${esc(v.nome)}" checked>
    <span><strong>${esc(v.nome.replace(/_/g, " "))}</strong> <span class="tag">${v.pronta ? "SOTAQUE ANTIGO" : "FALTA"}</span><small>${esc(v.descricao)}</small></span></label>`).join("");
  const marcadas = () => [...$("#vozes-escolha").querySelectorAll("input:checked")].map((i) => i.value);
  const atualizar = () => { const n = marcadas().length; $("#vozes-ok").disabled = !n; $("#vozes-ok").textContent = n ? `Criar ${n} voz${n > 1 ? "es" : ""}` : "Marque pelo menos uma"; };
  $("#vozes-escolha").onchange = atualizar;
  $("#vozes-marcar").onclick = () => { const cx = [...$("#vozes-escolha").querySelectorAll("input")]; const todas = cx.every((i) => i.checked); cx.forEach((i) => (i.checked = !todas)); atualizar(); };
  $("#vozes-ok").onclick = () => { const n = marcadas(); $("#dlg-vozes").close(); rodarVozes(n, true); };
  atualizar();
  $("#dlg-vozes").showModal();
}

async function rodarVozes(nomes, refazer) {
  try {
    const idioma = S.op.idioma || "pt-BR";
    S.trabalho = await enviarJSON("/api/vozes/criar-catalogo", "POST", nomes ? { nomes, refazer, idioma } : { idioma });
    ir("gerando");
    acompanhar();
  } catch (e) { aviso(e.message, true); }
}

async function acaoVoz(botao, url, corpo, opcoes = null) {
  const texto = botao.textContent;
  botao.disabled = true;
  botao.textContent = "Criando… (pode levar 1 min)";
  try {
    await (opcoes ? api(url, opcoes) : enviarJSON(url, "POST", corpo));
    aviso("Voz pronta!");
    await carregarSistema();
    S.sistema && desenharOpcoes();
    await carregarVozes();
  } catch (e) { aviso(e.message, true); }
  botao.disabled = false;
  botao.textContent = texto;
}

function ligarVozes() {
  $("#vozes-todas").onclick = criarCatalogo;
  $("#voz-criar").onclick = () => acaoVoz($("#voz-criar"), "/api/vozes/criar", { nome: $("#voz-nome").value, descricao: $("#voz-descricao").value });
  $("#clone-arquivo").onchange = (e) => {
    const arq = e.target.files[0];
    if (!arq) return;
    if (!$("#clone-nome").value.trim()) { e.target.value = ""; return aviso("Dê um nome para a voz antes de escolher o áudio.", true); }
    if (!$("#clone-permissao").checked) { e.target.value = ""; return aviso("Marque que a voz é sua ou que você tem autorização da pessoa para clonar.", true); }
    acaoVoz($("#clone-arquivo").parentElement, "/api/vozes/clonar", null, {
      method: "POST", body: arq,
      headers: { "X-Nome": encodeURIComponent($("#clone-nome").value), "X-Arquivo": encodeURIComponent(arq.name) },
    });
    e.target.value = "";
  };
}

iniciar();
