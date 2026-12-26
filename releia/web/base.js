// Peças usadas por todas as telas: elementos, avisos, janelas, servidor e recados entre módulos.

export const $ = id => document.getElementById(id);
export const suave = () => matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth";
export const estreita = () => matchMedia("(max-width: 900px)").matches;
export const plural = (n, um, varios) => `${n.toLocaleString("pt-BR")} ${n === 1 ? um : varios}`;
export const limpar = t => t.replace(/[ \t\r\n\f]+/g, " ").trim();
export const novoId = () => crypto.randomUUID?.() || Date.now().toString(36) + Math.random().toString(36).slice(2);
export const dolares = v => `US$ ${v.toLocaleString("pt-BR", {minimumFractionDigits: v < 1 ? 3 : 2, maximumFractionDigits: v < 1 ? 3 : 2})}`;
export const quando = t => new Date(t).toLocaleString("pt-BR", {day: "numeric", month: "short", hour: "2-digit", minute: "2-digit"});

export function criar(tag, classe, texto) {
  const el = document.createElement(tag);
  if (classe) el.className = classe;
  if (texto != null) el.textContent = texto;
  return el;
}
export function botao(texto, acao, classe = "discreto", nomeDoIcone) {
  const b = criar("button", classe, texto);
  b.type = "button";
  b.onclick = acao;
  return nomeDoIcone ? rotular(b, nomeDoIcone, texto) : b;
}
export function rotular(el, nomeDoIcone, texto) {
  el.replaceChildren(icone(nomeDoIcone), texto);
  return el;
}
const SVG = "http://www.w3.org/2000/svg";
export function icone(nome) {
  const s = document.createElementNS(SVG, "svg"), u = document.createElementNS(SVG, "use");
  s.setAttribute("class", "i");
  s.setAttribute("aria-hidden", "true");
  u.setAttribute("href", `/web/icones.svg#${nome}`);
  s.append(u);
  return s;
}
export function botaoIcone(nome, rotulo, acao, classe = "icone") {
  const b = botao("", acao, classe);
  b.append(icone(nome));
  b.title = rotulo;
  b.setAttribute("aria-label", rotulo);
  return b;
}
export function com(el, ...filhos) {
  el.append(...filhos.flat().filter(f => f != null && f !== false));
  return el;
}

/* ---------- recados entre módulos ---------- */

const ouvintes = {};
export const ouvir = (nome, fazer) => (ouvintes[nome] ??= []).push(fazer);
export const emitir = (nome, ...dados) => {
  if (nome === "mudou" && apertado) adiado = true;
  else ouvintes[nome]?.forEach(f => f(...dados));
};
// Sair do texto guarda o que foi digitado e redesenha as listas. Com o botão do mouse apertado isso espera soltar,
// senão o botão clicado seria trocado por outro no meio do clique, e o clique se perderia.
let apertado = false, adiado = false, soltando;
const apertar = () => { clearTimeout(soltando); apertado = true; };
function soltar() {
  clearTimeout(soltando);
  apertado = false;
  if (adiado) { adiado = false; emitir("mudou"); }
}
const soltarLogo = () => { clearTimeout(soltando); soltando = setTimeout(soltar); };
for (const e of ["pointerdown", "mousedown"]) addEventListener(e, apertar, true);
for (const e of ["pointerup", "pointercancel", "mouseup", "dragend"]) addEventListener(e, soltarLogo, true);
addEventListener("click", soltar);
addEventListener("blur", e => { if (e.target === window) soltar(); });

/* ---------- avisos ---------- */

// Com uma janela aberta, só o que está dentro dela recebe cliques: o aviso acompanha a que estiver na frente.
function acompanhar() {
  const r = $("recado"), visivel = r.matches(":popover-open"), dono = [...document.querySelectorAll("dialog:modal")].at(-1) || document.body;
  if (r.parentElement === dono) return;
  dono.append(r);
  if (visivel) r.showPopover();
}
let somem;
function recado(texto, classe, acao) {
  const r = $("recado");
  clearTimeout(somem);
  r.hidePopover();
  if (!texto) return;
  r.className = classe;
  r.replaceChildren(criar("span", "", texto));
  if (acao) r.append(botao(acao[0], () => { recado(""); acao[1](); }));
  r.append(botaoIcone("close", "Fechar aviso", () => recado(""), "icone fechar"));
  acompanhar();
  r.showPopover();
  if (!classe) somem = setTimeout(() => recado(""), acao ? 9000 : 5000);
}
export function erro(texto) {
  const inicio = !$("inicio").hidden && !$("janela").open;
  $("erro-inicio").textContent = texto;
  $("erro-inicio").hidden = !(inicio && texto);
  if (inicio) recado("");
  else recado(texto, "erro");
}
export const avisar = (texto, acao) => recado(texto, "", acao);

