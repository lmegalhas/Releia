// Bíblia do livro: quem, onde, quando e com que nome. Também guarda o dicionário do autor e as fontes.

import {$, icone, botao, campo, com, criar, erro, limpar, mandar, novoId, ouvir, perguntar, plural, rotular} from "./base.js";
import {L, mudou, nomeDoCapitulo, pagina, paraIA, sincronizar} from "./livro.js";
import {fotografarLugares, mostrarLugar, porNoDicionario, situar} from "./notas.js";

const GRUPOS = [["personagem", "Personagens"], ["lugar", "Lugares"], ["termo", "Termos"], ["objeto", "Objetos"],
                ["nome", "Nomes no texto"], ["sigla", "Siglas"], ["evento", "Linha do tempo"], ["data", "Datas no texto"]];
export const SITUACOES = {confirmada: "Confirmada", divergente: "Diverge da fonte", nao_encontrada: "Não encontrada", precisa_de_fonte: "Precisa de fonte",
                          sem_verificacao: "Não conferida"};
const baixa = t => t.toLocaleLowerCase("pt-BR");

export function receberBiblia(itens, foto) {
  for (const bruto of itens) {
    const n = {...situar(bruto, foto)};
    n.arquivos = (bruto.paginas || [bruto.pagina]).map(p => foto.arquivos[p]).filter(Boolean);
    n.fatos = (bruto.fatos || []).map(f => situar(f, foto));
    delete n.paginas;
    const formas = x => [x.nome, ...(x.grafias || [])].map(baixa);
    const igual = n.categoria !== "evento" && L.biblia.find(x => x.categoria === n.categoria && formas(x).some(f => formas(n).includes(f)));
    if (!igual) { L.biblia = [...L.biblia, {...n, id: novoId()}]; continue; }
    const junto = {...igual, vezes: n.vezes ?? igual.vezes, arquivos: [...new Set([...(igual.arquivos || []), ...n.arquivos])],
      grafias: [...new Set([...(igual.grafias || []), ...(n.grafias || []), ...(baixa(n.nome) !== baixa(igual.nome) ? [n.nome] : [])])],
      fatos: [...igual.fatos, ...n.fatos.filter(f => !igual.fatos.some(g => baixa(g.texto) === baixa(f.texto)))]};
    L.biblia = L.biblia.map(x => x === igual ? junto : x);
  }
}
export function receberFontes(itens, foto, limparNaoConferidas) {
  const novas = itens.map(f => ({...situar(f, foto), id: novoId()})).filter(f => pagina(f.arquivo));
  const chave = f => f.arquivo + "|" + f.trecho, vindas = new Map(novas.map(f => [chave(f), f]));
  const ficam = L.fontes.filter(f => {
    const v = vindas.get(chave(f));
    if (v && v.situacao === "sem_verificacao" && f.situacao !== "sem_verificacao") { vindas.delete(chave(f)); return true; }
    return !v && !(limparNaoConferidas?.has(f.arquivo) && f.situacao === "sem_verificacao");
  });
  L.fontes = [...ficam, ...vindas.values()];
}
export function resumo() {
  // O que a IA recebe para comparar com o próximo capítulo.
  const linhas = L.biblia.filter(x => x.categoria !== "nome" && x.categoria !== "data").map(x =>
    `${x.categoria} ${x.nome}${x.grafias?.length ? ` (também ${x.grafias.join(", ")})` : ""}: `
    + (x.fatos.map(f => `${f.texto}${f.arquivo ? ` [${nomeDoCapitulo(f.arquivo)}]` : ""}`).join("; ") || "citado"));
  return linhas.join("\n").slice(0, 40000);
}

async function levantar() {
  sincronizar();
  const foto = fotografarLugares(), minha = L.sessao;
  try {
    const itens = await (await mandar("/api/biblia", {paginas: paraIA(), idioma: L.livro.ficha.language, dicionario: L.dicionario})).json();
    if (minha !== L.sessao) return;
    L.biblia = L.biblia.filter(x => x.manual || !["nome", "sigla", "data"].includes(x.categoria));
    receberBiblia(itens, foto);
    mudou();
  } catch (e) { erro(e.message); }
}

async function editar(x) {
  const r = await perguntar(x ? "Editar ficha" : "Nova ficha", [
    {nome: "categoria", rotulo: "Tipo", opcoes: GRUPOS, valor: x?.categoria || "personagem"},
    {nome: "nome", rotulo: "Nome ou data", valor: x?.nome, obrigatorio: true, maxLength: 120},
    {nome: "grafias", rotulo: "Outras formas, separadas por vírgula", valor: x?.grafias?.join(", ")},
    {nome: "fatos", rotulo: "O que o livro diz, um fato por linha", linhas: 5, valor: x?.fatos.map(f => f.texto).join("\n")},
  ], "Salvar", {outra: x && "Apagar ficha"});
  if (!r) return;
  if (r.outra) L.biblia = L.biblia.filter(y => y !== x);
  else {
    const fatos = r.fatos.split("\n").map(limpar).filter(Boolean).map(t => x?.fatos.find(f => f.texto === t) || {texto: t});
    const novo = {arquivos: [], ...x, id: x?.id || novoId(), manual: true, categoria: r.categoria, nome: limpar(r.nome),
                  grafias: r.grafias.split(",").map(limpar).filter(Boolean), fatos};
    L.biblia = x ? L.biblia.map(y => y === x ? novo : y) : [...L.biblia, novo];
  }
  mudou();
}

