// Arquivo de projeto (.releia): o livro com tudo o que foi feito nele, para levar a outro computador.

import {L, guardarJa, salvos, sincronizar} from "./livro.js";
import {compactar, descompactar} from "./gaveta.js";
import {deBase64, novoId, paraBase64} from "./base.js";

const bytes = async b => paraBase64(new Uint8Array(await b.arrayBuffer()));
const passar = (dados, por) => new Response(new Blob([dados]).stream().pipeThrough(por));

export async function empacotar() {
  sincronizar();
  await guardarJa();
  const {drive, ...edicao} = salvos();
  const dados = {
    releia: 1, original: {nome: L.original.name, dados: await bytes(L.original)},
    fonte: L.fonte && {nome: L.fonte.name, dados: await bytes(L.fonte)}, ...compactar(edicao),
  };
  const r = await passar(JSON.stringify(dados), new CompressionStream("gzip")).blob();
  return new Blob([r], {type: "application/octet-stream"});
}

export async function desempacotar(arquivo) {
  // Devolve [original, guardado], como se tivesse vindo da lista de livros. Entra sempre como um livro novo.
  try {
    const d = JSON.parse(await passar(arquivo, new DecompressionStream("gzip")).text());
    if (d.releia !== 1) throw new Error();
    const abrir = x => x && new File([deBase64(x.dados)], x.nome);
    return [abrir(d.original), {...descompactar(d), drive: {}, id: novoId(), fonte: abrir(d.fonte)}];
  } catch { throw new Error("Este arquivo de projeto está estragado ou não é do Releia."); }
}
