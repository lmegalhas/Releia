// A barra de menus e os menus que abrem de um botão. Os itens de formatação são os próprios botões da barra
// de ferramentas: o nome, o atalho e o estado vêm de lá.

import {$, com, criar, icone, janela, ouvir, plural, servidor} from "./base.js";
import {L, editavel, pagina, palavras, textoBloco} from "./livro.js";
import {atalhos, por, selecao} from "./pagina.js";
import {abrirPainel, mostrar, visivel} from "./abas.js";
import {etiqueta} from "./notas.js";
import {abrirPasta} from "./computador.js";

const caixa = $("menu"), barra = $("menus");
let dono = null, guardada = null;

export function fecharMenu(devolver) {
  if (!dono) return;
  const d = dono;
  dono = null;
  d.setAttribute("aria-expanded", "false");
  caixa.hidePopover();
  if (devolver) d.focus();
}
// itens: {nome, fazer, icone, tecla, marcado, desligado}; null é uma linha divisória.
export function abrirMenu(de, itens, {teclado = false} = {}) {
  fecharMenu();
  dono = de;
  guardada = selecao();
  de.setAttribute("aria-expanded", "true");
  caixa.setAttribute("aria-label", de.textContent || de.getAttribute("aria-label"));
  caixa.replaceChildren(...itens.map(x => {
    if (!x) return criar("hr");
    const b = criar("button");
    b.type = "button";
    b.tabIndex = -1;
    b.disabled = !!x.desligado;
    b.setAttribute("role", x.marcado === undefined ? "menuitem" : "menuitemcheckbox");
    if (x.marcado !== undefined) b.setAttribute("aria-checked", x.marcado);
    b.onclick = () => {
      fecharMenu();
      // Pelo teclado, o foco saiu do texto: a seleção volta antes de agir sobre ela.
      if (guardada && !selecao()) por(guardada.a.b, guardada.a.o, guardada.z.b, guardada.z.o);
      x.fazer();
    };
    return com(b, com(criar("span", "sinal-menu"), x.icone && icone(x.icone)), criar("span", "", x.nome), x.tecla && criar("kbd", "", x.tecla), x.marcado && icone("check"));
  }));
  caixa.showPopover();
  const r = de.getBoundingClientRect();
  caixa.style.left = Math.max(8, Math.min(innerWidth - caixa.offsetWidth - 8, r.left)) + "px";
  caixa.style.top = Math.max(8, Math.min(r.bottom + 2, innerHeight - caixa.offsetHeight - 8)) + "px";
  if (teclado) caixa.querySelector("button:not(:disabled)")?.focus();
}
// Clicar num menu não pode tirar a seleção do texto.
for (const x of [caixa, barra]) x.addEventListener("mousedown", e => e.preventDefault());
addEventListener("pointerdown", e => { if (dono && !caixa.contains(e.target) && !dono.contains(e.target) && !barra.contains(e.target)) fecharMenu(); }, true);
addEventListener("resize", () => fecharMenu());
addEventListener("keydown", e => {
  if (!dono) return;
  const itens = [...caixa.querySelectorAll("button:not(:disabled)")], i = itens.indexOf(document.activeElement);
  if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); return fecharMenu(caixa.contains(document.activeElement)); }
  if (e.key === "ArrowDown" || e.key === "ArrowUp") {
    e.preventDefault();
    e.stopPropagation();
    const d = e.key === "ArrowDown" ? 1 : -1;
    return itens.at(i < 0 ? (d > 0 ? 0 : -1) : (i + d) % itens.length)?.focus();
  }
  if ((e.key === "ArrowLeft" || e.key === "ArrowRight") && barra.contains(dono)) {
    e.preventDefault();
    e.stopPropagation();
    const todos = [...barra.children], n = todos.indexOf(dono) + (e.key === "ArrowRight" ? 1 : -1);
    return abrirDaBarra(todos.at(n % todos.length), true);
  }
  if (e.key === "Tab") return fecharMenu();
  if (e.key.length === 1 && !caixa.contains(document.activeElement)) fecharMenu();
}, true);

