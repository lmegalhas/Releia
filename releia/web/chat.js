// Conversa com a IA. Ela responde e propõe; as propostas aparecem na página e aqui, para o autor decidir.

import {$, avisoDeEnvio, botao, com, criar, dolares, emitir, mandar, modeloAtual, novoId, ouvir, plural, preferir, rotular, servidor} from "./base.js";
import {L, guardarLogo, mudou, paraIA, sincronizar} from "./livro.js";
import {abertas, aceitar, descrever, fotografarLugares, ignorar, receberNotas, verNota} from "./notas.js";
import {selecao, textoSelecionado, acoes} from "./pagina.js";
import {trocarAba, ver} from "./abas.js";
import {abrirAjustes} from "./ajustes.js";

// Manda um pedido e lê a resposta linha a linha. `quando` recebe cada tipo de evento, com a foto do livro.
export async function falarComIA(dados, sinal, quando) {
  sincronizar();
  const foto = fotografarLugares(), minha = L.sessao, n = foto.arquivos.indexOf(dados.arquivo);
  const {arquivo, ...resto} = dados;
  const r = await mandar("/api/agente", {
    titulo: L.livro.ficha.title, idioma: L.livro.ficha.language, paginas: paraIA(), dicionario: L.dicionario,
    pagina: n < 0 ? null : n, modelo: modeloAtual()?.id || "", ...resto,
  }, sinal);
  const leitor = r.body.pipeThrough(new TextDecoderStream()).getReader();
  let sobra = "", fim = null;
  for (;;) {
    const {done, value} = await leitor.read();
    if (minha !== L.sessao) { leitor.cancel(); throw new DOMException("", "AbortError"); }
    sobra += value || "";
    const linhas = sobra.split("\n");
    sobra = linhas.pop();
    for (const l of linhas) {
      const e = JSON.parse(l);
      if (e.custo) { L.gasto += e.custo; servidor.gasto = e.gasto || servidor.gasto; emitir("gasto"); }
      if (e.erro) throw new Error(e.erro);
      for (const k of ["passo", "notas", "biblia", "fontes"]) if (e[k]) quando[k]?.(e[k], foto);
      if (e.resposta) fim = e;
    }
    if (done) break;
  }
  if (!fim) throw new Error("A resposta da IA foi interrompida. Tente de novo.");
  return fim;
}

let trecho = null, ocupada = null;
export function soltarTrecho() { trecho = null; $("selecionado").hidden = true; }
acoes.perguntar = () => {
  const s = selecao();
  if (!s || s.vazia) return;
  sincronizar();
  trecho = {texto: textoSelecionado(s), de: s.a.b, ate: s.z.b};
  $("selecionado").replaceChildren(criar("span", "", `“${trecho.texto.length > 110 ? trecho.texto.slice(0, 110) + "…" : trecho.texto}”`), botao("Tirar", soltarTrecho, "discreto", "close"));
  $("selecionado").hidden = false;
  $("flutuante").hidden = true;
  trocarAba("chat");
  ver("painel");
  $("pedido").focus();
};

function mostrarGasto() {
  const {total, limite} = servidor.gasto;
  $("gasto").textContent = L.gasto ? `Este livro: cerca de ${dolares(L.gasto)}. Este mês: ${dolares(total)}${limite != null ? ` de ${dolares(limite)}` : ""}.`
    : servidor.ia ? avisoDeEnvio() : "";
}
ouvir("gasto", mostrarGasto);

const EXEMPLOS = [["person_search", "Os nomes dos personagens estão iguais no livro todo?"], ["swap_horiz", "Troque os hifens das falas por travessão neste capítulo"],
                  ["help", "Tem alguma parte confusa neste capítulo?"], ["edit", "Escreva uma descrição para o livro e coloque na ficha"]];
function boasVindas() {
  const b = com(criar("div", "boas-vindas"), criar("h2", "", "Converse sobre o livro"),
    criar("p", "", "Pergunte ou peça uma mudança. A IA lê o livro e propõe. Nada muda no texto até você aceitar."));
  if (!servidor.ia) return com(b, criar("p", "motivo", "A IA ainda não está ligada. A aba Revisão já funciona sem ela."), botao("Ligar a IA", abrirAjustes, "botao escuro", "key"));
  return com(b, com(criar("div", "atalhos"), EXEMPLOS.map(([nome, t]) => botao(t, () => conversar(t), "", nome))));
}

