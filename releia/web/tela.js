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
  try { lista = await gaveta.listar(); } catch { /* navegação privada: sem estante */ }
  const achar = limpar($("achar-livro").value).toLocaleLowerCase("pt-BR"), todos = lista.length;
  lista = lista.filter(g => g.titulo.toLocaleLowerCase("pt-BR").includes(achar));
  $("estante-vazia").textContent = todos && !lista.length ? "Nenhum livro com esse nome."
    : todos ? "Os livros ficam guardados só neste navegador. Para ter uma cópia, abra o livro e baixe o projeto em Publicar."
    : "Os livros que você abrir aparecem aqui. Eles ficam guardados só neste navegador.";
  $("estante").replaceChildren(...lista.map(g => {
    const b = botao("", async () => {
      const x = await gaveta.pegar(g.id);
      if (x) abrirLivro(x.arquivo, x);
    }, "capa");
    b.title = g.titulo;
    b.setAttribute("aria-label", `Abrir ${g.titulo}`);
    desenharCapa(b, g.capa, g.titulo);
    const t = botaoIcone("delete", `Tirar ${g.titulo} da lista`, async () => {
      if (!await perguntar("Tirar o livro da lista", [{texto: `“${g.titulo}”, as edições e as versões dele saem deste navegador. Não dá para desfazer. Se quiser uma cópia, abra o livro e baixe o projeto em Publicar.`}], "Tirar")) return;
      await gaveta.apagar(g.id);
      desenharEstante();
    }, "icone tirar");
    return com(criar("div", "guardado"), b, com(criar("div", "pe"), com(criar("div"), criar("strong", "", g.titulo), criar("small", "", quando(g.data))), t));
  }));
}
$("voltar").onclick = async () => {
  if (L.ocupado) return;
  sincronizar();
  fecharRodada();
  await guardarJa();
  fechar();
  $("editor").hidden = $("flutuante").hidden = true;
  $("inicio").hidden = false;
  document.title = "Releia";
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

desenharEstante();
atualizarServidor().catch(e => erro(e.message));
