// O texto de um bloco é uma lista de corridas: {t, m} é texto com marcas (itálico, link…);
// {br, m} é quebra de linha e {x, m} é algo que o editor preserva sem abrir. As duas últimas
// contam como um caractere. As funções nunca alteram o que recebem.

export const OBJETO = "\ufffc";
const igual = (a, b) => JSON.stringify(a) === JSON.stringify(b);
export const tamanho = c => c.t === undefined ? 1 : c.t.length;
export const total = cs => cs.reduce((s, c) => s + tamanho(c), 0);
const textos = new WeakMap();
export function textoDe(cs) {
  // As corridas nunca mudam depois de prontas, então o texto pode ficar guardado.
  if (!cs) return "";
  if (!textos.has(cs)) textos.set(cs, cs.map(c => c.t ?? (c.br ? " " : OBJETO)).join(""));
  return textos.get(cs);
}

export function juntar(...listas) {
  const saida = [];
  for (const c of listas.flat()) {
    if (c.t === "") continue;
    const ultima = saida.at(-1);
    if (ultima && c.t !== undefined && ultima.t !== undefined && igual(ultima.m, c.m)) {
      saida[saida.length - 1] = {...ultima, t: ultima.t + c.t};
    } else saida.push(c);
  }
  return saida;
}

export function fatiar(cs, inicio, fim = Infinity) {
  const saida = [];
  let p = 0;
  for (const c of cs) {
    const n = tamanho(c), a = Math.max(inicio - p, 0), b = Math.min(fim - p, n);
    if (a < b) saida.push(c.t === undefined ? c : {...c, t: c.t.slice(a, b)});
    p += n;
  }
  return saida;
}

// Agrupa espaços como o navegador e o servidor fazem.
export function normalizar(cs) {
  const saida = [];
  let espaco = true;
  for (const c of cs) {
    if (c.t === undefined) { saida.push(c); espaco = !!c.br; continue; }
    let t = c.t.replace(/[ \t\r\n\f]+/g, " ");
    if (espaco) t = t.replace(/^ /, "");
    if (!t) continue;
    espaco = t.endsWith(" ");
    saida.push({...c, t});
  }
  const juntas = juntar(saida), fim = juntas.at(-1);
  if (fim?.t !== undefined) {
    const t = fim.t.replace(/ $/, "");
    if (t) juntas[juntas.length - 1] = {...fim, t};
    else juntas.pop();
  }
  return juntas;
}

export function marcasEm(cs, pos) {
  // Marcas que um texto digitado nessa posição herda: as da letra anterior.
  const c = fatiar(cs, Math.max(0, pos - 1), Math.max(1, pos))[0];
  return c ? c.m : [];
}

export function substituir(cs, inicio, fim, novo, marcas) {
  const dentro = fatiar(cs, inicio, fim)[0];
  const m = marcas ?? (dentro ? dentro.m : marcasEm(cs, inicio));
  return juntar(fatiar(cs, 0, inicio), typeof novo === "string" ? [{t: novo, m}] : novo, fatiar(cs, fim));
}

// Tags que dizem a mesma coisa.
const FAMILIAS = {b: ["b", "strong"], i: ["i", "em"], u: ["u", "ins"], s: ["s", "strike", "del"], sup: ["sup"], sub: ["sub"], a: ["a"]};
export const familia = tag => FAMILIAS[tag] || [tag];
const tem = (c, tag) => c.m.some(x => familia(tag).includes(x.e));

export function todasTem(cs, inicio, fim, tag) {
  const dentro = fatiar(cs, inicio, fim).filter(c => c.t === undefined || c.t.trim());
  return dentro.length > 0 && dentro.every(c => tem(c, tag));
}

export function marcar(cs, inicio, fim, tag, ligar, atributos = {}) {
  const dentro = fatiar(cs, inicio, fim).map(c => {
    const m = c.m.filter(x => !familia(tag).includes(x.e));
    return {...c, m: ligar ? (tag === "a" ? [{e: tag, a: atributos}, ...m] : [...m, {e: tag, a: atributos}]) : m};
  });
  return juntar(fatiar(cs, 0, inicio), dentro, fatiar(cs, fim));
}

export const semMarcas = (cs, inicio, fim) => juntar(
  fatiar(cs, 0, inicio),
  fatiar(cs, inicio, fim).map(c => ({...c, m: c.m.filter(x => x.e === "a")})),
  fatiar(cs, fim));

// Onde um bloco foi parar depois de uma troca de k blocos por m blocos na posição n.
export function mover(bloco, {n, k, m}) {
  if (bloco < n) return bloco;
  if (bloco >= n + k) return bloco + m - k;
  if (k === m) return bloco;
  return m ? Math.min(bloco, n + m - 1) : null;
}