/* ---------- a barra ---------- */

const mac = /mac/i.test(navigator.platform), tecla = t => mac ? t.replace("Ctrl+", "⌘") : t;
if (mac) for (const b of $("ferramentas").querySelectorAll("[title]")) b.title = tecla(b.title);
const clicar = id => () => $(id).click();
const LETRAS = {b: "format_bold", i: "format_italic", u: "format_underlined"};
const TIPOS = {p: "format_paragraph", h1: "format_h1", h2: "format_h2", h3: "format_h3", blockquote: "format_quote"};
function ferramenta(qual, {nome, marca = false} = {}) {
  const b = $("ferramentas").querySelector(qual), [, texto, atalho] = b.title.match(/^(.*?)(?: \((.*)\))?$/);
  return {nome: nome || texto, tecla: atalho, desligado: b.disabled, fazer: () => b.click(),
    icone: b.querySelector("use")?.getAttribute("href").split("#")[1] || LETRAS[b.dataset.m], ...(marca && {marcado: b.getAttribute("aria-pressed") === "true"})};
}
function tipoDeParagrafo() {
  const s = $("tipo");
  return [...s.options].filter(o => !o.hidden).map(o => ({nome: o.text, icone: TIPOS[o.value], marcado: !s.disabled && s.value === o.value, desligado: s.disabled,
    fazer() { s.value = o.value; s.dispatchEvent(new Event("change")); }}));
}
const MENUS = {
  Arquivo: () => [
    {nome: "Voltar para os seus livros", icone: "library_books", fazer: clicar("voltar")}, null,
    {nome: "Ficha do livro", icone: "description", fazer: clicar("ficha")}, {nome: "Trocar a capa", icone: "image", fazer: clicar("capa")}, null,
    {nome: "Versões do livro", icone: "history", fazer: clicar("versoes")}, {nome: "Abrir a pasta dos livros", icone: "folder_open", fazer: () => abrirPasta("livros")}, {nome: "Salvar agora", icone: "save", tecla: tecla("Ctrl+S"), fazer: atalhos.s}, null,
    {nome: "Publicar em EPUB, PDF ou Word", icone: "publish", fazer: clicar("publicar")}],
  Editar: () => [ferramenta("[data-f=desfazer]"), ferramenta("[data-f=refazer]"), null,
    {nome: "Buscar e substituir", icone: "search", tecla: tecla("Ctrl+F"), fazer() { abrirPainel("busca"); $("procurado").select(); }}],
  Ver: () => [ferramenta("[data-f=marcas]", {nome: "Sugestões na página", marca: true}), null,
    {nome: "Capítulos", icone: "toc", marcado: !!visivel("lateral"), fazer: () => mostrar("lateral", !visivel("lateral"))},
    {nome: "Painel da direita", icone: "dock_to_left", marcado: !!visivel("painel"), fazer: () => mostrar("painel", !visivel("painel"))},
    ferramenta("[data-f=foco]", {marca: true}), null,
    ferramenta("[data-f=maior]"), ferramenta("[data-f=menor]")],
  Inserir: () => [ferramenta("[data-f=imagem]", {nome: "Imagem"}), ferramenta("[data-f=link]"), ferramenta("[data-f=separador]"), null,
    {nome: "Novo capítulo", icone: "add", fazer: clicar("capitulo-novo")}],
  Formatar: () => [...["b", "i", "u", "s", "sup", "sub"].map(m => ferramenta(`[data-m=${m}]`, {marca: true})), null, ...tipoDeParagrafo(), null,
    ...["left", "center", "right", "justify"].map(a => ferramenta(`[data-a=${a}]`)), null, ferramenta("[data-l=ul]"), ferramenta("[data-l=ol]"), null, ferramenta("[data-f=limpar]")],
  Ferramentas: () => [
    {nome: "Revisar sem IA", icone: "spellcheck", fazer() { abrirPainel("revisao"); $("sem-ia").click(); }},
    {nome: "Revisar com IA", icone: "neurology", fazer() { abrirPainel("revisao"); $("com-ia").click(); }},
    {nome: "Chat com a IA", icone: "chat", fazer() { abrirPainel("chat"); $("pedido").focus(); }}, null,
    {nome: "Bíblia do livro", icone: "menu_book", fazer: () => abrirPainel("biblia")},
    {nome: "Contagem de palavras", icone: "calculate", fazer: contagem}, null,
    {nome: "Ajustes", icone: "settings", fazer: () => document.querySelector("#editor [data-ajustes]").click()}],
  Ajuda: () => [{nome: "Como ler as sugestões", icone: "comment", fazer: sugestoes}, {nome: "Atalhos do teclado", icone: "keyboard", fazer: teclas}],
};
function abrirDaBarra(b, teclado) {
  if (teclado) b.focus();
  abrirMenu(b, MENUS[b.textContent](), {teclado});
}
barra.append(...Object.keys(MENUS).map((nome, i) => {
  const b = criar("button", "", nome);
  b.type = "button";
  b.tabIndex = i ? -1 : 0;
  b.setAttribute("role", "menuitem");
  b.setAttribute("aria-haspopup", "menu");
  b.setAttribute("aria-expanded", "false");
  b.onclick = e => dono === b ? fecharMenu() : abrirDaBarra(b, e.detail === 0);
  // Com um menu aberto, passar o mouse troca de menu.
  b.onpointerenter = e => { if (e.pointerType === "mouse" && dono && dono !== b && barra.contains(dono)) abrirDaBarra(b); };
  b.onkeydown = e => {
    if (dono) return;
    const d = {ArrowRight: 1, ArrowLeft: -1}[e.key];
    if (d) barra.children[(i + d + barra.children.length) % barra.children.length].focus();
    else if (e.key === "ArrowDown") { e.preventDefault(); abrirDaBarra(b, true); }
  };
  return b;
}));
ouvir("fechou", () => fecharMenu());

