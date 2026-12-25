// A página: desenha os blocos, cuida do cursor e transforma o que se digita em operações.

import * as M from "./modelo.js";
import {$, botao, com, criar, erro, limpar, ouvir, emitir, paraBase64, pegarArquivo, perguntar, preferencias, preferir, rotular, suave} from "./base.js";
import {L, abrirEspaco, acrescentar, aoSincronizar, desfazer, editavel, guardarJa, mudarFicha, mudou, pagina, paragrafo, refazer, semId,
        sincronizar, textoBloco, trocar} from "./livro.js";

export const papel = $("papel");
const mesa = $("mesa");

/* ---------- desenhar ---------- */

// Só estas viram tags na tela; as outras são guardadas em data-m e voltam intactas.
const TELA = new Set("a b strong i em u ins s strike del sup sub small code kbd samp mark".split(" "));

function desenharBloco(b) {
  const el = criar(b.tipo === "imagem" || b.tipo === "separador" ? "div" : b.tipo === "codigo" ? "pre"
    : /^h[1-6]$/.test(b.marca) ? b.marca : "p");
  if (b.tipo === "imagem") return blocoImagem(el, b);
  if (b.tipo === "separador") {
    el.className = "separador fixo";
    el.contentEditable = "false";
    return com(el, criar("b", "", "***"), com(criar("div", "acoes"), botao("Tirar separador", () => tirarBloco(el), "discreto", "delete")));
  }
  if (b.tipo === "codigo") { el.contentEditable = "false"; el.textContent = textoBloco(b); return el; }
  if (b.recipiente === "blockquote") el.classList.add("citacao");
  if (b.marca === "li") el.classList.add("item", b.recipiente || "ul");
  el.style.textAlign = alinhamento(b);
  preencher(el, b.corridas);
  return el;
}

function preencher(el, corridas) {
  el.textContent = "";
  const abertos = [];
  for (const c of corridas) {
    let n = 0;
    while (n < abertos.length && n < c.m.length && JSON.stringify(abertos[n].marca) === JSON.stringify(c.m[n])) n++;
    abertos.length = n;
    for (const marca of c.m.slice(n)) {
      const novo = criar(TELA.has(marca.e) ? marca.e : "span");
      novo.dataset.m = JSON.stringify(marca);
      if (marca.e === "a" && marca.a.href) novo.title = marca.a.href;
      (abertos.at(-1)?.el || el).append(novo);
      abertos.push({marca, el: novo});
    }
    const pai = abertos.at(-1)?.el || el;
    if (c.t !== undefined) pai.append(c.t);
    else if (c.br) { const br = criar("br"); br.dataset.br = "1"; pai.append(br); }
    else {
      const x = new DOMParser().parseFromString(c.x, "application/xml").documentElement;
      const a = criar(x.localName === "img" ? "img" : "span", x.localName === "img" ? "dentro" : "atomo");
      a.dataset.x = c.x;
      a.contentEditable = "false";
      if (x.localName === "img") {
        a.alt = x.getAttribute("alt") || "";
        const src = decodeURIComponent(new URL(x.getAttribute("src") || "", "http://x/" + L.atual).pathname.slice(1));
        L.zip.imagem(src).then(u => { if (u) a.src = u; });
      }
      pai.append(a);
    }
  }
  // O navegador precisa de uma quebra no fim para mostrar a última linha vazia.
  if (!corridas.length || corridas.at(-1).br) el.append(criar("br"));
  vazio(el, !corridas.length);
}
function vazio(el, sim) {
  el.classList.toggle("vazio", sim);
  if (sim) el.dataset.dica = /^H/.test(el.tagName) ? "Título" : papel.children.length < 4 ? "Escreva aqui" : "";
}

const lerImagem = fazer => pegarArquivo("image/png,image/jpeg,image/gif", async a => fazer(paraBase64(new Uint8Array(await a.arrayBuffer()))));
const pedirDescricao = (valor, confirmar) => perguntar("Descrição da imagem", [
  {nome: "alt", rotulo: "O que ela mostra, para quem não pode ver", valor}], confirmar);

