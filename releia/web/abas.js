// O que está à vista: os painéis da direita, os capítulos da esquerda e, no celular, qual área está na frente.
import {$, emitir, estreita, preferencias, preferir} from "./base.js";
import {L, sincronizar} from "./livro.js";

const ABAS = {revisao: "Revisão", chat: "Chat com a IA", biblia: "Bíblia do livro", busca: "Buscar e substituir"};
const NOMES = Object.keys(ABAS), aba = nome => document.querySelector(`[data-aba=${nome}]`);

export function trocarAba(nome) {
  if (!ABAS[nome]) nome = NOMES[0];
  L.aba = nome;
  $("painel-titulo").textContent = ABAS[nome];
  for (const n of NOMES) {
    aba(n).setAttribute("aria-selected", n === nome);
    aba(n).tabIndex = n === nome ? 0 : -1;
    $(n).hidden = n !== nome;
  }
  if (L.livro) emitir("aba", nome);
}

const colunas = () => {
  for (const parte of ["painel", "lateral"]) $("editor").classList.toggle("sem-" + parte, !preferencias[parte]);
  $("abrir-lateral").hidden = preferencias.lateral;
};
export const visivel = parte => preferencias[parte] && !$("editor").classList.contains("foco");
export function mostrar(parte, sim) {
  preferir(parte, sim);
  if (sim) sairDoFoco();
  colunas();
  if (L.livro) emitir("marcas");
}
export function sairDoFoco() {
  $("editor").classList.remove("foco");
  document.querySelector("[data-f=foco]").setAttribute("aria-pressed", "false");
}
// Traz uma área para a frente: no celular ela ocupa a tela, no computador a coluna dela abre.
export function ver(vista) {
  $("editor").dataset.vista = vista;
  for (const b of document.querySelectorAll(".vistas button")) b.setAttribute("aria-current", b.dataset.vista === vista);
  if (vista !== "pagina" && !estreita() && !visivel(vista)) mostrar(vista, true);
}
export function abrirPainel(nome) { trocarAba(nome); ver("painel"); }

for (const nome of NOMES) {
  aba(nome).onclick = () => {
    // Clicar no painel que já está aberto fecha.
    if (!estreita() && nome === L.aba && visivel("painel")) return mostrar("painel", false);
    abrirPainel(nome);
  };
  aba(nome).onkeydown = e => {
    const d = {ArrowLeft: -1, ArrowUp: -1, ArrowRight: 1, ArrowDown: 1}[e.key];
    if (!d) return;
    e.preventDefault();
    trocarAba(NOMES[(NOMES.indexOf(L.aba) + d + NOMES.length) % NOMES.length]);
    aba(L.aba).focus();
  };
}
$("fechar-painel").onclick = () => estreita() ? ver("pagina") : mostrar("painel", false);
$("fechar-lateral").onclick = () => estreita() ? ver("pagina") : mostrar("lateral", false);
$("abrir-lateral").onclick = () => mostrar("lateral", true);
for (const b of document.querySelectorAll(".vistas button")) b.onclick = () => { sincronizar(); ver(b.dataset.vista); };
colunas();
