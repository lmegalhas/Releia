// Arquivo de projeto (.releia): o livro com tudo o que foi feito nele, para levar a outro computador.

import {L, guardarJa, salvos, sincronizar} from "./livro.js";
import {deBase64, novoId, paraBase64} from "./base.js";

const bytes = async b => paraBase64(new Uint8Array(await b.arrayBuffer()));
const passar = (dados, por) => new Response(new Blob([dados]).stream().pipeThrough(por));

export async function empacotar() {
  sincronizar();
  await guardarJa();
  // As versões repetem quase as mesmas edições: cada uma entra uma vez só, e as listas guardam o número dela.
  const tabela = [], numeros = new Map();
  const numero = o => { if (!numeros.has(o)) { numeros.set(o, tabela.length); tabela.push(o); } return numeros.get(o); };
  const {operacoes, versoes, drive, ...resto} = salvos();
  const dados = {
    releia: 1, original: {nome: L.original.name, dados: await bytes(L.original)},
    fonte: L.fonte && {nome: L.fonte.name, dados: await bytes(L.fonte)},
    operacoes: operacoes.map(numero), versoes: versoes.map(v => ({...v, operacoes: v.operacoes.map(numero)})), tabela, resto,
  };
  const r = await passar(JSON.stringify(dados), new CompressionStream("gzip")).blob();
  return new Blob([r], {type: "application/octet-stream"});
}

export async function desempacotar(arquivo) {
  // Devolve [original, guardado], como se tivesse vindo da estante. Entra sempre como um livro novo.
  try {
    const d = JSON.parse(await passar(arquivo, new DecompressionStream("gzip")).text());
    if (d.releia !== 1) throw new Error();
    const lista = ns => ns.map(n => { if (!d.tabela[n]) throw new Error(); return d.tabela[n]; });
    const abrir = x => x && new File([deBase64(x.dados)], x.nome);
    const versoes = d.versoes.map(v => ({...v, operacoes: lista(v.operacoes)}));
    return [abrir(d.original), {...d.resto, drive: {}, id: novoId(), fonte: abrir(d.fonte), operacoes: lista(d.operacoes), versoes}];
  } catch { throw new Error("Este arquivo de projeto está estragado ou não é do Releia."); }
}
