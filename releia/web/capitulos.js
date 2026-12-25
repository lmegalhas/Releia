// A pilha de capítulos ao lado da página.
import {$, botao, com, criar, erro, ouvir, paraBase64, pegarArquivo, perguntar, plural} from "./base.js";
import {L, acrescentar, pagina, palavras} from "./livro.js";
import {escolher, por} from "./pagina.js";
import {abertas} from "./notas.js";
import {ver} from "./abas.js";

export function desenharCapa(el, capa, titulo) {
  if (!capa) return el.replaceChildren(criar("span", "", titulo));
  const img = criar("img");
  img.src = capa;
  img.alt = `Capa de ${titulo}`;
  el.replaceChildren(img);
}
function desenhar() {
  if (!L.livro) return;
  const ps = L.livro.paginas, conta = ps.map(palavras), maior = Math.max(1, ...conta), porArquivo = new Map();
  for (const n of abertas()) porArquivo.set(n.arquivo, (porArquivo.get(n.arquivo) || 0) + 1);
  for (const o of L.livro.ocorrencias) if (!o.corrigido) porArquivo.set(o.arquivo, (porArquivo.get(o.arquivo) || 0) + 1);
  $("titulo").textContent = L.livro.ficha.title;
  document.title = `${L.livro.ficha.title} · Releia`;
  desenharCapa($("capa"), L.livro.capa, L.livro.ficha.title);
  $("ficha").setAttribute("aria-current", L.atual === null);
  $("pilha").replaceChildren(...ps.map((p, n) => {
    const notas = porArquivo.get(p.arquivo) || 0, li = criar("li"), b = botao(p.titulo, () => { escolher(p.arquivo); ver("pagina"); }, "tomo");
    b.style.setProperty("--l", `${66 + 30 * Math.sqrt(conta[n] / maior)}%`);
    if (notas) {
      const m = criar("span", "tem", notas > 99 ? "99+" : notas);
      m.setAttribute("aria-label", plural(notas, "nota", "notas"));
      b.append(m);
    }
    li.append(b);
    if (p.arquivo === L.atual) {
      b.setAttribute("aria-current", "true");
      const subir = botao("Subir", () => mover(n, -1)), descer = botao("Descer", () => mover(n, 1)), fora = botao("Apagar", () => apagar(p));
      subir.disabled = n === 0;
      descer.disabled = n === ps.length - 1;
      fora.disabled = ps.length < 2;
      li.append(com(criar("div", "mexer"), subir, descer, fora));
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