function tirarBloco(el) {
  sincronizar();
  if (pagina().blocos.length < 2) return erro("O capítulo precisa ter pelo menos um parágrafo.");
  trocar(L.atual, indice(el), 1, []);
  mudou();
}
function blocoImagem(el, b) {
  el.className = "imagem fixo";
  el.contentEditable = "false";
  const falta = () => el.prepend(rotular(criar("p", "falta"), "broken_image", `Imagem não encontrada${b.alt ? `: ${b.alt}` : ""}`));
  const acoes = com(criar("div", "acoes"),
    botao("Trocar imagem", () => lerImagem(dados => acrescentar({tipo: "imagem", modo: "trocar", arquivo: L.atual, bloco: indice(el), dados})), "discreto", "image"),
    botao(b.alt ? "Descrição" : "Pôr descrição", async () => {
      const r = await pedirDescricao(b.alt, "Salvar");
      if (r) acrescentar({tipo: "imagem", modo: "alt", arquivo: L.atual, bloco: indice(el), alt: r.alt});
    }, "discreto", "subject"),
    botao("Tirar", () => tirarBloco(el), "discreto", "delete"));
  el.append(acoes);
  if (!b.src) falta();
  else L.zip.imagem(b.src).then(u => {
    if (!u) return falta();
    const img = criar("img");
    img.src = u;
    img.alt = b.alt;
    el.prepend(img);
  });
  return el;
}

export function desenharPagina() {
  sujo = null;
  const p = pagina();
  papel.contentEditable = String(!!p?.blocos.length);
  papel.lang = L.livro.ficha.language;
  $("anterior").disabled = !p;
  $("proximo").disabled = L.livro.paginas.at(-1)?.arquivo === L.atual;
  if (!p) desenharFicha();
  else if (p.blocos.length) papel.replaceChildren(...p.blocos.map(desenharBloco));
  else papel.replaceChildren(criar("p", "", p.legivel ? "Esta página não tem texto." : "Não consegui abrir esta página sem perder texto. Ela continua no livro como estava."));
}
// Uma edição redesenha só os blocos que mudaram.
ouvir("emenda", (arquivo, n, k, novos, naTela) => {
  if (naTela || arquivo !== L.atual) return;
  if (sujo && [...papel.children].indexOf(sujo.el) >= n) sujo = null;
  for (let i = 0; i < k; i++) papel.children[n]?.remove();
  const antes = papel.children[n] || null;
  for (const b of novos) papel.insertBefore(desenharBloco(b), antes);
});
ouvir("livro", desenharPagina);
ouvir("ocupado", sim => { papel.inert = $("ferramentas").inert = sim; });
ouvir("onde", o => {
  const alvo = o.tipo === "ficha" ? null : o.arquivo ?? L.atual;
  if (alvo !== L.atual || alvo === null) { L.atual = alvo; desenharPagina(); }
  if (alvo && o.bloco != null) papel.children[Math.min(o.bloco, papel.children.length - 1)]?.scrollIntoView({block: "nearest", behavior: suave()});
});

function desenharFicha() {
  const f = com(criar("div", "ficha"), criar("h1", "", "Ficha do livro"));
  for (const [campo, nome, sinal] of [["title", "Título", "title"], ["creator", "Autoria", "person"], ["language", "Idioma", "translate"], ["publisher", "Editora", "import_contacts"], ["description", "Descrição", "subject"]]) {
    const i = criar(campo === "description" ? "textarea" : "input");
    i.value = L.livro.ficha[campo] || "";
    if (campo === "description") i.rows = 5;
    if (campo === "creator" && L.livro.varios_autores) i.disabled = true;
    i.onchange = () => {
      const v = limpar(i.value);
      if ((!v && (campo === "title" || campo === "language")) || (campo === "language" && !/^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*$/.test(v))) {
        i.value = L.livro.ficha[campo];
        return erro(campo === "language" ? "Escreva o idioma como código, por exemplo pt-BR ou en." : "O livro precisa de um título.");
      }
      if (mudarFicha(campo, v)) mudou();
    };
    f.append(com(rotular(criar("label"), sinal, nome), i));
  }
  papel.replaceChildren(f);
}

export function escolher(arquivo) {
  sincronizar();
  const outro = arquivo !== L.atual;
  L.atual = arquivo;
  if (outro) { desenharPagina(); mesa.scrollTop = 0; }
  emitir("capitulo", outro);
}

/* ---------- posição do cursor ---------- */

// As sugestões aparecem na página dentro de elementos vazios (data-fantasma), que não contam como texto.
export const indice = el => [...papel.children].indexOf(el);
const conta = no => no.nodeType === 3 ? no.data.length : no.dataset?.x || no.dataset?.br ? 1
  : [...no.childNodes].reduce((s, f) => s + conta(f), 0);

