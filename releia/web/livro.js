// O livro aberto e tudo o que se faz com ele. O original nunca muda: cada edição entra numa lista
// de operações, e o livro de agora é sempre "original + operações".

import * as M from "./modelo.js";
import {Zip} from "./zip.js";
import * as gaveta from "./gaveta.js";
import {$, deBase64, emitir, erro, formulario, limpar, novoId, pedir, rotular} from "./base.js";

const SALVOS = {operacoes: [], notas: [], ignoradas: [], dicionario: [], biblia: [], fontes: [], versoes: [], revisoes: {},
                conversa: [], gasto: 0, aba: "revisao", atual: null, drive: {}, rodada: null};
const novo = () => ({...structuredClone(SALVOS), id: null, original: null, fonte: null, livro: null, zip: null, desfeitas: [], mudancas: []});

// operacoes: o que foi feito, em ordem. desfeitas: o que dá para refazer. mudancas: blocos que
// trocaram de lugar nesta sessão. notas: sugestões e comentários em aberto, nunca aplicados sozinhos.
export const L = {...novo(), sessao: 0, ocupado: false};

export const pagina = (arquivo = L.atual) => L.livro?.paginas.find(p => p.arquivo === arquivo);
export const textoBloco = b => M.textoDe(b.corridas);
export const editavel = b => b && (b.tipo === "texto" || b.tipo === "titulo");
export const paragrafo = (corridas, extra = {}) => ({tipo: "texto", marca: "p", atributos: {}, recipiente: null, composto: false, corridas, ...extra});
export const semId = ({id, ...a}) => a;
export const nomeDoCapitulo = arquivo => arquivo === null ? "Ficha do livro" : pagina(arquivo)?.titulo || "";

const contagens = new WeakMap();
function palavrasDoBloco(b) {
  if (!b.corridas) return 0;
  if (!contagens.has(b)) contagens.set(b, (textoBloco(b).match(/[\p{L}\p{N}]+/gu) || []).length);
  return contagens.get(b);
}
export const palavras = p => p.blocos.reduce((s, b) => s + palavrasDoBloco(b), 0);
export const assinar = p => M.assinatura(p.blocos.map(b => editavel(b) ? textoBloco(b) : ""));
export const paraIA = () => L.livro.paginas.map(p => ({
  titulo: p.titulo, blocos: p.blocos.map(b => ({tipo: b.tipo, texto: b.tipo === "imagem" ? b.alt || "" : textoBloco(b)})),
}));

// A página avisa por aqui o que foi digitado e ainda está só na tela.
let sincronizador = () => {};
export const aoSincronizar = f => { sincronizador = f; };
export const sincronizar = () => sincronizador();

/* ---------- servidor ---------- */

const CAMPOS = {
  trocar: ["arquivo", "bloco", "antes", "depois"], ficha: ["campo", "valor"], imagem: ["modo", "arquivo", "bloco", "dados", "alt"],
  capa: ["dados"], capitulo_novo: ["depois_de", "titulo", "paragrafos"], capitulo_apagar: ["arquivo"], capitulo_mover: ["arquivo", "depois_de"],
};
const semExtra = ({tipo, marca, atributos, corridas, recipiente}) => ({tipo, marca, atributos, corridas, recipiente});
const umPorUm = o => o.tipo === "trocar" && o.antes.length === 1 && o.depois.length === 1;

