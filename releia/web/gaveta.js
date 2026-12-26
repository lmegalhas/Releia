// Guarda os livros em edição no disco do computador, uma pasta para cada um. O arquivo original vai uma
// vez só: nada do que a pessoa edita passa por cima dele.

import {formulario, pedir} from "./base.js";

// As versões repetem quase as mesmas edições: cada uma entra uma vez só na tabela, e as listas guardam o número dela.
export function compactar({operacoes, versoes, ...resto}) {
  const tabela = [], numeros = new Map();
  const numero = o => { if (!numeros.has(o)) { numeros.set(o, tabela.length); tabela.push(o); } return numeros.get(o); };
  return {operacoes: operacoes.map(numero), versoes: versoes.map(v => ({...v, operacoes: v.operacoes.map(numero)})), tabela, resto};
}
export function descompactar({operacoes, versoes, tabela, resto}) {
  const lista = ns => ns.map(n => { if (!tabela[n]) throw new Error(); return tabela[n]; });
  return {...resto, operacoes: lista(operacoes), versoes: versoes.map(v => ({...v, operacoes: lista(v.operacoes)}))};
}

// O original vai na primeira gravação, que cria a pasta. Vai de novo só se a pasta sumir com o livro aberto.
let aberto = {};
export const livroAberto = (id, original, fonte, temPasta) => { aberto = {id, temPasta, arquivos: {original, ...(fonte && {fonte})}}; };

const json = x => new Blob([JSON.stringify(x)]);
let fila = Promise.resolve();
export function guardar(ficha, edicao) {
  const corpo = {ficha: json(ficha), edicao: json(compactar(edicao))}, livro = aberto;
  const mandar = extra => pedir("/api/livros", {method: "PUT", body: formulario({...corpo, ...extra})});
  // Uma gravação por vez, na ordem.
  return fila = fila.catch(() => {}).then(async () => {
    try { await mandar(livro.temPasta ? {} : livro.arquivos); }
    catch (e) {
      if (e.status !== 404) throw e;
      await mandar(livro.arquivos);
    }
    livro.temPasta = true;
  });
}
export const listar = async () => (await pedir("/api/livros")).json();
export async function pegar(id) {
  const {nomes, edicao} = await (await pedir(`/api/livros/${id}`)).json();
  const arquivo = async qual => new File([await (await pedir(`/api/livros/${id}/${qual}`)).blob()], nomes[qual]);
  const [original, fonte] = await Promise.all([arquivo("original"), nomes.fonte ? arquivo("fonte") : null]);
  return {...descompactar(edicao), id, arquivo: original, fonte, noDisco: true};
}
export const apagar = id => pedir(`/api/livros/${id}`, {method: "DELETE"});
