"""O que PDF e Word têm em comum: a leitura do livro já limpo, bloco a bloco."""

import io
import posixpath
from urllib.parse import unquote, urlsplit

from PIL import Image

from ..epub import NS
from ..paginas import OBJETO, ler_xml, texto_de
from ..visao import capa_do_livro, montar

ESTILO = {"b": "b", "strong": "b", "i": "i", "em": "i", "cite": "i", "dfn": "i", "var": "i", "u": "u", "ins": "u",
          "s": "s", "strike": "s", "del": "s", "sup": "sup", "sub": "sub"}


class Avisos(list):
    def por(self, texto):
        if texto not in self:
            self.append(texto)


class Original:
    """O livro pronto para virar outro formato. As sugestões da revisão não chegam até aqui:
    elas vivem na tela e só entram no livro, como edição, quando o autor aceita."""

    def __init__(self, consertador):
        self.epub = consertador.epub
        self.avisos = Avisos()
        visao = montar(consertador)
        self.ficha = visao["ficha"]
        self.capa = capa_do_livro(self.epub)
        fora = {c for i, c, _ in self._itens() if "nav" in i.get("properties", "").split()}
        self.capitulos = [p for p in visao["paginas"] if p["arquivo"] not in fora and p["blocos"] and not self._so_capa(p)]
        for p in visao["paginas"]:
            if not p["legivel"]:
                self.avisos.por(f"“{p['titulo']}” não pôde ser lida e ficou de fora.")
        self.nomes = {p["arquivo"]: f"cap{n}" for n, p in enumerate(self.capitulos)}

    def _itens(self):
        return [(i, c, i.get("media-type", "")) for i, c in self.epub.itens()]

    def _so_capa(self, pagina):
        """Página que só mostra a imagem da capa."""
        uteis = [b for b in pagina["blocos"] if b["tipo"] != "texto" or texto_de(b["corridas"]).strip()]
        return bool(self.capa) and len(uteis) == 1 and uteis[0].get("src") == self.capa

    def imagem(self, caminho):
        """(PNG ou JPEG em memória, largura, altura), ou None se o formato não serve para papel."""
        dados = self.epub.arquivos.get(caminho)
        if not dados:
            self.avisos.por(f"A imagem {posixpath.basename(caminho) or 'sem nome'} não está no livro.")
            return None
        try:
            im = Image.open(io.BytesIO(dados))
            formato = im.format
            if formato not in ("PNG", "JPEG"):
                saida = io.BytesIO()
                im.convert("RGBA").save(saida, "PNG")
                dados = saida.getvalue()
            return io.BytesIO(dados), im.width, im.height
        except (OSError, ValueError, Image.DecompressionBombError):
            self.avisos.por(f"A imagem {posixpath.basename(caminho)} está em um formato que só o EPUB aceita e ficou de fora.")
            return None

    def destino(self, arquivo, href):
        """("url", endereço), ("capitulo", nome) ou None."""
        partes = urlsplit(href)
        if partes.scheme in ("http", "https", "mailto"):
            return "url", href
        if partes.scheme:
            return None
        alvo = posixpath.normpath(posixpath.join(posixpath.dirname(arquivo), unquote(partes.path))) if partes.path else arquivo
        return ("capitulo", self.nomes[alvo]) if alvo in self.nomes else None

    def corridas(self, arquivo, bloco):
        """(texto, estilos, destino do link) ou ("imagem", caminho)."""
        for c in bloco["corridas"]:
            estilos = {ESTILO[m["e"]] for m in c["m"] if m["e"] in ESTILO}
            href = next((m["a"]["href"] for m in c["m"] if m["e"] == "a" and m["a"].get("href")), None)
            link = self.destino(arquivo, href) if href else None
            if "t" in c:
                yield c["t"].replace(OBJETO, ""), estilos, link
            elif c.get("br"):
                yield "\n", estilos, link
            elif src := self._src(c["x"]):
                yield None, {posixpath.normpath(posixpath.join(posixpath.dirname(arquivo), unquote(src)))}, link

    @staticmethod
    def _src(xml):
        raiz = ler_xml(xml.encode()).getroot()
        return raiz.get("src") if raiz.tag == "{%s}img" % NS["x"] else None


def alinhamento(bloco):
    for parte in bloco.get("atributos", {}).get("style", "").split(";"):
        nome, _, valor = parte.partition(":")
        if nome.strip().lower() == "text-align":
            return valor.strip().lower()
    return ""