export function paraServidor(ops) {
  // Edições seguidas no mesmo bloco viram uma só.
  const lista = [];
  for (const o of ops) {
    const u = lista.at(-1);
    if (u && umPorUm(o) && umPorUm(u) && u.arquivo === o.arquivo && u.bloco === o.bloco) lista[lista.length - 1] = {...u, depois: o.depois};
    else lista.push(o);
  }
  return lista.map(o => {
    const x = {tipo: o.tipo};
    for (const c of CAMPOS[o.tipo]) if (o[c] !== undefined) x[c] = c === "antes" || c === "depois" ? o[c].map(semExtra) : o[c];
    return x;
  });
}
export const envio = (ops = L.operacoes, arquivo = L.original) => formulario({
  arquivo, operacoes: [new Blob([JSON.stringify(paraServidor(ops))]), "operacoes.json"],
});
export async function consertar(arquivo, ops) {
  const d = await (await pedir("/api/consertar", {method: "POST", body: envio(ops, arquivo)})).json();
  d.bytes = deBase64(d.epub);
  delete d.epub;
  return d;
}
const chaveDoAviso = o => `${o.tipo}|${o.arquivo}|${o.mensagem}`;
function receber(d) {
  L.zip?.fechar();
  L.zip = new Zip(d.bytes);
  delete d.bytes;
  const vistos = new Set(L.ignoradas.filter(i => i.modulo === "conserto").map(i => i.chave));
  d.ocorrencias = d.ocorrencias.filter(o => o.corrigido || !vistos.has(chaveDoAviso(o)));
  L.livro = d;
}
export function dispensarAviso(o) {
  L.ignoradas = [...L.ignoradas, {modulo: "conserto", texto: o.mensagem, chave: chaveDoAviso(o)}];
  L.livro.ocorrencias = L.livro.ocorrencias.filter(x => x !== o);
}
export function trabalhando(sim) {
  L.ocupado = sim;
  emitir("ocupado", sim);
}

/* ---------- abrir, guardar e fechar ---------- */

export async function abrir(arquivo, guardado) {
  if (L.ocupado) return false;
  erro("");
  trabalhando(true);
  try {
    let fonte = guardado?.fonte || null;
    if (!guardado && !/\.epub$/i.test(arquivo.name)) {
      fonte = arquivo;
      const r = await pedir("/api/importar", {method: "POST", body: formulario({arquivo})});
      arquivo = new File([await r.blob()], arquivo.name.replace(/\.[^.]*$/, "") + ".epub");
    }
    const d = await consertar(arquivo, guardado?.operacoes || []);
    fechar();
    for (const k in SALVOS) if (guardado?.[k] !== undefined) L[k] = guardado[k];
    Object.assign(L, {original: arquivo, fonte, id: guardado?.id || novoId()});
    receber(d);
    if (!pagina() && !(guardado && L.atual === null)) {
      const conferir = L.livro.ocorrencias.find(o => !o.corrigido && o.arquivo && pagina(o.arquivo));
      L.atual = conferir?.arquivo ?? L.livro.paginas[0]?.arquivo ?? null;
    }
    gaveta.livroAberto(L.id, L.original, L.fonte, !!guardado?.noDisco);
    guardarLogo();
    return true;
  } catch (e) {
    erro(e.message);
    return false;
  } finally {
    trabalhando(false);
  }
}
export function fechar() {
  L.sessao++;
  L.zip?.fechar();
  emitir("fechou");
  Object.assign(L, novo());
}

let relogio = null;
const estado = (t, nome) => rotular($("estado"), nome, t);
export function guardarLogo() {
  clearTimeout(relogio);
  estado("Salvando…", "sync");
  relogio = setTimeout(guardarJa, 600);
}
export const salvos = () => Object.fromEntries(Object.keys(SALVOS).map(k => [k, k === "conversa" ? L.conversa.filter(f => !f.pensando) : L[k]]));
// Devolve false se o computador não deixou gravar.
export async function guardarJa() {
  clearTimeout(relogio);
  relogio = null;
  if (!L.livro) return true;
  const deste = L.id;
  try {
    await gaveta.guardar({id: L.id, data: Date.now(), titulo: L.livro.ficha.title, capa: L.livro.capa}, salvos());
    if (deste === L.id && !relogio) estado("Salvo no computador", "computer");
    return true;
  } catch (e) {
    if (deste === L.id) {
      estado(`Não deu para salvar. ${e.message}`, "warning");
      relogio ||= setTimeout(guardarJa, 5000);
    }
    return false;
  }
}
addEventListener("visibilitychange", () => { if (document.hidden && L.livro) { sincronizar(); if (relogio) guardarJa(); } });

/* ---------- operações ---------- */