/* ---------- janelas curtas ---------- */

const letras = p => p.blocos.filter(editavel).reduce((s, b) => s + textoBloco(b).length, 0);
const tabela = linhas => com(criar("dl", "tabela"), linhas.flatMap(([a, b]) => [criar("dt", "", a), criar("dd", "", b)]));
function contagem() {
  const ps = L.livro.paginas, soma = f => ps.reduce((s, p) => s + f(p), 0).toLocaleString("pt-BR"), p = pagina();
  janela("Contagem de palavras", () => [tabela([
    ...(p ? [["Palavras neste capítulo", palavras(p).toLocaleString("pt-BR")], ["Letras neste capítulo", letras(p).toLocaleString("pt-BR")]] : []),
    ["Palavras no livro", soma(palavras)], ["Letras no livro", soma(letras)], ["Capítulos", plural(ps.length, "página do livro", "páginas do livro")]])]);
}
function teclas() {
  janela("Atalhos do teclado", () => [tabela([["Desfazer", "Ctrl+Z"], ["Refazer", "Ctrl+Y"], ["Negrito", "Ctrl+B"], ["Itálico", "Ctrl+I"], ["Sublinhado", "Ctrl+U"], ["Link", "Ctrl+K"],
    ["Buscar e substituir", "Ctrl+F"], ["Salvar agora", "Ctrl+S"], ["Fechar a sugestão aberta", "Esc"]].map(([a, b]) => [a, tecla(b)]))]);
}
function sugestoes() {
  janela("Como ler as sugestões", () => [
    com(criar("p"), "O texto preto é seu. O que está ", criar("del", "", "riscado"), " sairia, e o que está em ", criar("ins", "", "verde"), " entraria. Nada disso faz parte do livro até você aceitar."),
    criar("p", "", "Cada camada da revisão tem uma cor:"),
    com(criar("ul", "cores"), servidor.camadas.map(c => {
      const li = com(criar("li"), etiqueta({modulo: c.id}), criar("span", "motivo", c.descricao));
      return li;
    }))]);
}
