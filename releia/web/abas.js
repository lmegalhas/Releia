// Abas do painel e, no celular, qual área está na frente.
import {$, emitir} from "./base.js";
import {L, sincronizar} from "./livro.js";

const ABAS = ["revisao", "chat", "biblia", "busca"];
export function trocarAba(nome) {
  if (!ABAS.includes(nome)) nome = ABAS[0];
  L.aba = nome;
  for (const n of ABAS) {
    const b = document.querySelector(`[data-aba=${n}]`);
    b.setAttribute("aria-selected", n === nome);
    b.tabIndex = n === nome ? 0 : -1;
    $(n).hidden = n !== nome;
  }
  if (L.livro) emitir("aba", nome);
}
for (const b of document.querySelectorAll("[data-aba]")) {
  b.onclick = () => trocarAba(b.dataset.aba);
  b.onkeydown = e => {
    const d = {ArrowLeft: ABAS.length - 1, ArrowRight: 1}[e.key];
    if (!d) return;
    trocarAba(ABAS[(ABAS.indexOf(L.aba) + d) % ABAS.length]);
    document.querySelector(`[data-aba=${L.aba}]`).focus();
  };
}
export function ver(vista) {
  $("editor").dataset.vista = vista;
  for (const b of document.querySelectorAll(".vistas button")) b.setAttribute("aria-current", b.dataset.vista === vista);
}
for (const b of document.querySelectorAll(".vistas button")) b.onclick = () => { sincronizar(); ver(b.dataset.vista); };
