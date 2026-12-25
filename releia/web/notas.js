// Sugestões e comentários. Nenhum entra no texto sozinho: aqui eles são mostrados por cima da
// página, e só viram edição quando o autor aceita.

import * as M from "./modelo.js";
import {$, avisar, botao, botaoIcone, com, criar, icone, emitir, erro, estreita, novoId, ouvir, plural, preferencias, servidor, suave} from "./base.js";
import {L, acrescentar, assinar, editavel, mudarFicha, mudou, pagina, paragrafo, resolver, semId, sincronizar, textoBloco, trocar} from "./livro.js";
import {alinhar, comTipo, compondo, deslocamento, escolher, faixa, indice, papel, ponto, selecao} from "./pagina.js";
import {ver} from "./abas.js";
import {antesDeAceitar} from "./versoes.js";

const TROCA = {apagar: "Apagar o parágrafo", titulo: "Virar título", subtitulo: "Virar subtítulo", paragrafo: "Virar parágrafo comum",
               citacao: "Virar citação", centralizar: "Centralizar", juntar_com_proximo: "Juntar com o próximo parágrafo"};
const CAMPO = {title: "Título do livro", creator: "Autoria", language: "Idioma", publisher: "Editora", description: "Descrição"};
const ESTILO = {negrito: "Negrito", italico: "Itálico", sublinhado: "Sublinhado"};
export const nomeDaCamada = id => id === "chat" ? "Chat" : servidor.camadas.find(c => c.id === id)?.nome || id;
const ICONE = {ortografia: "spellcheck", sintaxe: "account_tree", semantica: "psychology", fatos: "fact_check", consistencia: "rule", repeticoes: "repeat", chat: "chat"};
export const iconeDaCamada = id => icone(ICONE[id] || "comment");
export const temTroca = n => n.tipo !== "nota";

/* ---------- receber ---------- */

// Foto do livro quando um pedido sai: as respostas chegam com números de página e bloco daquele momento.
export const fotografarLugares = () => ({arquivos: L.livro.paginas.map(p => p.arquivo), desde: L.mudancas.length});
export function situar({pagina: n, ...x}, foto) {
  if (n !== undefined) x.arquivo = foto.arquivos[n];
  for (const m of L.mudancas.slice(foto.desde)) if (x.bloco != null && m.arquivo === x.arquivo) x.bloco = M.mover(x.bloco, m);
  return x;
}
const chaveUnica = n => {
  const b = n.arquivo && pagina(n.arquivo)?.blocos[n.bloco], t = b ? textoBloco(b) : "";
  return [n.modulo, n.arquivo, n.trecho, n.novo, t.slice(Math.max(0, n.inicio - 24), n.inicio + (n.trecho?.length || 0) + 24)].join("|");
};
const conhecidas = () => new Set(L.dicionario.map(p => p.toLocaleLowerCase("pt-BR")));
function dispensada(n, dicionario) {
  const baixa = t => (t || "").toLocaleLowerCase("pt-BR");
  if (n.modulo === "chat") return false;
  return dicionario.has(baixa(n.trecho)) || dicionario.has(baixa(n.chave))
    || L.ignoradas.some(i => i.modulo === n.modulo && (i.tudo ? i.chave === n.chave : i.chave === chaveUnica(n)));
}
const mesma = (a, b) => a.modulo === b.modulo && a.arquivo === b.arquivo && a.bloco === b.bloco && a.tipo === b.tipo && a.trecho === b.trecho
  && a.inicio === b.inicio && a.novo === b.novo && a.trecho !== undefined;

export function receberNotas(lista, foto, extra = {}) {
  // Devolve as notas que ficaram em aberto. As repetidas só ganham a marca da rodada nova.
  const dicionario = conhecidas(), ficaram = [];
  for (const bruta of lista) {
    const n = {...situar(bruta, foto), id: novoId(), ...extra};
    if (n.outros) n.outros = n.outros.map(o => situar(o, foto)).filter(o => pagina(o.arquivo));
    if (n.bloco === null || (n.arquivo && !pagina(n.arquivo)) || dispensada(n, dicionario)) continue;
    const igual = L.notas.find(x => mesma(x, n));
    if (igual) { Object.assign(igual, {rodada: n.rodada ?? igual.rodada}); ficaram.push(igual); }
    else { L.notas = [...L.notas, n]; ficaram.push(n); }
  }
  return ficaram;
}

