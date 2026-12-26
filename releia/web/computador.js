// O que a tela pede ao computador: salvar arquivos, abrir pastas e links, dar nome à janela e fechar o programa.

import {avisar, emitir, erro, formulario, mandar, pedir} from "./base.js";

// Abre o "Salvar como" do sistema. Devolve o caminho, ou null se a pessoa desistiu.
export async function salvarArquivo(blob, nome) {
  const {caminho} = await (await pedir("/api/computador/salvar", {method: "POST", body: formulario({arquivo: [blob, nome]})})).json();
  if (caminho) avisar(`Salvo em ${caminho}`, ["Abrir a pasta", () => abrirPasta("salvo")]);
  return caminho;
}
const tentar = p => p.catch(e => erro(e.message));
export const abrirPasta = qual => tentar(mandar(`/api/computador/pasta/${qual}`, {}));
export const pastaDosLivros = async () => (await (await pedir("/api/computador")).json()).pasta;
// Páginas da internet abrem no navegador da pessoa, nunca dentro do programa.
export const abrirLink = url => tentar(mandar("/api/computador/link", {url}));
addEventListener("click", e => {
  const a = e.target.closest?.("a[target=_blank]");
  if (a) { e.preventDefault(); abrirLink(a.href); }
});

// O menu do botão direito serve para copiar, colar e ver a ortografia. Fora do texto, ele só teria opções de página da internet.
addEventListener("contextmenu", e => {
  if (!e.target.closest?.("[contenteditable], input, textarea") && getSelection().isCollapsed) e.preventDefault();
});

export function titulo(texto) {
  document.title = texto;
  mandar("/api/computador/titulo", {titulo: texto}).catch(() => {});
}

// O livro em que a pessoa deu dois cliques, se houver.
export async function livroPedido() {
  const r = await pedir("/api/computador/pedido");
  return r.status === 204 ? null : new File([await r.blob()], decodeURIComponent(r.headers.get("X-Releia-Nome")));
}
// agora: false avisa a janela de que a pessoa ainda está decidindo.
export const fecharPrograma = agora => mandar("/api/computador/fechar", {agora});
new EventSource("/api/computador/avisos").onmessage = e => emitir("janela-" + e.data);