const irPara = x => botao(nomeDoCapitulo(x.arquivo), () => mostrarLugar(x.arquivo, x.bloco, x.inicio, x.inicio + (x.trecho?.length || 0)), "discreto", "my_location");
function cartao(x) {
  const c = criar("div", "cartao"), onde = (x.arquivos || []).filter(a => pagina(a)).length;
  com(c, com(criar("div", "linha"), criar("strong", "", x.nome), botao("Editar", () => editar(x), "discreto", "edit")));
  if (x.grafias?.length) c.append(criar("p", "motivo", `Também: ${x.grafias.join(", ")}`));
  if (x.fatos.length) c.append(com(criar("ul", "fatos"), x.fatos.map(f => com(criar("li"), f.texto + " ", f.arquivo && pagina(f.arquivo) && irPara(f)))));
  if (x.vezes) c.append(com(criar("p", "motivo"), `${plural(x.vezes, "vez", "vezes")}, em ${plural(onde, "capítulo", "capítulos")}. `, x.arquivo && pagina(x.arquivo) && irPara(x)));
  return c;
}

const SINAIS = {confirmada: "verified", divergente: "warning", nao_encontrada: "search", precisa_de_fonte: "link"};
const abertos = new Set(["personagem", "lugar", "evento", "dicionario", "fontes"]);
const ICONE = {personagem: "person", lugar: "location_on", termo: "label", objeto: "category", evento: "event", sigla: "tag", data: "schedule", fontes: "travel_explore", dicionario: "dictionary"};
function secao(id, nome, itens, conta = itens.length) {
  const d = criar("details"), s = rotular(criar("summary"), ICONE[id] || "label", `${nome} (${conta})`);
  d.open = abertos.has(id);
  d.ontoggle = () => { d.open ? abertos.add(id) : abertos.delete(id); };
  return com(d, s, itens);
}
export function desenharBiblia() {
  if (!L.livro || $("biblia").hidden) return;
  const filtro = baixa($("filtro-biblia").value.trim()), saida = [];
  const passa = t => !filtro || baixa(t).includes(filtro);
  for (const [id, nome] of GRUPOS) {
    const itens = L.biblia.filter(x => x.categoria === id && passa([x.nome, ...(x.grafias || []), ...x.fatos.map(f => f.texto)].join(" ")));
    if (id === "evento") itens.sort((a, b) => L.livro.paginas.findIndex(p => p.arquivo === a.arquivo) - L.livro.paginas.findIndex(p => p.arquivo === b.arquivo) || a.bloco - b.bloco);
    if (itens.length) saida.push(secao(id, nome, itens.slice(0, 200).map(cartao)));
  }
  const fontes = L.fontes.filter(f => pagina(f.arquivo) && passa(f.trecho));
  if (fontes.length) saida.push(secao("fontes", "Fontes e dados", fontes.slice(0, 200).map(f => {
    const c = com(criar("div", "cartao fonte " + f.situacao), rotular(criar("b"), SINAIS[f.situacao] || "help", SITUACOES[f.situacao]), criar("p", "troca", `“${f.trecho}”`), criar("p", "motivo", f.explicacao || ""));
    for (const url of f.links || []) {
      if (!/^https?:\/\//i.test(url)) continue;
      const a = criar("a", "", new URL(url).hostname);
      a.href = url; a.target = "_blank"; a.rel = "noopener noreferrer"; a.title = url;
      c.append(a, " ");
    }
    return com(c, com(criar("div", "escolha"), irPara(f), f.situacao !== "confirmada" && botao("Eu conferi", () => {
      L.fontes = L.fontes.map(y => y === f ? {...f, situacao: "confirmada", explicacao: "Conferida pelo autor."} : y);
      mudou();
    }, "discreto sim", "check")));
  })));
  if (!saida.length) saida.push(criar("p", "motivo", filtro ? "Nada com esse nome." : "Ainda vazia. O Releia levanta nomes, siglas e datas sem usar IA. Com a IA, a camada Consistência preenche personagens, lugares e a linha do tempo."));

  const f = criar("form", "linha"), palavra = campo({nome: "palavra", rotulo: "Palavra que está certa neste livro", maxLength: 60});
  f.append(palavra, rotular(criar("button", "botao claro"), "add", "Pôr"));
  f.onsubmit = e => { e.preventDefault(); porNoDicionario(f.palavra.value); f.palavra.focus(); };
  const palavras = com(criar("div", "palavras"), L.dicionario.filter(passa).map(p => {
    const b = com(botao(p, () => { L.dicionario = L.dicionario.filter(x => x !== p); mudou(); }, ""), icone("close"));
    b.setAttribute("aria-label", `Tirar ${p} do dicionário`);
    return b;
  }));
  saida.push(secao("dicionario", "Dicionário do autor", [criar("p", "motivo", "Neologismos, regionalismos, nomes e termos que a revisão não deve apontar."), f, palavras], L.dicionario.length));
  $("fichas").replaceChildren(...saida);
}
$("levantar").onclick = levantar;
$("ficha-nova").onclick = () => editar(null);
$("filtro-biblia").oninput = desenharBiblia;
for (const e of ["mudou", "livro", "aba"]) ouvir(e, desenharBiblia);