export function achar(n) {
  // Onde o trecho está agora: {bloco, inicio}, ou null se o texto já mudou.
  const p = pagina(n.arquivo);
  if (!p || !n.trecho) return null;
  for (const i of [n.bloco, n.bloco + 1, n.bloco - 1]) {
    const b = p.blocos[i], onde = editavel(b) ? M.localizar(textoBloco(b), n.trecho, i === n.bloco ? n.inicio : 0) : -1;
    if (onde >= 0) return {bloco: i, inicio: onde};
    if (p.blocos[n.bloco]?.composto) break;
  }
  return null;
}
export function reancorar() {
  // Depois de voltar para outra versão, os blocos podem estar longe de onde estavam.
  L.notas = L.notas.map(n => {
    const p = pagina(n.arquivo);
    if (!p || !n.trecho || achar(n)) return n;
    const lugares = p.blocos.map((b, i) => editavel(b) && textoBloco(b).includes(n.trecho) ? i : -1).filter(i => i >= 0);
    return lugares.length === 1 ? {...n, bloco: lugares[0]} : n;
  });
}
const valida = n => n.trecho !== undefined ? !!achar(n) : n.arquivo ? !!pagina(n.arquivo)?.blocos[n.bloco ?? 0] : true;
const ordem = (a, b) => (a.bloco ?? 1e9) - (b.bloco ?? 1e9) || (a.inicio ?? 0) - (b.inicio ?? 0);
// Notas cujo trecho o autor já mudou por conta própria ficam escondidas; voltam se ele desfizer.
export const abertas = (arquivo) => L.notas.filter(n => (arquivo === undefined || (n.arquivo ?? null) === arquivo) && valida(n))
  .map(n => [n, L.livro.paginas.findIndex(p => p.arquivo === n.arquivo)]).sort((a, b) => a[1] - b[1] || ordem(a[0], b[0])).map(x => x[0]);

/* ---------- aceitar, ignorar ---------- */

function aplicar(n, grupo) {
  if (n.tipo === "ficha") return mudarFicha(n.campo, n.valor, grupo);
  const p = pagina(n.arquivo), b = p?.blocos[n.bloco], opcoes = {grupo};
  if (n.tipo === "texto" || n.tipo === "formatar") {
    const a = achar(n);
    if (!a) return null;
    const alvo = p.blocos[a.bloco];
    if (n.tipo === "texto") return trocar(n.arquivo, a.bloco, 1, [{...alvo, corridas: M.aplicarDiferencas(alvo.corridas, a.inicio, n.trecho, n.novo)}], opcoes);
    if (alvo.composto) return null;
    const marca = {negrito: "b", italico: "i", sublinhado: "u"}[n.estilo];
    return trocar(n.arquivo, a.bloco, 1, [{...alvo, corridas: M.marcar(alvo.corridas, a.inicio, a.inicio + n.trecho.length, marca, true)}], opcoes);
  }
  if (!b || b.composto) return null;
  if (n.tipo === "inserir") {
    const base = editavel(b) && b.tipo === "texto" && (b.marca === "p" || b.marca === "li") ? {...b, atributos: semId(b.atributos)} : paragrafo([]);
    return trocar(n.arquivo, n.bloco, 1, [b, ...n.textos.map(t => ({...base, corridas: [{t, m: []}]}))], opcoes);
  }
  if (!editavel(b)) return null;
  const seguinte = p.blocos[n.bloco + 1];
  switch (n.acao) {
    case "apagar": return p.blocos.length > 1 ? trocar(n.arquivo, n.bloco, 1, [], opcoes) : null;
    case "juntar_com_proximo": return editavel(seguinte) && !seguinte.composto
      ? trocar(n.arquivo, n.bloco, 2, [{...b, corridas: M.juntar(b.corridas, [{t: " ", m: []}], seguinte.corridas)}], opcoes) : null;
    case "centralizar": return trocar(n.arquivo, n.bloco, 1, [alinhar(b, "center")], opcoes);
    default: return trocar(n.arquivo, n.bloco, 1, [comTipo(b, {titulo: "h1", subtitulo: "h2", paragrafo: "p", citacao: "blockquote"}[n.acao])], opcoes);
  }
}
export const juntarBlocos = (arquivo, bloco) => aplicar({tipo: "bloco", acao: "juntar_com_proximo", arquivo, bloco});
export const trocarTexto = (x, novo, grupo) => aplicar({...x, tipo: "texto", novo}, grupo);

