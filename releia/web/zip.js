// Leitor mínimo de ZIP: tira as imagens de dentro do EPUB, que já está na memória da página.
const TIPOS = {jpg: "image/jpeg", jpeg: "image/jpeg", png: "image/png", gif: "image/gif", svg: "image/svg+xml", webp: "image/webp"};

export class Zip {
  constructor(bytes) {
    this.bytes = bytes;
    this.itens = new Map();
    this.urls = new Map();
    const v = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    let fim = bytes.length - 22;
    while (fim >= 0 && v.getUint32(fim, true) !== 0x06054b50) fim--;
    if (fim < 0) return;
    let p = v.getUint32(fim + 16, true);
    for (let n = v.getUint16(fim + 10, true); n > 0; n--) {
      const nome = v.getUint16(p + 28, true);
      this.itens.set(new TextDecoder().decode(bytes.subarray(p + 46, p + 46 + nome)), {
        metodo: v.getUint16(p + 10, true), tamanho: v.getUint32(p + 20, true), inicio: v.getUint32(p + 42, true),
      });
      p += 46 + nome + v.getUint16(p + 30, true) + v.getUint16(p + 32, true);
    }
    this.v = v;
  }

  async imagem(caminho) {
    const i = this.itens.get(caminho);
    if (!i) return null;
    if (!this.urls.has(caminho)) {
      const p = i.inicio + 30 + this.v.getUint16(i.inicio + 26, true) + this.v.getUint16(i.inicio + 28, true);
      let corpo = new Blob([this.bytes.subarray(p, p + i.tamanho)]).stream();
      if (i.metodo === 8) corpo = corpo.pipeThrough(new DecompressionStream("deflate-raw"));
      const dados = await new Response(corpo).arrayBuffer();
      const tipo = TIPOS[caminho.split(".").pop().toLowerCase()] || "application/octet-stream";
      if (!this.urls.has(caminho)) this.urls.set(caminho, URL.createObjectURL(new Blob([dados], {type: tipo})));
    }
    return this.urls.get(caminho);
  }

  fechar() {
    for (const u of this.urls.values()) URL.revokeObjectURL(u);
  }
}