export function deslocamento(el, no, pos) {
  let total = 0, achou = false;
  (function andar(x) {
    if (achou) return;
    if (x === no) {
      total += x.nodeType === 3 ? pos : [...x.childNodes].slice(0, pos).reduce((s, f) => s + conta(f), 0);
      achou = true;
    } else if (x.nodeType === 3 || x.dataset?.x || x.dataset?.br) total += conta(x);
    else x.childNodes.forEach(andar);
  })(el);
  return total;
}
export function ponto(el, alvo) {
  let resto = alvo, achado = null;
  (function andar(x) {
    if (achado) return;
    if (x.nodeType === 3) {
      if (resto <= x.data.length) achado = [x, resto];
      else resto -= x.data.length;
    } else if (x.dataset?.x || x.dataset?.br) {
      const i = [...x.parentNode.childNodes].indexOf(x);
      if (resto === 0) achado = [x.parentNode, i];
      else resto--;
    } else x.childNodes.forEach(andar);
  })(el);
  return achado || [el, resto > 0 || el.querySelector("[data-br]") ? el.childNodes.length - (el.lastChild?.nodeName === "BR" && !el.lastChild.dataset.br ? 1 : 0) : 0];
}
export function faixa(bloco, inicio, fim) {
  const el = papel.children[bloco], r = new Range();
  if (!el) return null;
  try { r.setStart(...ponto(el, inicio)); r.setEnd(...ponto(el, fim)); } catch { return null; }
  return r;
}
function filhoDoPapel(no) {
  while (no && no.parentNode !== papel) no = no.parentNode;
  return no;
}
export function selecao() {
  const s = getSelection();
  if (!s.rangeCount || !L.livro || !L.atual) return null;
  const r = s.getRangeAt(0);
  if (!papel.contains(r.startContainer) || !papel.contains(r.endContainer) || !papel.children.length) return null;
  const borda = (no, pos, fim) => {
    if (no === papel) {
      const el = papel.children[Math.max(0, Math.min(fim ? pos - 1 : pos, papel.children.length - 1))];
      return {b: indice(el), o: fim ? conta(el) : 0};
    }
    const el = filhoDoPapel(no);
    return {b: indice(el), o: deslocamento(el, no, pos)};
  };
  const a = borda(r.startContainer, r.startOffset, false), z = r.collapsed ? {...a} : borda(r.endContainer, r.endOffset, true);
  // Três cliques selecionam até o começo do parágrafo seguinte: fica só o que a pessoa vê marcado.
  if (z.b > a.b && z.o === 0 && !r.collapsed) { z.b--; z.o = conta(papel.children[z.b]); }
  return {a, z, vazia: a.b === z.b && a.o === z.o};
}
export function por(b, o, b2 = b, o2 = o) {
  const el = papel.children[b], el2 = papel.children[b2];
  if (!el || !el2) return;
  papel.focus({preventScroll: true});
  getSelection().setBaseAndExtent(...ponto(el, o), ...ponto(el2, o2));
  const r = getSelection().getRangeAt(0).getBoundingClientRect(), m = mesa.getBoundingClientRect();
  if (r.height && (r.top < m.top || r.bottom > m.bottom)) el2.scrollIntoView({block: "nearest"});
}

/* ---------- ler a página de volta ---------- */

function ler(el) {
  // Corridas como estão na tela, sem agrupar espaços: as posições batem com as do cursor.
  const saida = [];
  (function andar(no, marcas) {
    for (const f of no.childNodes) {
      if (f.nodeType === 3) saida.push({t: f.data, m: marcas});
      else if (f.nodeType !== 1) continue;
      else if (f.dataset.br) saida.push({br: true, m: marcas});
      else if (f.dataset.x) saida.push({x: f.dataset.x, m: marcas});
      else andar(f, f.dataset.m ? [...marcas, JSON.parse(f.dataset.m)] : marcas);
    }
  })(el, []);
  return M.juntar(saida);
}
let sujo = null, espera;
export let compondo = false;
aoSincronizar(() => {
  // Passa para o livro o que foi digitado e ainda está só na tela.
  clearTimeout(espera);
  if (sujo === null || !L.livro) return;
  const {arquivo, el} = sujo;
  sujo = null;
  const i = indice(el), b = pagina(arquivo)?.blocos[i];
  if (arquivo !== L.atual || !editavel(b)) return;
  if (trocar(arquivo, i, 1, [{...b, corridas: ler(el)}], {digitando: true, naTela: true})) mudou();
});

