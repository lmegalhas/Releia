// Versões: fotos da lista de edições. Como o original nunca muda, voltar é só trocar a lista.

import * as M from "./modelo.js";
import {$, avisar, botao, com, criar, erro, janela, novoId, perguntar, plural, quando, rotular} from "./base.js";
import {L, consertar, editavel, noServidor, sincronizar, textoBloco} from "./livro.js";
import {salvarArquivo} from "./computador.js";
import {reancorar} from "./notas.js";

const MAXIMO = 60;
export function fotografar(nome, auto = true) {
  const ultima = L.versoes.at(-1);
  // Nada mudou desde a última: não repete.
  if (auto && ultima && ultima.operacoes.length === L.operacoes.length && ultima.operacoes.at(-1) === L.operacoes.at(-1)) return;
  let lista = [...L.versoes, {id: novoId(), nome, auto, hora: Date.now(), operacoes: [...L.operacoes]}];
  if (lista.length > MAXIMO) {
    const velha = lista.find(v => v.auto);
    lista = lista.filter(v => v !== velha);
  }
  L.versoes = lista;
}
// Uma rodada começa na primeira sugestão aceita e termina na revisão seguinte, na exportação ou ao fechar.
export function antesDeAceitar() {
  if (L.rodada) return;
  fotografar("Antes de aceitar sugestões");
  L.rodada = {aceitas: 0};
}
export function fecharRodada() {
  if (L.rodada?.aceitas) fotografar(`Depois de aceitar ${plural(L.rodada.aceitas, "sugestão", "sugestões")}`);
  L.rodada = null;
}

async function voltarPara(v) {
  sincronizar();
  fecharRodada();
  fotografar(`Antes de voltar para “${v.nome}”`);
  if (await noServidor([...v.operacoes], () => { L.desfeitas = []; reancorar(); })) avisar(`O livro voltou para “${v.nome}”. A versão de antes ficou guardada.`);
}

async function comparar(v, alvo) {
  alvo.replaceChildren(criar("p", "motivo", "Comparando…"));
  try {
    const antes = (await consertar(L.original, v.operacoes)).paginas, linhas = [];
    const textos = p => p.blocos.filter(editavel).map(textoBloco);
    for (const p of L.livro.paginas) {
      const a = antes.find(x => x.arquivo === p.arquivo);
      const mudancas = M.compararBlocos(a ? textos(a) : [], textos(p));
      if (!mudancas.length) continue;
      linhas.push(criar("h4", "", a ? p.titulo : `${p.titulo} (capítulo novo)`));
      for (const m of mudancas.slice(0, 60)) {
        const l = criar("p", "troca");
        if (m.antes === null) l.append(criar("ins", "", m.depois || "¶"));
        else if (m.depois === null) l.append(criar("del", "", m.antes || "¶"));
        else {
          let i = 0;
          for (const d of M.diferencas(m.antes, m.depois)) {
            const vao = m.antes.slice(i, d.inicio);
            l.append(vao.length > 90 ? (i ? vao.slice(0, 40) : "") + "…" + vao.slice(-45) : vao, criar("del", "", m.antes.slice(d.inicio, d.fim)), criar("ins", "", d.novo));
            i = d.fim;
          }
          l.append(m.antes.length - i > 60 ? m.antes.slice(i, i + 50) + "…" : m.antes.slice(i));
        }
        linhas.push(l);
      }
      if (mudancas.length > 60) linhas.push(criar("p", "motivo", `e mais ${plural(mudancas.length - 60, "parágrafo", "parágrafos")}`));
    }
    for (const a of antes) if (!L.livro.paginas.some(p => p.arquivo === a.arquivo)) linhas.push(criar("h4", "", `${a.titulo} (capítulo apagado)`));
    alvo.replaceChildren(...(linhas.length ? linhas : [criar("p", "motivo", "O texto está igual ao de agora.")]));
  } catch (e) { alvo.replaceChildren(criar("p", "erro", e.message)); }
}

export function abrirVersoes() {
  sincronizar();
  janela("Versões do livro", j => {
    const nova = botao("Guardar a versão de agora", async () => {
      const r = await perguntar("Guardar versão", [{nome: "nome", rotulo: "Nome", valor: "", dica: "Primeira revisão pronta", obrigatorio: true, maxLength: 80}], "Guardar");
      if (r) { fotografar(r.nome.trim(), false); j.redesenhar(); }
    }, "botao escuro", "bookmark_add");
    const original = {nome: "Manuscrito original", hora: null, operacoes: []};
    const lista = criar("ol", "versoes");
    for (const v of [...[...L.versoes].reverse(), original]) {
      const dif = criar("div", "comparacao"), acoes = criar("div", "escolha");
      const ver = botao("Ver o que mudou", () => {
        if (dif.childNodes.length) { dif.replaceChildren(); rotular(ver, "compare", "Ver o que mudou"); return; }
        rotular(ver, "visibility_off", "Esconder");
        comparar(v, dif);
      }, "discreto", "compare");
      acoes.append(ver, botao("Voltar para esta", () => { j.fechar(); voltarPara(v); }, "discreto", "history"));
      if (v === original) acoes.append(botao("Salvar uma cópia do original", () => salvarArquivo(L.fonte || L.original, (L.fonte || L.original).name).catch(e => erro(e.message)), "discreto", "save"));
      else acoes.append(botao("Apagar", () => { L.versoes = L.versoes.filter(x => x !== v); j.redesenhar(); }, "discreto", "delete"));
      lista.append(com(criar("li", v.auto === false || v === original ? "marcada" : ""), criar("strong", "", v.nome),
        criar("span", "motivo", v.hora ? `${quando(v.hora)}, ${plural(v.operacoes.length, "edição", "edições")}` : "Como você enviou, sem nenhuma edição. Nunca é alterado nem apagado."), acoes, dif));
    }
    return [criar("p", "", "O Releia guarda uma versão antes e outra depois de cada rodada de sugestões aceitas. Você também pode guardar as suas."), nova, lista];
  }, {classe: "larga"});
}
$("versoes").onclick = abrirVersoes;