function desenharFala(f) {
  const p = criar("div", "fala " + (f.papel === "user" ? "minha" : ""));
  if (f.pensando) p.append(...(f.passos.length ? f.passos : ["Lendo"]).slice(-4).map(x => criar("span", "passo", x + "…")));
  else p.textContent = f.mostra || f.texto;
  const vivas = abertas().filter(n => n.conversa === f.id), feitas = Object.values(f.decididas || {});
  if (!vivas.length && !feitas.length) return [p];
  const caixa = criar("div", "propostas"), trocas = vivas.filter(n => n.tipo !== "nota");
  if (vivas.length) {
    caixa.append(com(criar("div", "linha"), criar("strong", "", plural(vivas.length, "proposta", "propostas")),
      trocas.length > 1 && botao(`Aceitar as ${trocas.length}`, () => aceitar(trocas), "discreto sim", "done_all"),
      vivas.length > 1 && botao("Recusar todas", () => ignorar(vivas), "discreto nao", "remove_done")));
  }
  for (const n of vivas.slice(0, 30)) {
    caixa.append(com(criar("div", "cartao"), descrever(n), criar("p", "motivo", n.motivo), com(criar("div", "escolha"),
      n.tipo !== "nota" && botao("Aceitar", () => aceitar([n]), "discreto sim", "check"),
      botao(n.tipo === "nota" ? "Ok" : "Recusar", () => ignorar([n]), "discreto nao", "close"),
      n.arquivo && botao("Ver no texto", () => verNota(n), "discreto", "my_location"))));
  }
  if (vivas.length > 30) caixa.append(criar("p", "motivo", `e mais ${vivas.length - 30}, na aba Revisão.`));
  const aceitas = feitas.filter(x => x === "aceita").length;
  if (feitas.length && !vivas.length) caixa.append(criar("p", "motivo", `${plural(aceitas, "aceita", "aceitas")}, ${plural(feitas.length - aceitas, "recusada", "recusadas")}.`));
  return [p, caixa];
}
export function desenharConversa() {
  if (!L.livro) return;
  mostrarGasto();
  const c = $("conversa"), embaixo = c.scrollHeight - c.scrollTop - c.clientHeight < 60;
  c.replaceChildren(...(L.conversa.length ? L.conversa.flatMap(desenharFala) : [boasVindas()]));
  if (embaixo) c.scrollTop = c.scrollHeight;
}

function historico() {
  return L.conversa.filter(f => f.texto && !f.pensando).map(f => {
    const d = Object.values(f.decididas || {}), aceitas = d.filter(x => x === "aceita").length;
    return {papel: f.papel, texto: f.texto + (d.length ? `\n(O autor aceitou ${aceitas} e recusou ${d.length - aceitas} destas propostas.)` : "")};
  });
}

async function conversar(texto) {
  if (ocupada || !texto.trim()) return;
  if (!servidor.ia) return abrirAjustes();
  sincronizar();
  const minha = L.sessao, antes = historico(), controle = ocupada = new AbortController();
  let pedido = texto.trim();
  if (trecho) pedido = `No trecho selecionado na página aberta (blocos ${trecho.de} a ${trecho.ate}):\n<trecho>\n${trecho.texto}\n</trecho>\n\n${pedido}`;
  const dela = {id: novoId(), papel: "user", texto: pedido.slice(0, 8000), mostra: texto.trim()};
  const fala = {id: novoId(), papel: "assistant", texto: "", pensando: true, passos: []};
  L.conversa.push(dela, fala);
  rotular($("enviar"), "stop", "Parar");
  $("pedido").value = "";
  soltarTrecho();
  desenharConversa();
  $("conversa").scrollTop = $("conversa").scrollHeight;
  let falha = null, propostas = 0;
  try {
    const r = await falarComIA({pedido: dela.texto, arquivo: L.atual, historico: antes}, controle.signal, {
      passo: p => { fala.passos.push(p); desenharConversa(); },
      notas: (lista, foto) => { propostas += receberNotas(lista, foto, {conversa: fala.id}).length; mudou(); },
    });
    fala.texto = r.resposta;
  } catch (e) { falha = e; }
  ocupada = null;
  rotular($("enviar"), "send", "Enviar");
  if (minha !== L.sessao) return;
  fala.pensando = false;
  if (falha && propostas) fala.texto = falha.name === "AbortError" ? "Parei. O que já propus continua valendo." : `Parei no meio. ${falha.message}`;
  else if (falha) {
    L.conversa = L.conversa.filter(f => f !== fala && f !== dela);
    $("pedido").value = texto;
  }
  desenharConversa();
  if (falha && !propostas && falha.name !== "AbortError") {
    const p = criar("p", "erro", falha.message);
    p.setAttribute("role", "alert");
    $("conversa").append(p);
    $("conversa").scrollTop = $("conversa").scrollHeight;
  }
  guardarLogo();
}
$("pedir").onsubmit = e => {
  e.preventDefault();
  if (ocupada) ocupada.abort();
  else conversar($("pedido").value);
};
$("pedido").onkeydown = e => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); if (!ocupada) $("pedir").requestSubmit(); }
};
$("modelo").onchange = e => { preferir("modelo", e.target.value); mostrarGasto(); };
ouvir("servidor", () => {
  const marcas = [...new Set(servidor.modelos.map(m => m.marca))];
  $("modelo").replaceChildren(...marcas.map(marca => com(Object.assign(criar("optgroup"), {label: marca}),
    ...servidor.modelos.filter(m => m.marca === marca).map(m => new Option(m.nome, m.id, false, m === modeloAtual())))));
  $("modelo").hidden = !servidor.ia;
  mostrarGasto();
});
for (const e of ["mudou", "livro", "servidor", "marcas"]) ouvir(e, desenharConversa);
ouvir("aba", nome => { if (nome === "chat") $("conversa").scrollTop = $("conversa").scrollHeight; });
ouvir("fechou", () => { ocupada?.abort(); soltarTrecho(); $("pedido").value = ""; });