/* ---------- editar ---------- */

// Troca o trecho selecionado, que pode atravessar vários blocos, por estas corridas.
function trocarSelecao(s, meio, marcas, digitando) {
  const p = pagina(), {a, z} = s;
  const primeiro = p.blocos[a.b], ultimo = p.blocos[z.b];
  if (a.b !== z.b && p.blocos.slice(a.b, z.b + 1).some(b => b.composto)) {
    erro("Este trecho tem uma lista dentro da outra. Edite um item de cada vez.");
    return null;
  }
  if (!editavel(primeiro) || !editavel(ultimo)) {
    // A seleção começa ou termina numa imagem: apaga os blocos inteiros.
    const antes = editavel(primeiro) ? M.fatiar(ler(papel.children[a.b]), 0, a.o) : [];
    const depois = editavel(ultimo) ? M.fatiar(ler(papel.children[z.b]), z.o) : [];
    const base = editavel(primeiro) ? primeiro : editavel(ultimo) ? ultimo : null;
    const novo = {...(base || paragrafo([])), corridas: M.juntar(antes, typeof meio === "string" ? [{t: meio, m: []}] : meio, depois)};
    if (!base && a.b === z.b) return null;
    trocar(L.atual, a.b, z.b - a.b + 1, [novo]);
    return {b: a.b, o: M.total(antes)};
  }
  const ca = ler(papel.children[a.b]), cz = ler(papel.children[z.b]);
  const herdadas = marcas ?? M.fatiar(ca, a.o, a.o + 1)[0]?.m ?? M.marcasEm(ca, a.o);
  const novo = typeof meio === "string" ? (meio ? [{t: meio, m: herdadas}] : []) : meio;
  const corridas = M.juntar(M.fatiar(ca, 0, a.o), novo, M.fatiar(cz, z.o));
  sujo = null;
  trocar(L.atual, a.b, z.b - a.b + 1, [{...primeiro, corridas}], {digitando});
  return {b: a.b, o: a.o + M.total(novo), corridas};
}

function dividir(s) {
  sincronizar();
  if (!s.vazia) {
    const c = trocarSelecao(s, "");
    if (!c) return;
    s = {a: c, z: c, vazia: true};
  }
  const b = pagina().blocos[s.a.b];
  if (!editavel(b)) {
    trocar(L.atual, s.a.b, 1, [b, paragrafo([])]);
    mudou();
    return por(s.a.b + 1, 0);
  }
  if (b.composto || !(b.marca === "p" || b.marca === "li" || b.tipo === "titulo")) return;
  const cs = ler(papel.children[s.a.b]);
  if (!M.total(cs) && b.recipiente) {  // Enter num item vazio sai da lista
    trocar(L.atual, s.a.b, 1, [paragrafo([])]);
    mudou();
    return por(s.a.b, 0);
  }
  const antes = {...b, corridas: M.fatiar(cs, 0, s.a.o)}, resto = M.fatiar(cs, s.a.o);
  const depois = b.tipo === "titulo" && !M.total(resto) ? paragrafo([], paragrafoVizinho(s.a.b)) : {...b, atributos: semId(b.atributos), corridas: resto};
  trocar(L.atual, s.a.b, 1, [antes, depois]);
  mudou();
  por(s.a.b + 1, 0);
}
function paragrafoVizinho(n) {
  // Um parágrafo novo segue a classe dos outros do capítulo, para manter o visual do livro.
  const v = pagina().blocos.slice(n + 1).find(b => b.marca === "p" && !b.recipiente && b.atributos.class);
  return v ? {atributos: {class: v.atributos.class}} : {};
}

function apagarNaBorda(s, paraTras) {
  // Apagar no começo ou no fim de um bloco junta com o vizinho.
  sincronizar();
  const p = pagina(), n = s.a.b, b = p.blocos[n];
  if (paraTras && b.recipiente && !b.composto) {
    trocar(L.atual, n, 1, [{...b, tipo: "texto", marca: "p", recipiente: null}]);
    mudou();
    return por(n, 0);
  }
  const i = paraTras ? n - 1 : n, a = p.blocos[i], z = p.blocos[i + 1];
  if (!a || !z || a.composto || z.composto) return;
  if (!editavel(a) || !editavel(z)) {
    if (a.tipo === "codigo" || z.tipo === "codigo") return;
    const fixo = editavel(a) ? i + 1 : i;
    trocar(L.atual, fixo, 1, []);
    mudou();
    return por(fixo === n ? Math.min(n, p.blocos.length - 1) : fixo < n ? n - 1 : n, paraTras ? 0 : s.a.o);
  }
  if (["td", "th", "dt", "dd"].some(t => t === a.marca || t === z.marca)) return;
  const ca = a.corridas, o = M.total(ca);
  // Um parágrafo vazio some sem mudar o tipo do vizinho.
  const base = !o && M.total(z.corridas) ? z : a;
  trocar(L.atual, i, 2, [{...base, corridas: M.juntar(ca, z.corridas)}]);
  mudou();
  por(i, o);
}