export function mudou() {
  emitir("mudou");
  guardarLogo();
}

// Notas e avisos que saíram de cena com cada operação, para voltarem se ela for desfeita.
const levadas = new WeakMap();
const levada = op => levadas.get(op) || levadas.set(op, {notas: [], ocorrencias: [], fontes: []}).get(op);

function registrar(op, grupo) {
  op.hora = Date.now();
  if (grupo) op.grupo = grupo;
  L.operacoes.push(op);
  L.desfeitas = [];
  return op;
}

function emendar(op, arquivo, n, k, novos, naTela) {
  // Troca os blocos e leva junto as notas e os avisos que vinham depois.
  const p = pagina(arquivo), m = {arquivo, n, k, m: novos.length};
  p.blocos.splice(n, k, ...novos);
  L.mudancas.push(m);
  if (k !== novos.length) {
    const levar = (lista, fora) => lista.map(x => {
      const outros = x.outros?.some(o => o.arquivo === arquivo)
        ? x.outros.map(o => o.arquivo === arquivo ? {...o, bloco: M.mover(o.bloco, m) ?? o.bloco} : o) : x.outros;
      if (x.arquivo !== arquivo || x.bloco == null) return outros === x.outros ? x : {...x, outros};
      const bloco = M.mover(x.bloco, m);
      if (bloco === null) { fora.push(x); return null; }
      return bloco === x.bloco && outros === x.outros ? x : {...x, bloco, ...(outros && {outros})};
    }).filter(Boolean);
    const fora = levada(op);
    L.notas = levar(L.notas, fora.notas);
    L.fontes = levar(L.fontes, fora.fontes);
    L.livro.ocorrencias = levar(L.livro.ocorrencias, fora.ocorrencias);
  }
  const t = p.blocos.find(b => b.tipo === "titulo" && textoBloco(b).trim());
  if (t) p.titulo = limpar(textoBloco(t).replaceAll(M.OBJETO, ""));
  emitir("emenda", arquivo, n, k, novos, naTela);
}

// Devolve a operação feita, ou null se nada mudou.
export function trocar(arquivo, n, k, novos, {grupo, digitando, naTela} = {}) {
  const p = pagina(arquivo), antes = p.blocos.slice(n, n + k);
  novos = novos.map(b => b.corridas ? {...b, corridas: M.normalizar(b.corridas)} : b);
  if (JSON.stringify(antes) === JSON.stringify(novos)) return null;
  const u = L.operacoes.at(-1);
  let op;
  if (digitando && k === 1 && novos.length === 1 && u && umPorUm(u) && u.digitando && u.arquivo === arquivo && u.bloco === n
      && Date.now() - u.hora < 1500 && !L.desfeitas.length) {
    // Digitação seguida vira uma operação só. Um objeto novo, porque as versões guardam os antigos.
    op = {...u, depois: novos, hora: Date.now()};
    levadas.set(op, levada(u));
    L.operacoes[L.operacoes.length - 1] = op;
  } else op = registrar({tipo: "trocar", arquivo, bloco: n, antes, depois: novos, ...(digitando && {digitando})}, grupo);
  emendar(op, arquivo, n, k, novos, naTela);
  return op;
}
export function mudarFicha(campo, valor, grupo) {
  if (L.livro.ficha[campo] === valor) return null;
  const op = registrar({tipo: "ficha", campo, valor, anterior: L.livro.ficha[campo]}, grupo);
  L.livro.ficha = {...L.livro.ficha, [campo]: valor};
  return op;
}
export function resolver(op, nota) {
  // A nota foi aceita nesta operação. Se a operação for desfeita, a nota volta.
  L.notas = L.notas.filter(x => x.id !== nota.id);
  levada(op).notas.push(nota);
}
export function resolverAviso(op, aviso) {
  L.livro.ocorrencias = L.livro.ocorrencias.filter(x => chaveDoAviso(x) !== chaveDoAviso(aviso));
  levada(op).ocorrencias.push(aviso);
}