function decidir(n, como) {
  // O chat lembra o que o autor fez com cada proposta.
  const fala = n.conversa && L.conversa.find(f => f.id === n.conversa);
  if (fala) fala.decididas = {...fala.decididas, [n.id]: como};
}
// Aceitar uma sugestão não desfaz o "já revisado" do capítulo.
function manterRevisado(arquivo, fazer) {
  const p = arquivo && pagina(arquivo), antes = p && assinar(p), op = fazer();
  const r = p && L.revisoes[arquivo];
  if (op && r) {
    const agora = assinar(p);
    L.revisoes = {...L.revisoes, [arquivo]: Object.fromEntries(Object.entries(r).map(([camada, como]) =>
      [camada, Object.fromEntries(Object.entries(como).map(([k, v]) => [k, v === antes ? agora : v]))]))};
  }
  return op;
}

export async function aceitar(lista) {
  sincronizar();
  lista = lista.filter(temTroca);
  if (!lista.length || L.ocupado) return 0;
  const grupo = lista.length > 1 ? "r" + Date.now() : undefined;
  antesDeAceitar(lista.length);
  let feitas = 0;
  for (const {id} of lista) {
    // As trocas anteriores podem ter mudado a posição desta: vale a que está em L.notas.
    const n = L.notas.find(x => x.id === id);
    if (!n) continue;
    const op = n.tipo === "capitulo"
      ? await acrescentar({tipo: "capitulo_novo", depois_de: n.arquivo, titulo: n.titulo, paragrafos: n.textos}, {grupo})
      : manterRevisado(n.arquivo, () => aplicar(n, grupo));
    if (!op) continue;
    // O servidor refaz a lista de operações com cópias: a nota se prende à que ficou.
    resolver(L.operacoes.at(-1), n);
    decidir(n, "aceita");
    feitas++;
  }
  L.rodada.aceitas += feitas;
  mudou();
  const perdidas = lista.length - feitas;
  if (perdidas) erro(`${plural(perdidas, "sugestão não foi aplicada", "sugestões não foram aplicadas")}, porque o texto já tinha mudado.`);
  return feitas;
}

function dispensar(notas, regra) {
  const antes = {notas: L.notas, ignoradas: L.ignoradas, dicionario: L.dicionario}, ids = new Set(notas.map(n => n.id));
  regra();
  L.notas = L.notas.filter(n => !ids.has(n.id));
  notas.forEach(n => decidir(n, "recusada"));
  mudou();
  return () => { Object.assign(L, antes); mudou(); };
}
export const ignorar = notas => dispensar(notas, () => {
  L.ignoradas = [...L.ignoradas, ...notas.filter(n => n.modulo !== "chat" && n.trecho !== undefined)
    .map(n => ({modulo: n.modulo, texto: `${n.categoria}: “${n.trecho.slice(0, 60)}”`, chave: chaveUnica(n)}))];
});
export const iguaisNoLivro = n => n.chave ? L.notas.filter(x => x.modulo === n.modulo && x.chave === n.chave) : [n];
export function ignorarTudo(n) {
  const todas = iguaisNoLivro(n);
  const voltar = dispensar(todas, () => { L.ignoradas = [...L.ignoradas, {tudo: true, modulo: n.modulo, texto: `${n.categoria}: “${n.chave}”`, chave: n.chave}]; });
  avisar(`“${n.chave}” não aparece mais em ${nomeDaCamada(n.modulo)}.`, ["Desfazer", voltar]);
}
export function porNoDicionario(palavra) {
  const baixa = palavra.trim().toLocaleLowerCase("pt-BR");
  if (!baixa || conhecidas().has(baixa)) return;
  const iguais = L.notas.filter(n => n.modulo !== "chat" && [n.trecho, n.chave].some(t => t?.toLocaleLowerCase("pt-BR") === baixa));
  const voltar = dispensar(iguais, () => { L.dicionario = [...L.dicionario, palavra.trim()].sort((a, b) => a.localeCompare(b, "pt-BR")); });
  avisar(`“${palavra.trim()}” está no dicionário deste livro.`, ["Desfazer", voltar]);
}

/* ---------- mostrar uma nota ---------- */