function colar(s, texto) {
  const linhas = texto.replace(/\r\n?/g, "\n").split(/\n+/).map(l => l.replace(/[ \t\f]+/g, " ")).filter(l => l.trim());
  if (!linhas.length) return;
  sincronizar();
  if (linhas.length === 1) return inserir(s, linhas[0]);
  const c = s.vazia ? s.a : trocarSelecao(s, "");
  if (!c) return;
  const b = pagina().blocos[c.b];
  if (!editavel(b) || b.composto) return;
  const cs = ler(papel.children[c.b]), corpo = {...(b.tipo === "titulo" ? paragrafo([], paragrafoVizinho(c.b)) : b)};
  const novos = linhas.map((l, i) => ({
    ...(i ? {...corpo, atributos: semId(corpo.atributos)} : b),
    corridas: M.juntar(i ? [] : M.fatiar(cs, 0, c.o), [{t: l, m: i ? [] : M.marcasEm(cs, c.o)}], i === linhas.length - 1 ? M.fatiar(cs, c.o) : []),
  }));
  trocar(L.atual, c.b, 1, novos);
  mudou();
  por(c.b + novos.length - 1, linhas.at(-1).trimStart().length);
}

papel.addEventListener("beforeinput", e => {
  if (!papel.isContentEditable || e.target.closest?.(".ficha")) return;
  const s = selecao(), t = e.inputType;
  if (!s) return e.preventDefault();
  if (t === "historyUndo" || t === "historyRedo") { e.preventDefault(); return t === "historyUndo" ? desfazer() : refazer(); }
  if (t === "insertCompositionText" || t === "deleteCompositionText" || t === "insertFromComposition") return;
  if (t === "insertParagraph") { e.preventDefault(); return dividir(s); }
  if (t === "insertLineBreak") { e.preventDefault(); return inserir(s, [{br: true, m: []}]); }
  if (t === "insertFromPaste" || t === "insertFromDrop" || t === "insertFromYank") {
    e.preventDefault();
    return colar(s, e.dataTransfer?.getData("text/plain") || e.data || "");
  }
  const formato = {formatBold: "b", formatItalic: "i", formatUnderline: "u", formatStrikeThrough: "s", formatSuperscript: "sup", formatSubscript: "sub"}[t];
  if (formato) { e.preventDefault(); return formatar(formato); }
  if (t.startsWith("delete")) {
    if (!s.vazia) { e.preventDefault(); if (t !== "deleteByDrag") inserir(s, ""); return; }
    const el = papel.children[s.a.b], b = pagina().blocos[s.a.b], tras = !t.endsWith("Forward");
    if (!editavel(b) || (tras ? s.a.o === 0 : s.a.o === conta(el))) { e.preventDefault(); if (editavel(b)) apagarNaBorda(s, tras); return; }
    if (el.querySelector("[data-fantasma]")) {
      // Ao lado de uma sugestão, o navegador apagaria a sugestão em vez da letra.
      e.preventDefault();
      const unidade = /Word/.test(t) ? "word" : /Line/.test(t) ? "lineboundary" : "character";
      let alvo = s;
      for (let i = 0; i < 4 && alvo?.vazia; i++) { getSelection().modify("extend", tras ? "backward" : "forward", unidade); alvo = selecao(); }
      if (alvo && !alvo.vazia) inserir(alvo, "");
    }
    return;
  }
  if (t === "insertText") {
    if (!editavel(pagina().blocos[s.a.b]) && s.vazia) return e.preventDefault();
    if (!s.vazia || pendente) {
      e.preventDefault();
      inserir(s, e.data || "", pendente);
    }
    return;
  }
  if (t !== "insertReplacementText") e.preventDefault();
});
function inserir(s, meio, marcas) {
  sincronizar();
  const c = trocarSelecao(s, meio, marcas ?? undefined, typeof meio === "string" && !!meio);
  pendente = null;
  if (!c) return;
  // Na tela fica o que foi digitado, com o espaço do fim, que ainda não conta no livro.
  if (c.corridas && papel.children[c.b]) preencher(papel.children[c.b], c.corridas);
  mudou();
  por(c.b, c.o);
}
papel.addEventListener("compositionstart", () => {
  compondo = true;
  const s = selecao();
  if (s && s.a.b !== s.z.b) { sincronizar(); const c = trocarSelecao(s, ""); if (c) { mudou(); por(c.b, c.o); } }
});
papel.addEventListener("compositionend", () => { compondo = false; });
papel.addEventListener("input", e => {
  if (e.target.closest?.(".ficha")) return;
  const el = filhoDoPapel(getSelection().anchorNode), p = pagina();
  // Se o navegador mexeu na estrutura por conta própria, vale o que está no livro.
  if (!p || papel.children.length !== p.blocos.length || !el || el.nodeType !== 1) { desenharPagina(); return emitir("marcas"); }
  if (sujo && sujo.el !== el) sincronizar();
  sujo = {arquivo: L.atual, el};
  vazio(el, !conta(el));
  emitir("digitando");
  clearTimeout(espera);
  espera = setTimeout(sincronizar, 400);
});
papel.addEventListener("focusout", () => { if (!compondo) sincronizar(); });
papel.addEventListener("dragstart", e => e.preventDefault());
papel.addEventListener("copy", copiar);
papel.addEventListener("cut", e => { copiar(e); const s = selecao(); if (s && !s.vazia) inserir(s, ""); });
papel.addEventListener("click", e => { if (e.target.closest("a")) e.preventDefault(); });
function copiar(e) {
  const s = selecao();
  if (!s || s.vazia) return;
  e.preventDefault();
  e.clipboardData.setData("text/plain", textoSelecionado(s));
}
export function textoSelecionado(s) {
  const partes = [];
  for (let i = s.a.b; i <= s.z.b; i++) {
    if (pagina().blocos[i].corridas)
      partes.push(M.textoDe(M.fatiar(ler(papel.children[i]), i === s.a.b ? s.a.o : 0, i === s.z.b ? s.z.o : Infinity)).replaceAll(M.OBJETO, ""));
  }
  return partes.join("\n");
}