// Imagens, capa e capítulos mexem nos arquivos do livro: quem refaz é o servidor.
export async function noServidor(ops, depois) {
  if (L.ocupado) return false;
  trabalhando(true);
  try {
    receber(await consertar(L.original, ops));
    L.operacoes = ops;
    depois?.();
    if (L.atual !== null && !pagina()) L.atual = L.livro.paginas[0]?.arquivo ?? null;
    erro("");
    return true;
  } catch (e) {
    erro(e.message);
    return false;
  } finally {
    trabalhando(false);
    emitir("livro");
    guardarLogo();
  }
}
export async function acrescentar(op, {grupo, depois} = {}) {
  sincronizar();
  const o = {...op, hora: Date.now(), ...(grupo && {grupo})};
  return await noServidor([...L.operacoes, o], () => { L.desfeitas = []; depois?.(); }) ? o : null;
}
export function abrirEspaco(arquivo, n) {
  // O servidor pôs um bloco novo na posição n: as notas de baixo descem.
  const m = {arquivo, n, k: 0, m: 1};
  L.mudancas.push(m);
  const descer = lista => lista.map(x => x.arquivo === arquivo && x.bloco != null ? {...x, bloco: M.mover(x.bloco, m)} : x);
  L.notas = descer(L.notas);
  L.fontes = descer(L.fontes);
}

const precisaServidor = o => o.tipo !== "trocar" && o.tipo !== "ficha";
function devolver(op) {
  const v = levadas.get(op);
  if (!v) return;
  L.notas = [...L.notas, ...v.notas];
  L.fontes = [...L.fontes, ...v.fontes];
  L.livro.ocorrencias = [...L.livro.ocorrencias, ...v.ocorrencias];
}
export async function desfazer() {
  sincronizar();
  if (L.ocupado || !L.operacoes.length) return;
  const g = L.operacoes.at(-1).grupo;
  let i = L.operacoes.length - 1;
  while (g && i > 0 && L.operacoes[i - 1].grupo === g) i--;
  const tiradas = L.operacoes.slice(i), ficam = L.operacoes.slice(0, i), refazer = [...L.desfeitas, tiradas];
  if (tiradas.some(precisaServidor)) {
    if (!await noServidor(ficam, () => tiradas.forEach(devolver))) return;
    L.desfeitas = refazer;
  } else {
    for (const o of [...tiradas].reverse()) {
      if (o.tipo === "ficha") L.livro.ficha = {...L.livro.ficha, [o.campo]: o.anterior};
      else emendar({}, o.arquivo, o.bloco, o.depois.length, o.antes);
      devolver(o);
    }
    L.operacoes = ficam;
    L.desfeitas = refazer;
    emitir("onde", tiradas[0]);
  }
  mudou();
}
export async function refazer() {
  sincronizar();
  if (L.ocupado || !L.desfeitas.length) return;
  const volta = L.desfeitas.at(-1), resto = L.desfeitas.slice(0, -1);
  const tirar = o => {
    const v = levada(o), ids = new Set(v.notas.map(n => n.id)), avisos = new Set(v.ocorrencias.map(chaveDoAviso));
    const fontes = new Set(v.fontes.map(f => f.arquivo + f.trecho));
    L.notas = L.notas.filter(n => !ids.has(n.id));
    L.fontes = L.fontes.filter(f => !fontes.has(f.arquivo + f.trecho));
    L.livro.ocorrencias = L.livro.ocorrencias.filter(x => !avisos.has(chaveDoAviso(x)));
  };
  if (volta.some(precisaServidor)) {
    if (!await noServidor([...L.operacoes, ...volta], () => volta.forEach(tirar))) return;
  } else {
    for (const o of volta) {
      if (o.tipo === "ficha") L.livro.ficha = {...L.livro.ficha, [o.campo]: o.valor};
      else { tirar(o); emendar(o, o.arquivo, o.bloco, o.antes.length, o.depois); }
      L.operacoes.push(o);
    }
    emitir("onde", volta.at(-1));
  }
  L.desfeitas = resto;
  mudou();
}