export function descrever(n) {
  const p = criar("p", "troca");
  if (n.tipo === "texto") {
    let i = 0;
    for (const d of M.diferencas(n.trecho, n.novo)) {
      p.append(n.trecho.slice(i, d.inicio));
      if (d.fim > d.inicio) p.append(criar("del", "", n.trecho.slice(d.inicio, d.fim)));
      if (d.novo) p.append(criar("ins", "", d.novo));
      i = d.fim;
    }
    p.append(n.trecho.slice(i));
  } else if (n.tipo === "nota") p.append(`“${n.trecho.length > 140 ? n.trecho.slice(0, 140) + "…" : n.trecho}”`);
  else if (n.tipo === "formatar") p.append(`${ESTILO[n.estilo]} em `, criar("ins", "", n.trecho));
  else if (n.tipo === "inserir") p.append("Inserir ", criar("ins", "", n.textos.join(" ¶ ")));
  else if (n.tipo === "ficha") p.append(`${CAMPO[n.campo]}: `, criar("ins", "", n.valor));
  else if (n.tipo === "capitulo") p.append("Capítulo novo ", criar("ins", "", n.titulo), n.textos.length ? ` com ${plural(n.textos.length, "parágrafo", "parágrafos")}` : "");
  else p.append(TROCA[n.acao]);
  return p;
}
export function etiqueta(n) {
  const e = com(criar("span", "etiqueta"), iconeDaCamada(n.modulo), nomeDaCamada(n.modulo));
  e.dataset.modulo = n.modulo;
  return e;
}
export function botoes(n, depois = () => {}) {
  const e = criar("div", "escolha"), iguais = iguaisNoLivro(n).length;
  // A lista de notas só é refeita quando o clique termina. A próxima nota abre depois disso.
  const fazer = f => async () => { await f(); setTimeout(depois); };
  if (temTroca(n)) e.append(botao("Aceitar sugestão", fazer(() => aceitar([n])), "botao escuro", "check"));
  e.append(botao("Ignorar", fazer(() => ignorar([n])), "discreto", "close"));
  if (n.modulo !== "chat" && n.chave) {
    e.append(botao(`Ignorar em todo o livro${iguais > 1 ? ` (${iguais})` : ""}`, fazer(() => ignorarTudo(n)), "discreto", "remove_done"));
    const termo = n.modulo === "repeticoes" ? n.chave : n.trecho;
    if (["ortografia", "consistencia", "repeticoes"].includes(n.modulo) && /^[\p{L}\p{N}][\p{L}\p{N} .'’-]*$/u.test(termo) && termo.split(" ").length < 4)
      e.append(botao("Está certo, pôr no dicionário", fazer(() => porNoDicionario(termo)), "discreto", "dictionary"));
  }
  return e;
}
export function verNota(n) {
  const a = achar(n);
  mostrarLugar(n.arquivo ?? null, a ? a.bloco : n.bloco, a?.inicio, a ? a.inicio + n.trecho.length : undefined);
  if (n.arquivo) abrirBalao(n);
}
export function mostrarLugar(arquivo, bloco, inicio, fim) {
  if (arquivo !== L.atual) escolher(arquivo);
  ver("pagina");
  const el = arquivo !== null && papel.children[bloco];
  if (!el) return;
  el.scrollIntoView({block: "center", behavior: suave()});
  if (fim > inicio && !estreita()) getSelection().setBaseAndExtent(...ponto(el, inicio), ...ponto(el, fim));
  el.classList.remove("piscar");
  void el.offsetWidth;
  el.classList.add("piscar");
  setTimeout(() => el.classList.remove("piscar"), 1100);
}

/* ---------- marcas na página ---------- */

const realces = new Map();
function realcar(nome, r) {
  if (!r || !window.Highlight) return;
  if (!realces.has(nome)) { realces.set(nome, new Highlight()); CSS.highlights.set(nome, realces.get(nome)); }
  realces.get(nome).add(r);
}
let naPagina = [];  // [{n, a}] do capítulo aberto, em ordem

export function marcar() {
  if (compondo || !L.livro) return;
  const mostrar = preferencias.marcas && !!pagina()?.blocos.length;
  naPagina = pagina() ? abertas(L.atual).filter(n => n.tipo !== "capitulo").map(n => ({n, a: achar(n) || {bloco: n.bloco, inicio: 0}})) : [];
  naPagina.sort((x, y) => x.a.bloco - y.a.bloco || x.a.inicio - y.a.inicio);
  realces.forEach(r => r.clear());
  const filhos = [...papel.children], porBloco = new Map();
  if (mostrar) for (const x of naPagina) porBloco.set(x.a.bloco, [...(porBloco.get(x.a.bloco) || []), x]);
  const avisos = new Set(pagina() ? L.livro.ocorrencias.filter(o => !o.corrigido && o.arquivo === L.atual).map(o => o.bloco) : []);

  filhos.forEach((el, i) => {
    if (!pagina()) return;
    el.classList.toggle("conferir", avisos.has(i));
    const daqui = porBloco.get(i) || [];
    porFantasmas(el, daqui);
    const inteiro = daqui.find(x => x.n.tipo === "bloco" || x.n.tipo === "inserir")?.n;
    el.classList.toggle("sai", inteiro?.acao === "apagar");
    const extra = inteiro?.tipo === "inserir" ? inteiro.textos.join("\n") : inteiro && inteiro.acao !== "apagar" ? TROCA[inteiro.acao] : "";
    if (extra) { el.dataset.entra = extra; el.dataset.jeito = inteiro.tipo; } else delete el.dataset.entra;
  });
  // Depois dos fantasmas, que podem partir os nós de texto.
  for (const [bloco, lista] of porBloco) {
    for (const {n, a} of lista) {
      if (!n.trecho) continue;
      if (n.tipo !== "texto") { realcar(`${n.tipo === "nota" ? "n" : "f"}-${n.modulo}`, faixa(bloco, a.inicio, a.inicio + n.trecho.length)); continue; }
      const trocas = M.diferencas(n.trecho, n.novo);
      for (const d of trocas) realcar(`t-${n.modulo}`, faixa(bloco, a.inicio + d.inicio, a.inicio + d.fim));
    }
  }
  $("legenda").hidden = !mostrar || !naPagina.length;
  if (balao && !naPagina.some(x => x.n.id === balao)) balao = null;
  emCartoes = cabemCartoes();
  $("mesa").classList.toggle("com-notas", emCartoes);
  $("margem").className = emCartoes ? "margem cartoes" : "margem";
  if (emCartoes) porCartoes();
  else { prontos.clear(); porMarcadores(porBloco); }
  desenharBalao();
}

function porFantasmas(el, lista) {
  // O texto proposto entra em elementos vazios e não editáveis: aparece na tela e não faz parte do texto.
  const quer = [];
  let livreEm = -1;
  for (const {n, a} of lista) {
    if (n.tipo !== "texto" || a.inicio < livreEm) continue;
    livreEm = a.inicio + n.trecho.length;
    for (const d of M.diferencas(n.trecho, n.novo)) if (d.novo) quer.push({onde: a.inicio + d.fim, novo: d.novo, n});
  }
  const tem = [...el.querySelectorAll("[data-fantasma]")];
  const igual = tem.length === quer.length && tem.every((f, i) => f.dataset.fantasma === quer[i].novo && f.dataset.nota === quer[i].n.id
    && deslocamento(el, f, 0) === quer[i].onde);
  if (igual) return;
  tem.forEach(f => f.remove());
  for (const q of quer.reverse()) {
    const f = criar("span", "fantasma"), r = new Range();
    Object.assign(f.dataset, {fantasma: q.novo, nota: q.n.id, modulo: q.n.modulo});
    f.contentEditable = "false";
    r.setStart(...ponto(el, q.onde));
    r.insertNode(f);
  }
}

function porMarcadores(porBloco) {
  $("margem").replaceChildren(...[...porBloco].map(([bloco, lista]) => {
    const el = papel.children[bloco], b = botao("", () => abrirBalao(lista[0].n), "marcador");
    if (!el) return "";
    b.append(iconeDaCamada(lista[0].n.modulo), lista.length > 1 ? String(lista.length) : "");
    b.style.top = el.offsetTop + "px";
    b.dataset.modulo = lista[0].n.modulo;
    b.setAttribute("aria-label", `${plural(lista.length, "nota", "notas")} neste parágrafo, ${nomeDaCamada(lista[0].n.modulo)}`);
    return b;
  }));
}
const tamanhos = new ResizeObserver(() => { if (L.livro) requestAnimationFrame(() => emitir("marcas")); });
for (const el of [papel, $("mesa")]) tamanhos.observe(el);

/* ---------- cartões ao lado da folha ---------- */

// Com espaço na tela, cada nota vira um cartão na altura do trecho dela. Sem espaço, ficam os marcadores e o balão.
const CARTAO = 272, VAO = 16, MAXIMO = 80;
const prontos = new Map();  // id da nota: {assinatura, el}
let emCartoes = false, balao = null;  // balao é o id da nota aberta
const cabemCartoes = () => !estreita() && preferencias.marcas && naPagina.length > 0
  && $("mesa").clientWidth >= 38 * preferencias.letra + CARTAO + 3 * VAO;

function porCartoes() {
  const ativo = naPagina.findIndex(x => x.n.id === balao), de = Math.max(0, Math.min(ativo - MAXIMO / 2, naPagina.length - MAXIMO));
  const lista = naPagina.slice(de, de + MAXIMO), els = lista.map((x, k) => {
    const i = de + k, {n} = x, aberto = i === ativo;
    const assinatura = JSON.stringify([nomeDaCamada(n.modulo), n, aberto && [i, naPagina.length, iguaisNoLivro(n).length]]), velho = prontos.get(n.id);
    if (velho?.assinatura === assinatura) return velho.el;
    const el = aberto ? com(criar("section", "nota-lado aberta"), conteudo(i)) : cartaoFechado(n);
    el.dataset.modulo = n.modulo;
    el.dataset.id = n.id;
    prontos.set(n.id, {assinatura, el});
    return el;
  });
  const ids = new Set(lista.map(x => x.n.id));
  for (const id of prontos.keys()) if (!ids.has(id)) prontos.delete(id);
  const m = $("margem"), resto = naPagina.length - de - lista.length;
  if (resto) els.push(botao(`Mais ${plural(resto, "nota", "notas")} neste capítulo`, () => irPara(naPagina[de + MAXIMO]), "nota-lado resto"));
  if (els.length !== m.children.length || els.some((e, i) => e !== m.children[i])) {
    const foco = m.contains(document.activeElement);
    m.replaceChildren(...els);
    if (foco) m.querySelector(".aberta button")?.focus({preventScroll: true});
  }
  // Mede tudo antes de mover.
  const folha = $("folha").getBoundingClientRect().top, alto = els.map(e => e.offsetHeight + 8), quer = lista.map(x => Math.max(0, lugar(x).top - folha - 8)), topo = [];
  let fim = 0;
  els.forEach((_, i) => { topo[i] = Math.max(quer[i] ?? 0, fim); fim = topo[i] + alto[i]; });
  const k = ativo - de;
  if (ativo >= 0 && topo[k] > quer[k]) {
    // A nota aberta fica na altura do trecho. As de cima sobem e as de baixo se ajeitam.
    topo[k] = quer[k];
    for (let i = k - 1; i >= 0; i--) topo[i] = Math.min(topo[i], topo[i + 1] - alto[i]);
    for (let i = k + 1; i < els.length; i++) topo[i] = Math.max(quer[i] ?? 0, topo[i - 1] + alto[i - 1]);
  }
  els.forEach((e, i) => { e.style.top = topo[i] + "px"; });
}
function cartaoFechado(n) {
  const c = criar("section", "nota-lado"), acoes = criar("div", "rapidas");
  if (temTroca(n)) acoes.append(botaoIcone("check", "Aceitar sugestão", () => aceitar([n]), "icone sim"));
  acoes.append(botaoIcone("close", "Ignorar", () => ignorar([n]), "icone nao"));
  const abrir = botao(n.categoria, () => irPara(naPagina.find(x => x.n.id === n.id)), "abrir");
  return com(c, com(criar("div", "quem"), com(criar("div"), etiqueta(n), abrir), acoes), temTroca(n) && descrever(n), criar("p", "motivo", n.motivo));
}

/* ---------- a nota aberta ---------- */

export function fecharBalao() {
  const tinha = balao;
  balao = null;
  $("balao").hidden = true;
  realces.get("aberta")?.clear();
  if (tinha && emCartoes) porCartoes();
}
export function abrirBalao(n) {
  balao = n.id;
  if (emCartoes) porCartoes();
  desenharBalao();
}
function desenharBalao() {
  const i = naPagina.findIndex(x => x.n.id === balao), b = $("balao");
  if (i < 0) { b.hidden = true; realces.get("aberta")?.clear(); return; }
  b.hidden = emCartoes;
  if (!emCartoes) {
    b.dataset.modulo = naPagina[i].n.modulo;
    b.replaceChildren(...conteudo(i));
  }
  posicionarBalao();
}
function conteudo(i) {
  const {n} = naPagina[i], ir = d => () => { const x = naPagina[(i + d + naPagina.length) % naPagina.length]; irPara(x); };
  const topo = com(criar("div", "linha"), etiqueta(n));
  if (naPagina.length > 1) {
    topo.append(com(criar("span", "passar-notas"), botaoIcone("chevron_left", "Nota anterior", ir(-1)), criar("span", "", `${i + 1} de ${naPagina.length}`),
      botaoIcone("chevron_right", "Próxima nota", ir(1))));
  }
  topo.append(botaoIcone("close", "Fechar nota", fecharBalao, "icone fechar"));
  return [topo, criar("h3", "", n.categoria), temTroca(n) ? descrever(n) : "", criar("p", "motivo", n.motivo), ...ligados(n), botoes(n, () => seguir(i))];
}
export function ligados(n) {
  if (!n.outros?.length) return [];
  const l = criar("ul", "ligados");
  for (const o of n.outros.slice(0, 5)) l.append(com(criar("li"), botao(`${pagina(o.arquivo).titulo}: “${o.trecho}”`, () => mostrarLugar(o.arquivo, o.bloco, o.inicio, o.inicio + o.trecho.length))));
  if (n.outros.length > 5) l.append(criar("li", "", `e mais ${n.outros.length - 5}`));
  return [criar("p", "motivo", "Também aparece em:"), l];
}
function irPara(x) {
  abrirBalao(x.n);
  const el = papel.children[x.a.bloco], r = el?.getBoundingClientRect(), m = $("mesa").getBoundingClientRect();
  if (r && (r.top < m.top + 20 || r.bottom > m.bottom - (estreita() ? 260 : 200))) el.scrollIntoView({block: "center", behavior: suave()});
}
function seguir(i) {
  // Depois de decidir uma nota, abre a seguinte do capítulo.
  if (naPagina.length) return irPara(naPagina[Math.min(i, naPagina.length - 1)]);
  fecharBalao();
  const ps = L.livro.paginas, n = ps.findIndex(p => p.arquivo === L.atual), resto = [...ps.slice(n + 1), ...ps.slice(0, n)].find(p => abertas(p.arquivo).length);
  avisar("Este capítulo não tem mais notas.", resto && [`Ir para “${resto.titulo}”`, () => { escolher(resto.arquivo); if (naPagina[0]) irPara(naPagina[0]); }]);
}
// Onde a nota está na tela: o trecho dela ou, sem trecho, o parágrafo.
const faixaDe = x => x.n.trecho ? faixa(x.a.bloco, x.a.inicio, x.a.inicio + x.n.trecho.length) : null;
const lugar = x => (faixaDe(x) || papel.children[x.a.bloco] || papel).getBoundingClientRect();
function posicionarBalao() {
  const x = naPagina.find(y => y.n.id === balao), b = $("balao");
  if (!x) return;
  realces.get("aberta")?.clear();
  realcar("aberta", faixaDe(x));
  if (emCartoes) return;
  if (estreita()) { b.style.top = b.style.left = ""; return; }
  const folha = $("folha").getBoundingClientRect(), alvo = lugar(x);
  b.style.top = alvo.bottom - folha.top + 10 + "px";
  b.style.left = Math.max(0, Math.min(folha.width - b.offsetWidth, alvo.left - folha.left - 20)) + "px";
}
papel.addEventListener("click", e => {
  const f = e.target.closest("[data-fantasma]");
  if (f) { const x = naPagina.find(y => y.n.id === f.dataset.nota); if (x) abrirBalao(x.n); return; }
  const s = selecao();
  if (!s?.vazia || !preferencias.marcas) return;
  const alvo = naPagina.find(({n, a}) => n.trecho && a.bloco === s.a.b && s.a.o >= a.inicio && s.a.o <= a.inicio + n.trecho.length);
  if (alvo) abrirBalao(alvo.n);
  else fecharBalao();
});
addEventListener("keydown", e => { if (e.key === "Escape" && balao && !document.querySelector("dialog[open]")) fecharBalao(); });

ouvir("digitando", fecharBalao);
ouvir("fechou", fecharBalao);
ouvir("capitulo", outro => { if (outro) fecharBalao(); marcar(); });
for (const e of ["marcas", "mudou", "livro", "servidor"]) ouvir(e, marcar);
