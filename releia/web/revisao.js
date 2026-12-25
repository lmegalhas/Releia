// Aba Revisão: escolhe as camadas, roda uma ou todas, e lista o que ficou para o autor decidir.

import {$, avisoDeEnvio, botao, com, criar, dolares, erro, icone, mandar, modeloAtual, ouvir, perguntar, plural, preferencias, preferir, rotular, servidor} from "./base.js";
import {L, assinar, dispensarAviso, mudou, nomeDoCapitulo, pagina, palavras, paraIA, resolverAviso, sincronizar} from "./livro.js";
import {abertas, aceitar, botoes, descrever, etiqueta, fotografarLugares, iconeDaCamada, juntarBlocos, ligados, mostrarLugar, nomeDaCamada, receberNotas, temTroca, verNota} from "./notas.js";
import {receberBiblia, receberFontes, resumo} from "./biblia.js";
import {falarComIA} from "./chat.js";
import {fecharRodada} from "./versoes.js";
import {abrirAjustes} from "./ajustes.js";

const PARTE = 30000;  // letras por pedido à IA
let filtro = "", limite = 60, trabalho = null;

const marcadas = () => servidor.camadas.filter(c => preferencias.camadas.includes(c.id));
const alvos = () => preferencias.escopo === "capitulo" ? (pagina() ? [pagina()] : []) : L.livro.paginas;

function marcarRevisado(p, camadas, como, marca) {
  const r = {...L.revisoes[p.arquivo]};
  for (const c of camadas) r[c.id] = {...r[c.id], [como]: marca};
  L.revisoes = {...L.revisoes, [p.arquivo]: r};
}
function tirarVelhas(arquivos, camadas, origem, rodada) {
  // Rodar uma camada de novo troca as notas antigas dela pelas novas.
  const ids = new Set(camadas.map(c => c.id)), onde = new Set(arquivos);
  L.notas = L.notas.filter(n => !(n.origem === origem && ids.has(n.modulo) && onde.has(n.arquivo) && n.rodada !== rodada));
}

async function semIA() {
  sincronizar();
  fecharRodada();
  const camadas = marcadas().filter(c => c.regras), ps = alvos(), minha = L.sessao;
  if (!camadas.length || !ps.length) return situacao(ps.length ? "Marque pelo menos uma camada que funcione sem IA." : "Abra um capítulo primeiro.");
  $("sem-ia").disabled = true;
  try {
    const foto = fotografarLugares(), marcas = new Map(ps.map(p => [p.arquivo, assinar(p)])), rodada = Date.now(), tinha = new Set(L.notas.map(n => n.id));
    const r = await (await mandar("/api/revisar", {paginas: paraIA(), idioma: L.livro.ficha.language, dicionario: L.dicionario, camadas: camadas.map(c => c.id)})).json();
    if (minha !== L.sessao) return;
    const minhas = lista => lista.filter(n => marcas.has(foto.arquivos[n.pagina]));
    const novas = receberNotas(minhas(r.notas), foto, {origem: "regras", rodada});
    tirarVelhas(marcas.keys(), camadas, "regras", rodada);
    if (camadas.some(c => c.id === "fatos")) receberFontes(minhas(r.fontes), foto, marcas);
    for (const p of ps) if (pagina(p.arquivo)) marcarRevisado(p, camadas, "regras", marcas.get(p.arquivo));
    const n = novas.filter(x => !tinha.has(x.id)).length;
    situacao(n ? `${plural(n, "nota nova", "notas novas")}. Clique em uma para ver no texto.` : "Nada novo.");
    mudou();
  } catch (e) { erro(e.message); } finally { $("sem-ia").disabled = false; }
}

