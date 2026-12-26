// Publicar: relatório de qualidade e arquivos finais, sem nenhuma marca de revisão.

import {$, botao, campo, com, criar, erro, icone, janela, nomeDe, pedir, plural, preferencias, preferir, rotular, servidor} from "./base.js";
import {L, assinar, envio, palavras, sincronizar} from "./livro.js";
import {salvarArquivo} from "./computador.js";
import {abertas} from "./notas.js";
import {SITUACOES} from "./biblia.js";
import {empacotar} from "./projeto.js";
import {salvarNoDrive} from "./drive.js";
import {trocarAba, ver} from "./abas.js";
import {escolher} from "./pagina.js";
import {fecharRodada} from "./versoes.js";

// Cada item: {estado: "ok"|"ver"|"falta", texto, detalhe, ir}
export function relatorio() {
  const itens = [], notas = abertas(), ps = L.livro.paginas.filter(p => palavras(p) > 0);
  const revisao = () => { trocarAba("revisao"); ver("painel"); }, capitulo = a => () => { escolher(a); ver("pagina"); };
  for (const c of servidor.camadas) {
    const abertasAqui = notas.filter(n => n.modulo === c.id).length;
    const feito = como => ps.filter(p => L.revisoes[p.arquivo]?.[c.id]?.[como] === assinar(p)).length;
    const mudou = ps.some(p => Object.values(L.revisoes[p.arquivo]?.[c.id] || {}).some(v => v !== assinar(p)));
    const ia = c.ia ? feito("ia") : 0, regras = c.regras ? feito("regras") : 0, melhor = c.ia ? ia : regras;
    const partes = [];
    if (abertasAqui) partes.push(plural(abertasAqui, "nota para decidir", "notas para decidir"));
    if (c.ia && ia < ps.length) partes.push(ia ? `com IA em ${ia} de ${ps.length} capítulos` : regras === ps.length ? "só as regras rodaram, sem IA" : "a IA ainda não leu");
    if (c.regras && regras < ps.length && ia < ps.length) partes.push(regras ? `regras em ${regras} de ${ps.length} capítulos` : "as regras ainda não rodaram");
    if (mudou) partes.push("o texto mudou depois da revisão");
    itens.push({estado: !ia && !regras ? "falta" : abertasAqui || melhor < ps.length ? "ver" : "ok", texto: c.nome, detalhe: partes.join(", ") || "revisada no livro todo, sem notas em aberto", ir: revisao});
  }
  const chat = notas.filter(n => n.modulo === "chat").length;
  if (chat) itens.push({estado: "ver", texto: "Propostas do chat", detalhe: plural(chat, "em aberto", "em aberto"), ir: () => { trocarAba("chat"); ver("painel"); }});
  const fontes = L.fontes.filter(f => f.situacao !== "confirmada");
  if (L.fontes.length) {
    const tipos = Object.entries(SITUACOES).map(([k, t]) => [t, fontes.filter(f => f.situacao === k).length]).filter(([, n]) => n);
    itens.push({estado: fontes.length ? "ver" : "ok", texto: "Citações, links e dados", detalhe: tipos.map(([t, n]) => `${t.toLowerCase()}: ${n}`).join(", ") || "todos conferidos", ir: () => { trocarAba("biblia"); ver("painel"); }});
  }
  const arquivo = L.livro.ocorrencias.filter(o => !o.corrigido).length;
  itens.push({estado: arquivo ? "ver" : "ok", texto: "Arquivo do livro", detalhe: arquivo ? plural(arquivo, "problema para conferir", "problemas para conferir") : "sem problemas conhecidos", ir: revisao});

  const imagens = L.livro.paginas.flatMap(p => p.blocos.filter(b => b.tipo === "imagem").map(b => ({b, p})));
  const existe = x => L.zip.itens.has(x.b.src), semAlt = imagens.filter(x => existe(x) && !x.b.alt), sumidas = imagens.filter(x => !existe(x));
  if (imagens.length) itens.push({estado: semAlt.length || sumidas.length ? "ver" : "ok", texto: "Imagens",
    detalhe: [sumidas.length && plural(sumidas.length, "não encontrada", "não encontradas"), semAlt.length && `${semAlt.length} sem descrição para quem não enxerga`].filter(Boolean).join(", ") || "todas no lugar e com descrição",
    ir: semAlt.length || sumidas.length ? capitulo((sumidas[0] || semAlt[0]).p.arquivo) : null});
  const vazios = L.livro.paginas.filter(p => p.legivel && !palavras(p) && !p.blocos.some(b => b.tipo === "imagem"));
  if (vazios.length) itens.push({estado: "ver", texto: "Capítulos vazios", detalhe: vazios.map(p => p.titulo).join(", "), ir: capitulo(vazios[0].arquivo)});
  const f = L.livro.ficha, faltam = [["creator", "autoria"], ["language", "idioma"], ["description", "descrição"]].filter(([k]) => !f[k]).map(([, n]) => n);
  itens.push({estado: faltam.length ? "ver" : "ok", texto: "Ficha do livro", detalhe: faltam.length ? `falta ${faltam.join(", ")}` : "completa", ir: capitulo(null)});
  itens.push({estado: L.livro.capa ? "ok" : "ver", texto: "Capa", detalhe: L.livro.capa ? "no lugar" : "o livro está sem capa", ir: () => ver("lateral")});
  return itens;
}

