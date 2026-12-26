// Entrada do Releia: a estante, abrir livros e ligar os módulos.

import * as gaveta from "./gaveta.js";
import {$, atualizarServidor, avisar, botao, botaoIcone, com, criar, emitir, erro, formulario, limpar, ouvir, pedir, perguntar, quando, servidor} from "./base.js";
import {L, abrir, fechar, guardarJa, sincronizar} from "./livro.js";
import {atalhos, por} from "./pagina.js";
import {abrirPainel, trocarAba, ver} from "./abas.js";
import "./menus.js";
import {desenharCapa} from "./capitulos.js";
import {fecharRodada} from "./versoes.js";
import {desempacotar} from "./projeto.js";
import {abrirDoDrive} from "./drive.js";
import {abrirPasta, fecharPrograma, livroPedido, titulo} from "./computador.js";
import "./notas.js";
import "./revisao.js";
import "./chat.js";
import "./biblia.js";
import "./busca.js";
import "./publicar.js";
import "./ajustes.js";

async function abrirLivro(arquivo, guardado) {
  if (/\.releia$/i.test(arquivo.name) && !guardado) {
    try { [arquivo, guardado] = await desempacotar(arquivo); } catch (e) { erro(e.message); return false; }
  }
  if (!await abrir(arquivo, guardado)) return false;
  $("inicio").hidden = true;
  $("editor").hidden = false;
  ver("pagina");
  trocarAba(L.aba);
  emitir("livro");
  $("mesa").scrollTop = 0;
  return true;
}

async function desenharEstante() {
  let lista = [];
  try { lista = await gaveta.listar(); } catch (e) { erro(e.message); }
  const achar = limpar($("achar-livro").value).toLocaleLowerCase("pt-BR"), todos = lista.length;
  lista = lista.filter(g => g.titulo.toLocaleLowerCase("pt-BR").includes(achar));
  $("estante-vazia").replaceChildren(todos && !lista.length ? "Nenhum livro com esse nome."
    : todos ? "Os livros ficam salvos neste computador, cada um na sua pasta. " : "Os livros que você abrir aparecem aqui e ficam salvos neste computador. ",
    botao("Abrir a pasta", () => abrirPasta("livros"), "discreto", "folder_open"));
  $("estante").replaceChildren(...lista.map(g => {
    const b = botao("", async () => {
      try { const x = await gaveta.pegar(g.id); await abrirLivro(x.arquivo, x); }
      catch (e) { erro(e.message); desenharEstante(); }
    }, "capa");
    b.title = g.titulo;
    b.setAttribute("aria-label", `Abrir ${g.titulo}`);
    desenharCapa(b, g.capa, g.titulo);
    const t = botaoIcone("delete", `Tirar ${g.titulo} da lista`, async () => {
      if (!await perguntar("Tirar o livro da lista", [{texto: `A pasta de “${g.titulo}” vai para a Lixeira do computador, com o original, as edições e as versões.`}], "Tirar")) return;
      try { await gaveta.apagar(g.id); } catch (e) { erro(e.message); }
      desenharEstante();
    }, "icone tirar");
    return com(criar("div", "guardado"), b, com(criar("div", "pe"), com(criar("div"), criar("strong", "", g.titulo), criar("small", "", quando(g.data))), t));
  }));
}
// Fecha o livro, com tudo gravado. Devolve false se não deu para gravar e a pessoa preferiu ficar.
async function largarLivro() {
  if (L.ocupado) return false;
  sincronizar();
  if (L.livro) fecharRodada();
  return await guardarJa() || !!await perguntar("Não deu para salvar", [{texto: $("estado").textContent}, {texto: "Se continuar, as últimas mudanças se perdem."}], "Continuar sem salvar");
}
$("voltar").onclick = async () => {
  if (!await largarLivro()) return;
  fechar();
  $("editor").hidden = $("flutuante").hidden = true;
  $("inicio").hidden = false;
  titulo("Releia");
  desenharEstante();
};

ouvir("ocupado", sim => {
  $("inicio").classList.toggle("lendo", sim);
  $("soltar-titulo").textContent = sim ? "Abrindo seu livro…" : "Abrir arquivo";
  for (const b of ["arquivo", "novo", "exemplo", "do-drive", "publicar", "versoes"]) $(b).disabled = sim;
});
ouvir("servidor", () => { $("sem-chave").hidden = servidor.ia; });

$("arquivo").onchange = async e => {
  const a = e.target.files[0];
  if (a) await abrirLivro(a);
  e.target.value = "";
};
$("achar-livro").oninput = desenharEstante;
$("soltar-form").onsubmit = e => e.preventDefault();
$("do-drive").onclick = () => abrirDoDrive(abrirLivro);
$("exemplo").onclick = async () => {
  try { await abrirLivro(new File([await (await pedir("/api/exemplo")).blob()], "o-farol-da-ilha-torta.epub")); }
  catch (e) { erro(e.message); }
};
$("novo").onclick = async () => {
  const r = await perguntar("Livro novo", [{nome: "titulo", rotulo: "Título", obrigatorio: true, maxLength: 300}, {nome: "autor", rotulo: "Autoria", maxLength: 300}], "Começar a escrever");
  if (!r) return;
  try {
    const b = await (await pedir("/api/novo", {method: "POST", body: formulario(r)})).blob();
    if (await abrirLivro(new File([b], (r.titulo.replace(/[^\p{L}\p{N} -]/gu, "").trim() || "livro") + ".epub"))) por(1, 0);
  } catch (e) { erro(e.message); }
};
const temArquivo = e => e.dataTransfer?.types.includes("Files");
addEventListener("dragover", e => { if (temArquivo(e)) { e.preventDefault(); $("inicio").classList.add("por-cima"); } });
addEventListener("dragleave", e => { if (!e.relatedTarget) $("inicio").classList.remove("por-cima"); });
addEventListener("drop", e => {
  if (!temArquivo(e)) return;
  e.preventDefault();
  $("inicio").classList.remove("por-cima");
  if (e.dataTransfer.files[0] && !$("inicio").hidden) abrirLivro(e.dataTransfer.files[0]);
  else if (!$("editor").hidden) avisar("Para abrir outro livro, volte para os seus livros primeiro.");
});
addEventListener("keydown", e => {
  if ($("editor").hidden || !(e.ctrlKey || e.metaKey) || e.altKey || document.querySelector("dialog[open]")) return;
  const k = e.key.toLowerCase(), campo = e.target.matches("input, textarea");
  if (k === "f") { e.preventDefault(); abrirPainel("busca"); return $("procurado").select(); }
  if (atalhos[k] && (!campo || k === "s")) { e.preventDefault(); atalhos[k](e); }
});

// Dois cliques num arquivo do computador, com o programa fechado ou já aberto.
async function abrirPedido() {
  try {
    const a = await livroPedido();
    if (!a) return;
    if (!$("editor").hidden) await $("voltar").onclick();
    if (!$("inicio").hidden) await abrirLivro(a);
  } catch (e) { erro(e.message); }
}
ouvir("janela-abrir", abrirPedido);
ouvir("janela-fechar", async () => {
  await fecharPrograma(false).catch(() => {});
  if (L.ocupado) {
    if (!await perguntar("Fechar agora?", [{texto: "O Releia ainda está trabalhando neste livro. O que já estava pronto fica salvo."}], "Fechar assim mesmo")) return;
    await guardarJa();
  } else if (!await largarLivro()) return;
  fecharPrograma(true).catch(e => erro(e.message));
});

desenharEstante();
atualizarServidor().catch(e => erro(e.message));
abrirPedido();