/* ---------- formatação ---------- */

let pendente = null;  // marcas que valem para a próxima letra digitada

function porBloco(s, fazer) {
  // Aplica a mudança a cada bloco selecionado, tudo num desfazer só, e devolve a seleção.
  sincronizar();
  const grupo = "f" + Date.now() + Math.random();
  for (let i = s.a.b; i <= s.z.b; i++) {
    const b = pagina().blocos[i];
    if (!editavel(b) || b.composto) continue;
    const novo = fazer(b, i === s.a.b ? s.a.o : 0, i === s.z.b ? s.z.o : M.total(b.corridas));
    if (novo) trocar(L.atual, i, 1, [novo], {grupo});
  }
  mudou();
  por(s.a.b, s.a.o, s.z.b, s.z.o);
}
export function formatar(tag) {
  const s = selecao();
  if (!s) return;
  sincronizar();
  if (s.vazia) {
    // Sem seleção, vale para o que for digitado a seguir.
    const m = pendente ?? M.marcasEm(ler(papel.children[s.a.b]), s.a.o), sem = m.filter(x => !M.familia(tag).includes(x.e));
    pendente = sem.length === m.length ? [...m, {e: tag, a: {}}] : sem;
    return atualizarBarra();
  }
  const ligar = !temTudo(s, tag);
  porBloco(s, (b, i, f) => ({...b, corridas: M.marcar(b.corridas, i, f, tag, ligar)}));
}
function temTudo(s, tag) {
  let algum = false;
  for (let i = s.a.b; i <= s.z.b; i++) {
    const b = pagina().blocos[i];
    if (!editavel(b)) continue;
    const a = i === s.a.b ? s.a.o : 0, f = i === s.z.b ? s.z.o : M.total(b.corridas);
    if (!M.textoDe(M.fatiar(b.corridas, a, f)).trim()) continue;
    if (!M.todasTem(b.corridas, a, f, tag)) return false;
    algum = true;
  }
  return algum;
}
const alinhamento = b => (b.atributos?.style || "").match(/(?:^|;)\s*text-align\s*:\s*([a-z]+)/i)?.[1] || "";
export function alinhar(b, valor) {
  const resto = (b.atributos.style || "").split(";").map(x => x.trim()).filter(x => x && !/^text-align\s*:/i.test(x));
  if (valor) resto.push(`text-align: ${valor}`);
  const {style, ...a} = b.atributos;
  return {...b, atributos: resto.length ? {...a, style: resto.join("; ")} : a};
}
export function comTipo(b, tipo) {
  if (!(b.marca === "p" || b.marca === "li" || b.tipo === "titulo")) return b;
  if (tipo === "blockquote") return {...b, tipo: "texto", marca: "p", recipiente: "blockquote"};
  if (tipo === "ul" || tipo === "ol") return {...b, tipo: "texto", marca: "li", recipiente: tipo};
  // Item de lista dentro de outra lista não sai de lá.
  if (b.marca === "li" && !b.recipiente) return b;
  return {...b, tipo: tipo === "p" ? "texto" : "titulo", marca: tipo, recipiente: null};
}

