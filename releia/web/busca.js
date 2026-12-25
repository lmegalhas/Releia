// Buscar e substituir no livro inteiro.
import {$, botao, criar, ouvir, plural} from "./base.js";
import {L, editavel, mudou, pagina, sincronizar, textoBloco} from "./livro.js";
import {mostrarLugar, trocarTexto} from "./notas.js";
import {faixa} from "./pagina.js";

let achados = [];
function buscar() {
  if (!L.livro || $("busca").hidden) return realcar();
  const q = $("procurado").value;
  achados = [];
  if (q.trim()) {
    const p = q.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    const r = new RegExp($("inteira").checked ? `(?<![\\p{L}\\p{N}_])${p}(?![\\p{L}\\p{N}_])` : p, $("maiusculas").checked ? "gu" : "giu");
    for (const pg of L.livro.paginas) pg.blocos.forEach((b, bloco) => {
      if (editavel(b)) for (const m of textoBloco(b).matchAll(r)) achados.push({arquivo: pg.arquivo, bloco, inicio: m.index, trecho: m[0]});
    });
  }
  $("achados").textContent = q.trim() ? plural(achados.length, "resultado", "resultados") : "";
  $("trocar-todos").disabled = !achados.length;
  let ultimo;
  $("resultados").replaceChildren(...achados.slice(0, 200).flatMap(x => {
    const t = textoBloco(pagina(x.arquivo).blocos[x.bloco]), f = x.inicio + x.trecho.length;
    const b = botao("", () => mostrarLugar(x.arquivo, x.bloco, x.inicio, f), "resultado");
    b.append((x.inicio > 40 ? "…" : "") + t.slice(Math.max(0, x.inicio - 40), x.inicio), criar("mark", "", x.trecho), t.slice(f, f + 60) + (t.length > f + 60 ? "…" : ""));
    const novo = x.arquivo !== ultimo;
    ultimo = x.arquivo;
    return novo ? [criar("h3", "", pagina(x.arquivo).titulo), b] : [b];
  }), ...(achados.length > 200 ? [criar("p", "motivo", `e mais ${achados.length - 200}`)] : []));
  realcar();
}
function realcar() {
  if (!window.Highlight) return;
  const aqui = $("busca").hidden || !L.livro ? [] : achados.filter(x => x.arquivo === L.atual);
  CSS.highlights.set("busca", new Highlight(...aqui.map(x => faixa(x.bloco, x.inicio, x.inicio + x.trecho.length)).filter(Boolean)));
}
for (const i of ["procurado", "maiusculas", "inteira"]) $(i).addEventListener("input", () => { sincronizar(); buscar(); });
$("buscar").onsubmit = e => e.preventDefault();
$("trocar-todos").onclick = () => {
  sincronizar();
  buscar();
  const novo = $("troca").value, grupo = "b" + Date.now();
  let n = 0;
  // De trás para a frente, para uma troca não mudar a posição da outra.
  for (const x of [...achados].reverse()) if (trocarTexto(x, novo, grupo)) n++;
  mudou();
  $("achados").textContent = `${plural(n, "troca feita", "trocas feitas")}.`;
};
for (const e of ["mudou", "livro", "aba"]) ouvir(e, buscar);
ouvir("marcas", realcar);
ouvir("capitulo", realcar);
ouvir("fechou", () => { achados = []; $("procurado").value = $("troca").value = ""; });