/* ---------- servidor ---------- */

export async function pedir(caminho, opcoes) {
  let r;
  try { r = await fetch(caminho, opcoes); }
  catch (e) {
    if (e.name === "AbortError") throw e;
    throw new Error("O Releia parou de responder por dentro. Feche e abra o programa de novo.");
  }
  if (!r.ok) {
    const d = await r.json().catch(() => ({})), e = new Error(typeof d.detail === "string" ? d.detail : "Algo deu errado no Releia. Tente de novo.");
    e.status = r.status;
    throw e;
  }
  return r;
}
export const mandar = (caminho, dados, sinal) => pedir(caminho, {
  method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(dados), signal: sinal,
});
export function formulario(campos) {
  const f = new FormData();
  for (const [nome, valor] of Object.entries(campos)) Array.isArray(valor) ? f.append(nome, ...valor) : f.append(nome, valor);
  return f;
}
export const nomeDe = r => decodeURIComponent(r.headers.get("X-Releia-Nome") || "livro");

// O que o servidor sabe: camadas, normas, se a IA está ligada e quanto já gastou.
export const servidor = {camadas: [], normas: {}, ia: false, modelos: [], provedores: {}, gasto: {total: 0, limite: null}};
export async function atualizarServidor(dados) {
  Object.assign(servidor, dados || await (await pedir("/api/estado")).json());
  emitir("servidor");
}

// O modelo escolhido, ou o padrão se a escolha antiga não vale mais.
export const modeloAtual = () => servidor.modelos.find(m => m.id === preferencias.modelo) || servidor.modelos[0];
export const avisoDeEnvio = () => modeloAtual()?.provedor === "claude" ? "O que a IA lê é enviado para a Anthropic, que faz o Claude."
  : "O que a IA lê é enviado para o Google. No plano grátis do Gemini, ele pode usar esse texto e pessoas podem ler.";

/* ---------- preferências, guardadas no computador ---------- */

export const preferencias = {camadas: ["ortografia", "sintaxe", "semantica", "consistencia"], norma: "abnt", marcas: true, modelo: "", letra: 19, escopo: "livro", painel: true, lateral: true};
try { Object.assign(preferencias, JSON.parse(document.querySelector("meta[name=preferencias]").content)); } catch { /* usa o padrão */ }
let gravando = Promise.resolve();
export function preferir(nome, valor) {
  preferencias[nome] = valor;
  const corpo = JSON.stringify(preferencias);
  gravando = gravando.then(() => fetch("/api/preferencias", {method: "PUT", headers: {"Content-Type": "application/json"}, body: corpo, keepalive: true})).catch(() => {});
}

/* ---------- janelas ---------- */

export function campo(c) {
  const l = criar("label", c.marcar ? "opcao" : "", c.marcar ? "" : c.rotulo);
  const i = criar(c.opcoes ? "select" : c.linhas ? "textarea" : "input");
  i.name = c.nome;
  if (c.marcar) { i.type = "checkbox"; i.checked = !!c.valor; l.append(i, " " + c.rotulo); return l; }
  if (c.opcoes) i.append(...c.opcoes.map(([v, t]) => new Option(t, v)));
  else {
    if (c.tipo) i.type = c.tipo;
    if (c.linhas) i.rows = c.linhas;
    i.placeholder = c.dica || "";
    i.autocomplete = c.completar || "off";
    for (const x of ["min", "max", "step", "minLength", "maxLength"]) if (c[x] != null) i[x] = c[x];
  }
  i.value = c.valor ?? "";
  if (c.opcoes && i.selectedIndex < 0) i.selectedIndex = 0;
  if (c.obrigatorio) i.required = true;
  l.append(i);
  if (c.nota) l.append(criar("small", "", c.nota));
  return l;
}