const barra = $("ferramentas"), f = nome => barra.querySelector(`[data-f=${nome}]`);
export function atualizarBarra() {
  if (!L.livro) return;
  const s = selecao(), b = s && pagina()?.blocos[s.a.b], pode = editavel(b) && !b.composto;
  f("desfazer").disabled = !L.operacoes.length;
  f("refazer").disabled = !L.desfeitas.length;
  for (const x of barra.querySelectorAll("[data-m]")) {
    x.disabled = !pode;
    x.setAttribute("aria-pressed", !!pode && (s.vazia
      ? (pendente ?? M.marcasEm(b.corridas, s.a.o)).some(m => M.familia(x.dataset.m).includes(m.e)) : temTudo(s, x.dataset.m)));
  }
  for (const x of barra.querySelectorAll("[data-a]")) { x.disabled = !pode; x.setAttribute("aria-pressed", !!pode && (alinhamento(b) || "left") === x.dataset.a); }
  for (const x of barra.querySelectorAll("[data-l]")) { x.disabled = !pode; x.setAttribute("aria-pressed", !!pode && b.recipiente === x.dataset.l); }
  for (const x of ["link", "limpar"]) f(x).disabled = !pode;
  for (const x of ["imagem", "separador"]) f(x).disabled = !pagina()?.blocos.length;
  f("marcas").setAttribute("aria-pressed", preferencias.marcas);
  $("tipo").disabled = !pode;
  $("tipo").value = !pode ? "p" : b.recipiente === "blockquote" ? "blockquote" : b.recipiente || !/^(p|h[123])$/.test(b.marca) ? "outro" : b.marca;
}
ouvir("mudou", atualizarBarra);
ouvir("livro", atualizarBarra);
ouvir("capitulo", atualizarBarra);

