// A coluna da esquerda: capa, ficha, capítulos e os subtítulos do capítulo aberto.
import {$, botao, botaoIcone, com, criar, erro, icone, limpar, ouvir, paraBase64, pegarArquivo, perguntar, plural} from "./base.js";
import {L, acrescentar, mudarFicha, mudou, pagina, palavras, textoBloco} from "./livro.js";
import {escolher, por} from "./pagina.js";
import {abertas, mostrarLugar} from "./notas.js";
import {ver} from "./abas.js";
import {titulo} from "./computador.js";
import {abrirMenu} from "./menus.js";

export function desenharCapa(el, capa, titulo) {
  if (!capa) return el.replaceChildren(criar("span", "", titulo));
  const img = criar("img");
  img.src = capa;
  img.alt = `Capa de ${titulo}`;
  el.replaceChildren(img);
}
function desenhar() {
  if (!L.livro) return;
  const ps = L.livro.paginas, conta = ps.map(palavras), porArquivo = new Map();
  for (const n of abertas()) porArquivo.set(n.arquivo, (porArquivo.get(n.arquivo) || 0) + 1);
  for (const o of L.livro.ocorrencias) if (!o.corrigido) porArquivo.set(o.arquivo, (porArquivo.get(o.arquivo) || 0) + 1);
  if (document.activeElement !== $("titulo")) $("titulo").value = L.livro.ficha.title;
  titulo(`${L.livro.ficha.title} · Releia`);
  desenharCapa($("capa"), L.livro.capa, L.livro.ficha.title);
  $("ficha").setAttribute("aria-current", L.atual === null);
  $("pilha").replaceChildren(...ps.map((p, n) => {
    const notas = porArquivo.get(p.arquivo) || 0, li = criar("li"), b = botao("", () => { escolher(p.arquivo); ver("pagina"); }, "tomo");
    com(b, icone("article"), criar("span", "", p.titulo));
    b.title = p.titulo;
    if (notas) {
      const m = criar("span", "tem", notas > 99 ? "99+" : notas);
      m.setAttribute("aria-label", plural(notas, "nota", "notas"));
      b.append(m);
    }
    const linha = com(criar("div", "capitulo"), b);
    li.append(linha);
    if (p.arquivo === L.atual) {
      b.setAttribute("aria-current", "true");
      const mais = botaoIcone("more_vert", `Opções de “${p.titulo}”`, e => abrirMenu(mais, [
        {nome: "Mover para cima", icone: "arrow_upward", desligado: n === 0, fazer: () => mover(n, -1)},
        {nome: "Mover para baixo", icone: "arrow_downward", desligado: n === ps.length - 1, fazer: () => mover(n, 1)}, null,
        {nome: "Apagar capítulo", icone: "delete", desligado: ps.length < 2, fazer: () => apagar(p)}], {teclado: e.detail === 0}), "icone mexer");
      mais.setAttribute("aria-haspopup", "menu");
      linha.append(mais);
      const partes = p.blocos.map((x, i) => ({x, i})).filter(({x, i}) => i && x.tipo === "titulo" && textoBloco(x).trim());
      if (partes.length) li.append(com(criar("ul", "partes"), partes.slice(0, 60).map(({x, i}) => com(criar("li"), botao(limpar(textoBloco(x)), () => mostrarLugar(p.arquivo, i), "")))));
    }
    return li;
  }));
  const total = conta.reduce((a, b) => a + b, 0), aqui = pagina() ? conta[ps.indexOf(pagina())] : null;
  $("contagem").textContent = (aqui != null ? `${plural(aqui, "palavra", "palavras")} aqui, ` : "") + `${total.toLocaleString("pt-BR")} no livro`;
}
$("capitulo-novo").onclick = async () => {
  const r = await perguntar("Novo capítulo", [{nome: "titulo", rotulo: "Título", valor: `Capítulo ${L.livro.paginas.length + 1}`, obrigatorio: true}], "Criar");
  if (!r) return;
  const antes = new Set(L.livro.paginas.map(p => p.arquivo));
  const op = await acrescentar({tipo: "capitulo_novo", depois_de: L.atual, titulo: r.titulo}, {depois: () => { L.atual = L.livro.paginas.find(p => !antes.has(p.arquivo)).arquivo; }});
  if (op) { ver("pagina"); $("mesa").scrollTop = 0; por(1, 0); }
};
function mover(n, d) {
  const ps = L.livro.paginas;
  acrescentar({tipo: "capitulo_mover", arquivo: ps[n].arquivo, depois_de: d < 0 ? ps[n - 2]?.arquivo ?? null : ps[n + 1].arquivo});
}
async function apagar(p) {
  if (!await perguntar("Apagar capítulo", [{texto: `“${p.titulo}” sai do livro. Dá para desfazer.`}], "Apagar")) return;
  const n = L.livro.paginas.indexOf(p);
  acrescentar({tipo: "capitulo_apagar", arquivo: p.arquivo}, {depois: () => { L.atual = L.livro.paginas[Math.min(n, L.livro.paginas.length - 1)]?.arquivo ?? null; }});
}
$("titulo").onchange = e => {
  const v = limpar(e.target.value);
  if (!v) { e.target.value = L.livro.ficha.title; return erro("O livro precisa de um título."); }
  e.target.value = v;
  if (mudarFicha("title", v)) mudou();
};
$("titulo").onkeydown = e => {
  if (e.key === "Escape") e.target.value = L.livro.ficha.title;
  if (e.key === "Enter" || e.key === "Escape") e.target.blur();
};
$("capa").onclick = () => pegarArquivo("image/png,image/jpeg,image/gif", async a => {
  try { await acrescentar({tipo: "capa", dados: paraBase64(new Uint8Array(await a.arrayBuffer()))}); } catch (e) { erro(e.message); }
});
$("ficha").onclick = () => { escolher(null); ver("pagina"); };
const passar = d => {
  const ps = L.livro.paginas, n = ps.findIndex(p => p.arquivo === L.atual) + d;
  escolher(n < 0 ? null : ps[n].arquivo);
};
$("anterior").onclick = () => passar(-1);
$("proximo").onclick = () => passar(1);
ouvir("capitulo", outro => { desenhar(); if (outro) $("pilha").querySelector("[aria-current]")?.scrollIntoView({block: "nearest"}); });
ouvir("ocupado", sim => { $("lateral").inert = sim; });
for (const e of ["mudou", "livro"]) ouvir(e, desenhar);