const ICONES = {Criar: "add", Apagar: "delete", Tirar: "delete", "Apagar o acesso": "delete", "Apagar ficha": "delete", "Tirar link": "delete", "Criar senha": "lock", Entrar: "lock_open",
  Continuar: "arrow_forward", "Abrir o Google": "login", Trocar: "key", "Mudar limites": "tune", "Começar": "neurology", "Aceitar todas": "done_all", "Começar a escrever": "edit",
  Guardar: "bookmark_add", Salvar: "save", "Esqueci a senha": "help"};
let desistir = () => {};
// Pergunta curta. Devolve os campos, ou null se a pessoa desistir. Com `tentar`, a janela só
// fecha quando ele der certo; o erro aparece dentro dela.
export function perguntar(titulo, campos, confirmar, {outra, tentar} = {}) {
  const d = $("dialogo"), f = criar("form"), falha = criar("p", "erro");
  falha.hidden = true;
  falha.setAttribute("role", "alert");
  f.append(criar("h2", "", titulo), ...campos.map(c => c.texto ? criar("p", "", c.texto) : c.no || campo(c)), falha);
  const linha = criar("div", "linha fim"), ok = rotular(criar("button", "botao escuro"), ICONES[confirmar] || "check", confirmar);
  if (outra) linha.append(botao(outra, () => fim({outra: true}), "discreto lado", ICONES[outra]));
  linha.append(botao("Cancelar", () => fim(null)), ok);
  f.append(linha);
  desistir();  // uma pergunta por vez: a anterior conta como cancelada
  if (d.open) d.close();
  acompanhar();
  d.replaceChildren(f);
  let resolver, resposta = null;
  const fim = r => { resposta = r; d.close(); };
  f.onsubmit = async e => {
    e.preventDefault();
    const r = Object.fromEntries(new FormData(f));
    if (!tentar) return fim(r);
    ok.disabled = true;
    falha.hidden = true;
    try { fim({...r, feito: await tentar(r)}); }
    catch (x) { falha.textContent = x.message; falha.hidden = false; f.querySelector("input[type=password]")?.select(); }
    ok.disabled = false;
  };
  d.onclose = () => { if (!d.open) { resolver(resposta); acompanhar(); } };
  desistir = () => resolver(null);
  d.showModal();
  acompanhar();
  if (!campos.some(c => c.nome)) ok.focus();
  return new Promise(r => { resolver = r; });
}

// Janela com conteúdo livre. `montar` devolve os elementos e pode ser chamada de novo por `redesenhar`.
let aberta = null;
export function janela(titulo, montar, {classe = ""} = {}) {
  const d = $("janela");
  d.className = classe;
  const esta = aberta = {
    fechar: () => aberta === esta && d.close(),
    viva: () => aberta === esta && d.open,
    redesenhar() {
      if (aberta !== esta) return;
      const topo = d.scrollTop, x = botaoIcone("close", "Fechar", () => d.close(), "icone fechar");
      const novos = [com(criar("header"), criar("h2", "", titulo), x), com(criar("div", "corpo"), montar(esta))];
      for (const e of d.querySelectorAll(":scope > :not(#recado)")) e.remove();
      d.prepend(...novos);
      d.scrollTop = topo;
    },
  };
  d.onclose = () => { if (aberta === esta) aberta = null; acompanhar(); };
  esta.redesenhar();
  if (!d.open) d.showModal();
  acompanhar();
  d.scrollTop = 0;
  return esta;
}

export function pegarArquivo(aceita, fazer, limite = 20) {
  const i = criar("input");
  i.type = "file";
  i.accept = aceita;
  i.onchange = () => {
    const a = i.files[0];
    if (!a) return;
    if (a.size > limite * 1024 * 1024) return erro(`O arquivo passa de ${limite} MB. Use um menor.`);
    fazer(a);
  };
  i.click();
}
export function paraBase64(bytes) {
  let t = "";
  for (let p = 0; p < bytes.length; p += 32768) t += String.fromCharCode(...bytes.subarray(p, p + 32768));
  return btoa(t);
}
export const deBase64 = t => Uint8Array.from(atob(t), c => c.charCodeAt(0));