function partes(p) {
  // Capítulo longo vai em pedaços, sempre cortado entre parágrafos.
  const saida = [];
  let de = 0, soma = 0;
  p.blocos.forEach((b, i) => {
    const n = (b.corridas || []).reduce((s, c) => s + (c.t?.length || 1), 0);
    if (soma && soma + n > PARTE) { saida.push([de, i]); de = i; soma = 0; }
    soma += n;
  });
  return [...saida, [de, p.blocos.length]];
}
async function comIA() {
  if (trabalho) return trabalho.abort();
  if (!servidor.ia) return abrirAjustes();
  sincronizar();
  const camadas = marcadas().filter(c => c.ia), ps = alvos().filter(p => palavras(p) > 3), minha = L.sessao;
  if (!camadas.length || !ps.length) return situacao(ps.length ? "Marque pelo menos uma camada que use IA." : "Não há texto para revisar aqui.");
  const nomes = camadas.map(c => c.nome).join(", "), total = ps.reduce((s, p) => s + palavras(p), 0);
  const prontos = ps.filter(p => camadas.every(c => L.revisoes[p.arquivo]?.[c.id]?.ia === assinar(p))), faltam = ps.filter(p => !prontos.includes(p));
  const r = await perguntar("Revisar com IA", [
    {texto: `${plural(ps.length, "capítulo", "capítulos")} e ${total.toLocaleString("pt-BR")} palavras, em: ${nomes}.`},
    {texto: "A IA lê uma parte por vez e só deixa notas. O gasto aparece durante o trabalho, e dá para parar quando quiser."},
    {texto: avisoDeEnvio()},
    ...(camadas.some(c => c.id === "fatos") && modeloAtual()?.provedor === "gemini" ? [{texto: "Fontes e fatos pesquisa na internet, e no Gemini isso só existe no plano pago. No plano grátis, desmarque essa camada."}] : []),
    ...(prontos.length && faltam.length ? [{nome: "pular", marcar: true, valor: true, rotulo: `Pular ${plural(prontos.length, "capítulo que não mudou", "capítulos que não mudaram")} desde a última revisão`}] : []),
  ], "Começar");
  if (!r || minha !== L.sessao) return;
  fecharRodada();
  const lista = r.pular ? faltam : ps, controle = trabalho = new AbortController(), gastoAntes = L.gasto, tinha = new Set(L.notas.map(n => n.id));
  const barra = $("progresso"), pedidos = lista.reduce((s, p) => s + partes(p).length, 0);
  let feitos = 0, falha = null, andamento = "";
  rotular($("com-ia"), "stop", "Parar");
  barra.hidden = false;
  barra.max = pedidos;
  const mostrar = passo => situacao(`${andamento} ${passo ? passo + "…" : ""} Até agora, ${dolares(L.gasto - gastoAntes)}.`);
  try {
    for (const p of lista) {
      if (!pagina(p.arquivo)) continue;
      const marca = assinar(p), rodada = Date.now() + Math.random();
      let completo = true;
      for (const [de, ate] of partes(p)) {
        barra.value = feitos;
        andamento = `Lendo “${p.titulo}” (${lista.indexOf(p) + 1} de ${lista.length}).`;
        mostrar();
        const fim = await falarComIA({
          camadas: camadas.map(c => c.id), arquivo: p.arquivo, de, ate, biblia: resumo(), norma: preferencias.norma,
          ignoradas: L.ignoradas.filter(i => i.modulo !== "conserto").slice(-100).map(i => i.texto),
        }, controle.signal, {
          passo: mostrar,
          notas: (l, foto) => { receberNotas(l, foto, {origem: "ia", rodada}); mudou(); },
          biblia: (l, foto) => { receberBiblia(l, foto); mudou(); },
          fontes: (l, foto) => { receberFontes(l, foto); mudou(); },
        });
        completo &&= fim.completo;
        feitos++;
      }
      if (completo) { tirarVelhas([p.arquivo], camadas, "ia", rodada); marcarRevisado(p, camadas, "ia", marca); }
    }
  } catch (e) { falha = e; }
  if (minha !== L.sessao) return;
  trabalho = null;
  rotular($("com-ia"), "neurology", "Revisar com IA");
  barra.hidden = true;
  const n = L.notas.filter(x => !tinha.has(x.id)).length, resumoFinal = `${plural(n, "nota nova", "notas novas")}. Preço estimado: ${dolares(L.gasto - gastoAntes)}.`;
  situacao(falha ? (falha.name === "AbortError" ? "Parei. " : "Parei por causa de um erro. ") + resumoFinal : "Revisão pronta. " + resumoFinal);
  if (falha && falha.name !== "AbortError") erro(falha.message);
  mudou();
}
const situacao = t => { $("situacao").textContent = t; };

/* ---------- desenhar ---------- */

function desenharCamadas(notas) {
  const conta = id => notas.filter(n => n.modulo === id).length;
  $("camadas").replaceChildren(...servidor.camadas.map(c => {
    const l = criar("label", "camada"), i = criar("input"), n = conta(c.id);
    l.dataset.modulo = c.id;
    i.type = "checkbox";
    i.checked = preferencias.camadas.includes(c.id);
    i.onchange = () => {
      preferir("camadas", servidor.camadas.map(x => x.id).filter(x => x === c.id ? i.checked : preferencias.camadas.includes(x)));
      $("norma-linha").hidden = !preferencias.camadas.includes("fatos");
    };
    return com(l, i, com(criar("span"), com(criar("strong"), iconeDaCamada(c.id), c.nome), criar("small", "", c.descricao + (c.ia ? "" : " Não precisa de IA."))), n > 0 && criar("b", "conta", n));
  }));
  $("norma-linha").hidden = !preferencias.camadas.includes("fatos");
  if (!$("norma").options.length) $("norma").append(...Object.entries(servidor.normas).map(([v, t]) => new Option(t, v)));
  $("norma").value = preferencias.norma;
}

