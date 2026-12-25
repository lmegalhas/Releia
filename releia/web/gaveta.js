// Guarda os livros em edição no próprio navegador (IndexedDB). O arquivo original fica separado e
// é gravado uma vez só: nada do que a pessoa edita passa por cima dele.
const GAVETAS = ["livros", "capas", "arquivos"];
let banco;
function abrir() {
  return banco ??= new Promise((ok, falha) => {
    const p = indexedDB.open("releia", 1);
    p.onupgradeneeded = () => GAVETAS.forEach(g => p.result.createObjectStore(g, {keyPath: "id"}));
    p.onsuccess = () => ok(p.result);
    p.onerror = () => falha(p.error);
  });
}
async function usar(modo, fazer) {
  const t = (await abrir()).transaction(GAVETAS, modo);
  return new Promise((ok, falha) => {
    const p = fazer(...GAVETAS.map(g => t.objectStore(g)));
    t.oncomplete = () => ok(Array.isArray(p) ? p.map(x => x.result) : p?.result);
    t.onerror = t.onabort = () => falha(t.error);
  });
}
export const guardarArquivo = (id, arquivo, fonte) => usar("readwrite", (l, c, a) => { a.put({id, arquivo, fonte}); });
export const guardar = (livro, capa) => usar("readwrite", (l, c) => { l.put(livro); c.put(capa); });
// A lista da tela inicial lê só as capas, sem carregar os livros.
export const listar = async () => (await usar("readonly", (_, c) => c.getAll())).sort((a, b) => b.data - a.data);
export async function pegar(id) {
  const [livro, arquivos] = await usar("readonly", (l, _, a) => [l.get(id), a.get(id)]);
  return livro && arquivos ? {...livro, ...arquivos} : null;
}
export const apagar = id => usar("readwrite", (...todas) => { todas.forEach(g => g.delete(id)); });