export const acoes = {
  desfazer, refazer,
  limpar() {
    const s = selecao();
    if (s) porBloco(s, (b, i, fim) => ({...b, corridas: s.vazia ? M.semMarcas(b.corridas, 0, Infinity) : M.semMarcas(b.corridas, i, fim)}));
  },
  async link() {
    const s = selecao();
    if (!s) return;
    sincronizar();
    const b = pagina().blocos[s.a.b];
    // Com o cursor dentro de um link, edita o link inteiro.
    let i = s.a.o, fim = s.a.b === s.z.b ? s.z.o : M.total(b.corridas);
    const link = M.marcasEm(b.corridas, i || 1).find(m => m.e === "a");
    if (s.vazia) {
      if (!link) return erro("Selecione o texto que vai virar link.");
      const dele = n => M.fatiar(b.corridas, n, n + 1)[0]?.m.some(m => m.e === "a" && m.a.href === link.a.href);
      while (i > 0 && dele(i - 1)) i--;
      while (dele(fim)) fim++;
    }
    const capitulos = L.livro.paginas.map(p => [M.relativo(L.atual, p.arquivo), p.titulo]), href = link?.a.href || "";
    const r = await perguntar("Link", [
      {nome: "url", rotulo: "Endereço na internet", valor: /^[a-z]+:/i.test(href) ? href : "", dica: "https://"},
      {nome: "capitulo", rotulo: "ou um capítulo do livro", opcoes: [["", "Nenhum"], ...capitulos], valor: href},
    ], "Aplicar", {outra: link && "Tirar link"});
    if (!r) return por(s.a.b, s.a.o, s.z.b, s.z.o);
    let url = r.outra ? "" : r.url.trim() || r.capitulo;
    if (!r.outra && r.url.trim() && !/^[a-z][a-z0-9+.-]*:/i.test(url)) url = "https://" + url;
    if (!r.outra && !url) return por(s.a.b, s.a.o, s.z.b, s.z.o);
    trocar(L.atual, s.a.b, 1, [{...b, corridas: M.marcar(b.corridas, i, fim, "a", !r.outra, {href: url})}]);
    mudou();
    por(s.a.b, i, s.a.b, fim);
  },
  imagem() {
    sincronizar();
    const n = selecao()?.a.b ?? pagina().blocos.length - 1, arquivo = L.atual;
    lerImagem(async dados => {
      const r = await pedirDescricao("", "Inserir");
      if (r) acrescentar({tipo: "imagem", modo: "inserir", arquivo, bloco: n, dados, alt: r.alt}, {depois: () => abrirEspaco(arquivo, n + 1)});
    });
  },
  separador() {
    sincronizar();
    const p = pagina(), n = selecao()?.a.b ?? p.blocos.length - 1;
    if (p.blocos[n].composto) return;
    trocar(L.atual, n, 1, [p.blocos[n], {tipo: "separador"}, ...(p.blocos[n + 1] ? [] : [paragrafo([])])]);
    mudou();
    por(n + 2, 0);
  },
  menor: () => zoom(-10), maior: () => zoom(10),
  foco() { f("foco").setAttribute("aria-pressed", $("editor").classList.toggle("foco")); emitir("marcas"); },
  marcas() { preferir("marcas", !preferencias.marcas); atualizarBarra(); emitir("marcas"); },
};
const CEM = 19;  // tamanho da letra, em pixels, com o zoom em 100%
function zoom(d) {
  const p = Math.min(160, Math.max(70, Math.round(preferencias.letra / CEM * 10) * 10 + d));
  preferir("letra", CEM * p / 100);
  $("zoom").textContent = p + "%";
  document.documentElement.style.setProperty("--letra", preferencias.letra + "px");
}
zoom(0);

for (const caixa of [barra, $("flutuante")]) {
  // Clicar num botão não pode tirar a seleção do texto.
  caixa.addEventListener("mousedown", e => { if (e.target.closest("button")) e.preventDefault(); });
  caixa.addEventListener("click", e => {
    const b = e.target.closest("button");
    if (!b || b.disabled) return;
    const {f: acao, m, a, l} = b.dataset;
    if (acao) return acoes[acao]();
    if (m) return formatar(m);
    const s = selecao();
    if (!s) return;
    if (a) porBloco(s, x => alinhar(x, a === "left" ? "" : a));
    else {
      const tirar = pagina().blocos[s.a.b].recipiente === l;
      porBloco(s, x => comTipo(x, tirar ? "p" : l));
    }
  });
}
let ultima = null;
$("tipo").addEventListener("mousedown", () => { ultima = selecao(); });
$("tipo").addEventListener("keydown", () => { ultima ||= selecao(); });
$("tipo").onchange = e => {
  const tipo = e.target.value, s = selecao() || ultima;
  ultima = null;
  if (s) porBloco(s, b => comTipo(b, tipo));
};

document.addEventListener("selectionchange", () => {
  if (!L.livro) return;
  const s = selecao(), fl = $("flutuante");
  if (s && document.activeElement === papel) atualizarBarra();
  if (!s || s.vazia || document.activeElement !== papel) { fl.hidden = true; return; }
  const r = getSelection().getRangeAt(0).getBoundingClientRect();
  fl.hidden = false;
  fl.style.left = Math.max(8, Math.min(innerWidth - fl.offsetWidth - 8, r.left + r.width / 2 - fl.offsetWidth / 2)) + "px";
  // No celular, o menu do próprio aparelho aparece em cima: o nosso vai embaixo.
  const cima = r.top - fl.offsetHeight - 8, baixo = r.bottom + 12;
  fl.style.top = (matchMedia("(hover: none)").matches || cima < 60 ? Math.min(baixo, innerHeight - 110) : cima) + "px";
});
papel.addEventListener("keydown", e => { if (/^(Arrow|Home|End|Page)/.test(e.key)) pendente = null; });
papel.addEventListener("pointerdown", () => { pendente = null; });
mesa.addEventListener("scroll", () => { $("flutuante").hidden = true; });

export const atalhos = {
  z: e => e.shiftKey ? refazer() : desfazer(), y: refazer, k: acoes.link,
  b: () => formatar("b"), i: () => formatar("i"), u: () => formatar("u"), s: () => { sincronizar(); guardarJa(); },
};