const ICONE = {epub: "book_2", pdf: "picture_as_pdf", docx: "description"};
const FORMATOS = {epub: ["EPUB", "Para leitores digitais e lojas de ebook."], pdf: ["PDF", "Diagramado para impressão, com sumário e hifenização."], docx: ["Word", "Com estilos de título, para editora ou gráfica."]};
const PAGINAS = [["a5", "A5 (14,8 × 21 cm)"], ["14x21", "14 × 21 cm"], ["16x23", "16 × 23 cm"], ["a4", "A4 (21 × 29,7 cm)"]];
const pdf = () => ({pagina: "a5", corpo: 10.5, com_capa: true, abrir_na_direita: true, ...preferencias.pdf});

async function gerar(formato) {
  sincronizar();
  fecharRodada();
  if (formato === "releia") return [await empacotar(), (L.livro.ficha.title.replace(/[\\/:*?"<>|]+/g, " ").trim() || "livro") + ".releia"];
  const corpo = envio();
  corpo.append("formato", formato);
  if (formato === "pdf") corpo.append("opcoes", JSON.stringify(pdf()));
  const r = await pedir("/api/exportar", {method: "POST", body: corpo}), avisos = JSON.parse(decodeURIComponent(r.headers.get("X-Releia-Avisos") || "[]"));
  return [await r.blob(), nomeDe(r), avisos];
}

const SINAL = {ok: "check", ver: "warning", falta: "schedule"}, LEITURA = {ok: "Pronto", ver: "Para ver", falta: "Não feito"};
export function abrirPublicar() {
  sincronizar();
  janela("Publicar", j => {
    const itens = relatorio(), prontos = itens.filter(i => i.estado === "ok").length;
    const lista = com(criar("ul", "relatorio"), itens.map(i => {
      const s = com(criar("span", "sinal"), icone(SINAL[i.estado]));
      s.setAttribute("role", "img");
      s.setAttribute("aria-label", LEITURA[i.estado]);
      return com(criar("li", i.estado), s, com(criar("span"), criar("strong", "", i.texto), " ", criar("span", "motivo", i.detalhe)),
        i.ir && i.estado !== "ok" && botao("Ir", () => { j.fechar(); i.ir(); }, "discreto", "arrow_forward"));
    }));
    const falha = criar("p", "motivo aviso-exportar");
    falha.setAttribute("role", "status");
    const usar = (formato, fazer) => async e => {
      const b = e.currentTarget;
      b.disabled = true;
      falha.textContent = "Preparando o arquivo…";
      try {
        const [blob, nome, avisos = []] = await gerar(formato);
        if (!await fazer(blob, nome)) { falha.textContent = "Nada foi salvo."; return; }
        falha.textContent = avisos.length ? `Pronto, com ${plural(avisos.length, "aviso", "avisos")}: ${avisos.join(" ")}` : "Pronto.";
      } catch (x) { falha.textContent = ""; erro(x.message); }
      finally { b.disabled = false; }
    };
    const cartoes = com(criar("div", "formatos"), Object.entries(FORMATOS).map(([id, [nome, texto]]) => {
      const c = com(criar("div", "formato"), rotular(criar("h4"), ICONE[id], nome), criar("p", "motivo", texto));
      if (id === "pdf") {
        const o = pdf(), f = criar("form"), mudar = () => preferir("pdf", {pagina: f.pagina.value, corpo: Number(f.corpo.value), com_capa: f.com_capa.checked, abrir_na_direita: f.abrir_na_direita.checked});
        f.append(campo({nome: "pagina", rotulo: "Tamanho da página", opcoes: PAGINAS, valor: o.pagina}),
          campo({nome: "corpo", rotulo: "Tamanho da letra", opcoes: [9.5, 10.5, 11.5, 12.5, 14].map(n => [n, `${n.toLocaleString("pt-BR")} pontos`]), valor: o.corpo}),
          campo({nome: "com_capa", rotulo: "Incluir a capa", marcar: true, valor: o.com_capa}),
          campo({nome: "abrir_na_direita", rotulo: "Capítulos começam na página da direita", marcar: true, valor: o.abrir_na_direita}));
        f.onchange = mudar;
        f.onsubmit = e => e.preventDefault();
        c.append(f);
      }
      return com(c, com(criar("div", "escolha"), botao(`Salvar ${nome}`, usar(id, salvarArquivo), "botao escuro", "save"),
        botao("Salvar no Drive", usar(id, (b, n) => salvarNoDrive(id, b, n)), "discreto", "add_to_drive")));
    }));
    const projeto = com(criar("div", "projeto"), rotular(criar("h3"), "computer", "Continuar em outro computador"),
      criar("p", "motivo", "O projeto leva o original, as edições, as notas, a bíblia e as versões. Serve também de cópia de segurança. O chat vai junto."),
      com(criar("div", "escolha"), botao("Salvar projeto", usar("releia", salvarArquivo), "botao claro", "folder_zip"), botao("Salvar projeto no Drive", usar("releia", (b, n) => salvarNoDrive("releia", b, n)), "discreto", "add_to_drive")));
    return [rotular(criar("h3"), "fact_check", "Relatório de qualidade"), criar("p", "", `${prontos} de ${itens.length} itens prontos. Você pode exportar quando quiser.`), lista,
      rotular(criar("h3"), "save", "Arquivos finais"), criar("p", "motivo", "Saem limpos: só o seu texto com o que você aceitou. Nenhuma sugestão, nota ou comentário vai junto."), cartoes, falha, projeto];
  }, {classe: "larga"});
}
$("publicar").onclick = abrirPublicar;