// Posição do trecho mais perto de onde ele estava quando a sugestão foi feita; -1 se sumiu.
export function localizar(texto, trecho, perto = 0) {
  let melhor = -1;
  for (let i = texto.indexOf(trecho); i >= 0 && trecho; i = texto.indexOf(trecho, i + 1)) {
    if (melhor < 0 || Math.abs(i - perto) < Math.abs(melhor - perto)) melhor = i;
  }
  return melhor;
}

export function relativo(de, para) {
  const a = de.split("/").slice(0, -1), b = para.split("/");
  while (a.length && b.length > 1 && a[0] === b[0]) { a.shift(); b.shift(); }
  return [...a.map(() => ".."), ...b.map(encodeURIComponent)].join("/");
}

/* ---------- comparar textos ---------- */

// Subsequência comum mais longa: pares [i, j] do que é igual nas duas listas.
function iguais(a, b) {
  let i = 0, fa = a.length, fb = b.length;
  const antes = [], depois = [];
  while (i < fa && i < fb && a[i] === b[i]) { antes.push([i, i]); i++; }
  while (fa > i && fb > i && a[fa - 1] === b[fb - 1]) { fa--; fb--; depois.unshift([fa, fb]); }
  const n = fa - i, m = fb - i;
  if (!n || !m || n * m > 4e6) return [...antes, ...depois];
  const t = Array.from({length: n + 1}, () => new Uint32Array(m + 1));
  for (let x = n - 1; x >= 0; x--) for (let y = m - 1; y >= 0; y--)
    t[x][y] = a[i + x] === b[i + y] ? t[x + 1][y + 1] + 1 : Math.max(t[x + 1][y], t[x][y + 1]);
  const meio = [];
  for (let x = 0, y = 0; x < n && y < m;) {
    if (a[i + x] === b[i + y]) meio.push([i + x++, i + y++]);
    else if (t[x + 1][y] >= t[x][y + 1]) x++;
    else y++;
  }
  return [...antes, ...meio, ...depois];
}

// Só o que muda de um texto para o outro, palavra por palavra: [{inicio, fim, novo}] sobre o velho.
export function diferencas(velho, novo) {
  const partir = t => t.match(/\s+|[\p{L}\p{N}]+(?:[-’'][\p{L}\p{N}]+)*|[^\s]/gu) || [];
  const a = partir(velho), b = partir(novo), saida = [];
  let i = 0, j = 0, p = 0;
  const fechar = (x, y) => {
    const tirado = a.slice(i, x).join(""), posto = b.slice(j, y).join("");
    if (tirado || posto) saida.push({inicio: p, fim: p + tirado.length, novo: posto});
    p += tirado.length;
  };
  for (const [x, y] of iguais(a, b)) { fechar(x, y); p += a[x].length; i = x + 1; j = y + 1; }
  fechar(a.length, b.length);
  // Duas trocas separadas só por espaço leem melhor como uma.
  return saida.reduce((l, d) => {
    const u = l.at(-1), vao = u && velho.slice(u.fim, d.inicio);
    if (u && /^\s*$/.test(vao) && (u.novo || u.fim > u.inicio) && (u.inicio < u.fim && d.inicio < d.fim))
      l[l.length - 1] = {inicio: u.inicio, fim: d.fim, novo: u.novo + vao + d.novo};
    else l.push(d);
    return l;
  }, []);
}

export function aplicarDiferencas(cs, desde, velho, novo) {
  // De trás para a frente, para uma troca não mudar a posição da outra. O que não muda guarda a formatação.
  for (const d of diferencas(velho, novo).reverse()) cs = substituir(cs, desde + d.inicio, desde + d.fim, d.novo);
  return cs;
}

// Parágrafos que mudaram entre duas versões de um capítulo: [{antes, depois}], com null onde não havia.
export function compararBlocos(a, b) {
  const saida = [];
  let i = 0, j = 0;
  const fechar = (x, y) => {
    while (i < x || j < y) saida.push({antes: i < x ? a[i++] : null, depois: j < y ? b[j++] : null});
  };
  for (const [x, y] of iguais(a, b)) { fechar(x, y); i = x + 1; j = y + 1; }
  fechar(a.length, b.length);
  return saida;
}

export function assinatura(textos) {
  let h = 2166136261;
  for (const t of textos) {
    for (let i = 0; i < t.length; i++) h = Math.imul(h ^ t.charCodeAt(i), 16777619);
    h = Math.imul(h ^ 10, 16777619);
  }
  return (h >>> 0).toString(36);
}