const cartaoNota = n => () => {
  const c = criar("div", "cartao nota"), b = botao("Ver no texto", () => verNota(n), "discreto", "my_location");
  c.dataset.modulo = n.modulo;
  c.dataset.id = n.id;
  const e = botoes(n);
  if (n.arquivo) e.append(b);
  return com(c, com(criar("p", "cabeca"), etiqueta(n), " ", n.categoria), descrever(n), criar("p", "motivo", n.motivo), ligados(n), e);
};
const cartaoAviso = o => () => {
  const c = criar("div", "cartao " + (o.corrigido ? "" : "conferir")), e = criar("div", "escolha");
  com(c, com(criar("b"), icone(o.corrigido ? "verified" : "warning"), o.corrigido ? "Consertado no arquivo" : "Para conferir no arquivo"), criar("p", "", o.mensagem));
  if (o.tipo === "paragrafo" && !o.corrigido) e.append(botao("Unir", () => {
    sincronizar();
    const op = juntarBlocos(o.arquivo, o.bloco);
    if (op) resolverAviso(op, o);
    mudou();
  }, "discreto sim", "check"));
  if (!o.corrigido) e.append(botao("Está certo assim", () => { dispensarAviso(o); mudou(); }, "discreto nao", "close"));
  if (o.bloco != null) e.append(botao("Ver no texto", () => mostrarLugar(o.arquivo, o.bloco), "discreto", "my_location"));
  return com(c, e.children.length && e);
};

export function desenharRevisao() {
  if (!L.livro) return;
  const notas = abertas(), avisos = L.livro.ocorrencias, pendentes = notas.length + avisos.filter(o => !o.corrigido).length;
  const aba = document.querySelector("[data-aba=revisao]");
  aba.querySelector(".tem")?.remove();
  if (pendentes) {
    const m = criar("b", "tem", pendentes > 99 ? "99+" : pendentes);
    m.setAttribute("aria-label", plural(pendentes, "nota", "notas"));
    aba.append(m);
  }
  desenharCamadas(notas);
  for (const r of document.querySelectorAll("[name=escopo]")) r.checked = r.value === preferencias.escopo;

  const usadas = [...new Set(notas.map(n => n.modulo))];
  if (filtro && filtro !== "arquivo" && !usadas.includes(filtro)) filtro = "";
  const s = $("filtro");
  s.replaceChildren(new Option(`Todas as notas (${pendentes})`, ""), ...usadas.map(id => new Option(`${nomeDaCamada(id)} (${notas.filter(n => n.modulo === id).length})`, id)),
    ...(avisos.length ? [new Option(`Conserto do arquivo (${avisos.length})`, "arquivo")] : []));
  s.value = filtro;
  const visiveis = notas.filter(n => !filtro || n.modulo === filtro), trocas = visiveis.filter(temTroca);
  $("lista-topo").hidden = !notas.length && !avisos.length;
  $("aceitar-todas").hidden = trocas.length < 2;
  rotular($("aceitar-todas"), "done_all", `Aceitar as ${trocas.length} sugestões`);
  $("aceitar-todas").onclick = async () => {
    if (await perguntar("Aceitar todas", [{texto: `${trocas.length} sugestões${filtro ? ` de ${nomeDaCamada(filtro)}` : ""} entram no texto de uma vez. O Releia guarda uma versão antes, e dá para desfazer.`}], "Aceitar todas")) {
      await aceitar(trocas);
      fecharRodada();
      mudou();
    }
  };

  const itens = [];
  let mostrados = 0, total = 0;
  for (const arquivo of [null, ...L.livro.paginas.map(p => p.arquivo)]) {
    const meus = avisos.filter(o => (o.pagina == null ? null : o.arquivo) === arquivo).sort((a, b) => a.corrigido - b.corrigido);
    const grupo = [...visiveis.filter(n => (n.arquivo ?? null) === arquivo).map(cartaoNota),
                   ...(filtro === "arquivo" ? meus : filtro ? [] : meus.filter(o => !o.corrigido)).map(cartaoAviso)];
    total += grupo.length;
    if (!grupo.length || mostrados >= limite) continue;
    itens.push(criar("h3", "", nomeDoCapitulo(arquivo)), ...grupo.slice(0, limite - mostrados).map(f => f()));
    mostrados += Math.min(grupo.length, limite - mostrados);
  }
  if (total > mostrados) itens.push(botao(`Mostrar mais ${Math.min(60, total - mostrados)} de ${total - mostrados}`, () => { limite += 60; desenharRevisao(); }));
  const consertos = avisos.filter(o => o.corrigido).length;
  if (!total) itens.push(criar("p", "motivo", consertos ? `Nada para decidir agora. ${plural(consertos, "problema do arquivo já foi consertado", "problemas do arquivo já foram consertados")} ao abrir.` : "Nada para decidir agora."));
  $("itens").replaceChildren(...itens);
}

$("sem-ia").onclick = semIA;
$("com-ia").onclick = comIA;
$("filtro").onchange = e => { filtro = e.target.value; limite = 60; desenharRevisao(); };
$("norma").onchange = e => preferir("norma", e.target.value);
for (const r of document.querySelectorAll("[name=escopo]")) r.onchange = () => preferir("escopo", r.value);
for (const e of ["mudou", "livro", "servidor"]) ouvir(e, desenharRevisao);
ouvir("fechou", () => {
  trabalho?.abort();
  trabalho = null;
  filtro = "";
  limite = 60;
  situacao("");
  $("progresso").hidden = true;
  rotular($("com-ia"), "neurology", "Revisar com IA");
});
