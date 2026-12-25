"""Consertos de estrutura do EPUB. Nenhum deles reescreve o texto do autor."""

import base64
import html
import html.entities
import posixpath
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import quote

from lxml import etree

from .epub import NS, TIPO_NCX, TIPO_XHTML, Epub, ErroEpub, gravar_xml, ler_xml, resolver
from .paginas import (LISTAS, X, ErroPagina, blocos, endereco_da_imagem, limpar, por_depois, recipiente,
                      texto_de, texto_do_bloco, trocar, trocar_texto)

OPF = "{%s}" % NS["opf"]
DC = "{%s}" % NS["dc"]

TIPOS = {
    ".xhtml": TIPO_XHTML, ".html": TIPO_XHTML, ".htm": TIPO_XHTML,
    ".ncx": TIPO_NCX, ".css": "text/css", ".js": "text/javascript",
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
    ".gif": "image/gif", ".svg": "image/svg+xml", ".webp": "image/webp",
    ".ttf": "font/ttf", ".otf": "font/otf", ".woff": "font/woff", ".woff2": "font/woff2",
    ".mp3": "audio/mpeg", ".mp4": "video/mp4",
}


@dataclass
class Ocorrencia:
    tipo: str
    mensagem: str
    arquivo: str = ""
    corrigido: bool = True
    elemento: object = None  # onde está na página, quando se sabe

    def para_dict(self) -> dict:
        return {"tipo": self.tipo, "mensagem": self.mensagem,
                "arquivo": self.arquivo, "corrigido": self.corrigido}


class Consertador:
    def __init__(self, epub: Epub, idioma: str = "pt-BR"):
        self.epub = epub
        self.idioma = idioma
        self.ocorrencias: list[Ocorrencia] = []
        self.arvores: dict = {}
        self.alterados: set[str] = set()
        self.opf_alterado = False

    def anotar(self, tipo, mensagem, arquivo="", corrigido=True, elemento=None):
        self.ocorrencias.append(Ocorrencia(tipo, mensagem, arquivo, corrigido, elemento))

    def executar(self, operacoes=()) -> list[dict]:
        """Conserta o livro e reaplica, em ordem, o que a pessoa fez no editor."""
        if not self.epub.mimetype_ok:
            self.anotar("arquivo", "Identificação do formato EPUB corrigida.")
        self.manifesto()
        self.html()
        self.links()
        self.sumario()
        for op in operacoes:
            try:
                getattr(self, "op_" + op["tipo"])(op)
            except ErroPagina as e:
                raise ErroEpub("Uma edição não bate mais com o texto do livro. "
                               "Desfaça a última e tente de novo.") from e
        if operacoes:
            # As edições podem ter consertado ou quebrado links: confere tudo de novo.
            self.ocorrencias = [o for o in self.ocorrencias if o.corrigido or o.tipo != "link"]
            self.links()
        self.paragrafos()
        self.metadados()
        for caminho in self.alterados:
            self.epub.arquivos[caminho] = gravar_xml(self.arvores[caminho])
        if self.opf_alterado:
            self.epub.arquivos[self.epub.opf_caminho] = gravar_xml(self.epub.opf)
        return [o.para_dict() for o in self.ocorrencias]

    # ---------- arquivos ----------

    def procurar(self, caminho: str):
        """Acha o arquivo cujo nome só difere em maiúsculas, ou que mudou de pasta."""
        nomes = list(self.epub.arquivos)
        iguais = [n for n in nomes if n.lower() == caminho.lower()]
        if not iguais:
            base = posixpath.basename(caminho).lower()
            iguais = [n for n in nomes if posixpath.basename(n).lower() == base]
        return iguais[0] if len(iguais) == 1 else None

    def relativo(self, origem: str, destino: str) -> str:
        return quote(posixpath.relpath(destino, posixpath.dirname(origem) or "."))

    def manifesto(self):
        epub = self.epub
        declarados = {c for _, c in epub.itens()}
        for item, caminho in list(epub.itens()):
            if caminho is None or caminho in epub.arquivos:
                continue
            achado = self.procurar(caminho)
            if achado and achado not in declarados:
                item.set("href", self.relativo(epub.opf_caminho, achado))
                declarados.add(achado)
                self.anotar("arquivo", f"Endereço corrigido na lista de arquivos: {achado}", achado)
            else:
                ident = item.get("id")
                epub.manifesto.remove(item)
                for ref in epub.espinha.findall("opf:itemref", NS):
                    if ref.get("idref") == ident:
                        epub.espinha.remove(ref)
                if epub.espinha.get("toc") == ident:
                    del epub.espinha.attrib["toc"]
                self.anotar(
                    "arquivo",
                    "O ebook listava um arquivo que não existe. A referência foi retirada, "
                    "mas confira se não falta conteúdo.", caminho)
            self.opf_alterado = True

        for nome in epub.arquivos:
            if nome == "mimetype" or nome.startswith("META-INF/") or nome in declarados:
                continue
            ext = posixpath.splitext(nome)[1].lower()
            if ext not in TIPOS:
                continue
            self.adicionar_item(nome, TIPOS[ext])
            if TIPOS[ext] == TIPO_XHTML:
                self.anotar("arquivo", "Página presente no ebook, mas fora da ordem de leitura. "
                            "Confira se ela deveria aparecer.", nome, corrigido=False)
            else:
                self.anotar("arquivo", "Arquivo não declarado foi incluído na lista.", nome)

    def adicionar_item(self, caminho, tipo, **attrs):
        usados = set(self.epub.opf.xpath("//@id"))
        n = 1
        while f"releia-{n}" in usados:
            n += 1
        item = etree.SubElement(self.epub.manifesto, OPF + "item")
        item.set("id", f"releia-{n}")
        item.set("href", self.relativo(self.epub.opf_caminho, caminho))
        item.set("media-type", tipo)
        for k, v in attrs.items():
            item.set(k, v)
        self.opf_alterado = True
        return item

    # ---------- HTML ----------

    def html(self):
        for caminho in self.epub.documentos():
            dados = self.epub.arquivos[caminho]
            try:
                self.arvores[caminho] = ler_xml(dados)
                continue
            except etree.XMLSyntaxError:
                pass
            arvore = reparar_html(dados)
            if arvore is None:
                self.anotar("html", "Página com código inválido. O conserto automático perderia "
                            "texto, então ela ficou como estava.", caminho, corrigido=False)
                continue
            self.arvores[caminho] = arvore
            self.alterados.add(caminho)
            self.anotar("html", "Código inválido da página corrigido, sem perda de texto.", caminho)

    # ---------- links ----------

    def ancoras(self, caminho):
        arvore = self.arvores.get(caminho)
        if arvore is None:
            return None
        return set(arvore.xpath("//@id")) | set(arvore.xpath("//x:a/@name", namespaces=NS))

    def corrigir_href(self, origem, href):
        """Devolve (novo href, motivo). Novo href None: não há conserto seguro."""
        destino, fragmento = resolver(origem, href)
        if destino is None:
            return href, ""
        frag = "#" + quote(fragmento) if fragmento else ""
        if destino not in self.epub.arquivos:
            achado = self.procurar(destino)
            if not achado:
                return None, "o destino não existe"
            href, destino = self.relativo(origem, achado) + frag, achado
            motivo = "endereço corrigido"
        else:
            motivo = ""
        ids = self.ancoras(destino) if fragmento else None
        if ids is not None and fragmento not in ids:
            if destino == origem:
                return None, "o ponto indicado na página não existe"
            return href.split("#")[0], "agora leva ao início da página de destino"
        return href, motivo

    def links(self):
        for caminho, arvore in self.arvores.items():
            for el in arvore.iter(X + "a", X + "img", X + "link"):
                attr = "src" if el.tag == X + "img" else "href"
                href = el.get(attr)
                if href:
                    self.aplicar_link(el, attr, href, caminho, caminho)

    def aplicar_link(self, el, attr, href, origem, arquivo):
        novo, motivo = self.corrigir_href(origem, href)
        imagem = el.tag == X + "img"
        if novo is None:
            self.anotar("link", f"{'Imagem' if imagem else 'Link'} sem destino ({href}): {motivo}.", arquivo, corrigido=False, elemento=el)
            return False
        if novo != href:
            el.set(attr, novo)
            self.alterados.add(arquivo)
            self.anotar("link", f"{'Imagem corrigida' if imagem else 'Link corrigido'} ({href}): {motivo}.", arquivo, elemento=el)
        return True

    # ---------- sumário ----------

    def sumario(self):
        nav = ncx = None
        for item, caminho in self.epub.itens():
            if "nav" in item.get("properties", "").split():
                nav = caminho
            if item.get("media-type") == TIPO_NCX:
                ncx = (item, caminho)

        if ncx:
            item, caminho = ncx
            try:
                arvore = self.arvores[caminho] = ler_xml(self.epub.arquivos[caminho])
                for el in arvore.iter("{%s}content" % NS["ncx"]):
                    self.aplicar_link(el, "src", el.get("src", ""), caminho, caminho)
                if self.epub.espinha.get("toc") != item.get("id"):
                    self.epub.espinha.set("toc", item.get("id"))
                    self.opf_alterado = True
                    self.anotar("sumario", "O sumário existia, mas não estava ligado ao livro.", caminho)
                tem_ncx = bool(arvore.xpath("//ncx:navPoint", namespaces=NS))
            except etree.XMLSyntaxError:
                tem_ncx = False
        else:
            tem_ncx = False

        if self.epub.versao == 3:
            arvore = self.arvores.get(nav)
            if nav and arvore is None:
                return  # página ilegível, já avisada
            if arvore is None or not arvore.xpath(
                "//x:nav[contains(concat(' ',@ops:type,' '),' toc ')]//x:a", namespaces=NS
            ):
                self.criar_nav(nav)
        elif not tem_ncx:
            self.criar_ncx(ncx)

    def capitulos(self, ignorar=None):
        """Lista (título, caminho), um por página que tenha título."""
        lista = []
        for caminho in self.epub.ordem_de_leitura():
            arvore = self.arvores.get(caminho)
            if arvore is None or caminho == ignorar:
                continue
            for el in arvore.iter(X + "h1", X + "h2", X + "h3"):
                texto = texto_do_bloco(el)
                if texto:
                    lista.append((texto, caminho))
                    break
        if not lista:
            paginas = [c for c in self.epub.ordem_de_leitura() if c != ignorar]
            lista = [(f"Parte {n}", c) for n, c in enumerate(paginas, 1)]
        return lista

    def caminho_novo(self, nome, ext):
        pasta = posixpath.dirname(self.epub.opf_caminho)
        n = ""
        while posixpath.join(pasta, f"{nome}{n}{ext}") in self.epub.arquivos:
            n = (n or 1) + 1
        return posixpath.join(pasta, f"{nome}{n}{ext}")

    def criar_nav(self, existente):
        capitulos = self.capitulos(ignorar=existente)
        if not capitulos:
            return
        if existente:
            # A página pode ter outro conteúdo: o sumário entra, nada sai.
            arvore = self.arvores[existente]
            corpo = arvore.getroot().find("x:body", NS)
            if corpo is None:
                return
            for velho in corpo.xpath(".//x:nav[@ops:type='toc']", namespaces=NS):
                if not "".join(velho.itertext()).strip():
                    velho.getparent().remove(velho)
            caminho = existente
        else:
            caminho = self.caminho_novo("sumario", ".xhtml")
            raiz = etree.Element(X + "html", nsmap={None: NS["x"], "epub": NS["ops"]})
            cabeca = etree.SubElement(raiz, X + "head")
            etree.SubElement(cabeca, X + "title").text = "Sumário"
            corpo = etree.SubElement(raiz, X + "body")
            self.arvores[caminho] = raiz.getroottree()
            self.adicionar_item(caminho, TIPO_XHTML, properties="nav")
        nav = etree.SubElement(corpo, X + "nav")
        nav.set("{%s}type" % NS["ops"], "toc")
        etree.SubElement(nav, X + "h1").text = "Sumário"
        ol = etree.SubElement(nav, X + "ol")
        for titulo, destino in capitulos:
            a = etree.SubElement(etree.SubElement(ol, X + "li"), X + "a")
            a.set("href", self.relativo(caminho, destino))
            a.text = titulo
        self.alterados.add(caminho)
        self.anotar("sumario", f"Sumário criado com {len(capitulos)} entradas.", caminho)

    def criar_ncx(self, existente):
        capitulos = self.capitulos()
        if not capitulos:
            return
        if existente:
            item, caminho = existente
        else:
            caminho = self.caminho_novo("toc", ".ncx")
            item = self.adicionar_item(caminho, TIPO_NCX)
        N = "{%s}" % NS["ncx"]
        raiz = etree.Element(N + "ncx", nsmap={None: NS["ncx"]}, version="2005-1")
        cabeca = etree.SubElement(raiz, N + "head")
        self.uid_ncx = etree.SubElement(cabeca, N + "meta", name="dtb:uid", content="")
        titulo = etree.SubElement(raiz, N + "docTitle")
        etree.SubElement(titulo, N + "text").text = "Sumário"
        mapa = etree.SubElement(raiz, N + "navMap")
        for n, (texto, destino) in enumerate(capitulos, 1):
            ponto = etree.SubElement(mapa, N + "navPoint", id=f"p{n}", playOrder=str(n))
            rotulo = etree.SubElement(ponto, N + "navLabel")
            etree.SubElement(rotulo, N + "text").text = texto
            etree.SubElement(ponto, N + "content", src=self.relativo(caminho, destino))
        self.arvores[caminho] = raiz.getroottree()
        self.alterados.add(caminho)
        self.epub.espinha.set("toc", item.get("id"))
        self.opf_alterado = True
        self.anotar("sumario", f"Sumário criado com {len(capitulos)} entradas.", caminho)

    # ---------- edições ----------

    def pagina(self, op):
        arvore = self.arvores.get(op["arquivo"])
        if arvore is None or op["arquivo"] not in self.epub.documentos():
            raise ErroPagina("Página inexistente.")
        self.alterados.add(op["arquivo"])
        return arvore

    def op_trocar(self, op):
        arvore = self.pagina(op)
        antes, depois = op["antes"], op["depois"]
        trocar(arvore, op["bloco"], antes, depois)
        if antes[0]["tipo"] == "titulo" and depois and "corridas" in depois[0]:
            velho, novo = (limpar(texto_de(b[0]["corridas"])) for b in (antes, depois))
            if novo and velho != novo:
                self.renomear_no_sumario(op["arquivo"], velho, novo)

    def op_ficha(self, op):
        campo, valor = op["campo"], limpar(op["valor"])
        if (not valor and campo in ("title", "language")) or (campo == "language" and not IDIOMA.fullmatch(valor)):
            raise ErroEpub("Um dado da ficha do livro ficou inválido.")
        meta = self.garantir_metadados()
        existentes = meta.findall(DC + campo)
        if not valor:
            for el in existentes:
                meta.remove(el)
        else:
            el = existentes[0] if existentes else etree.SubElement(meta, DC + campo)
            el.text = valor
        self.opf_alterado = True

    # imagens

    def guardar_imagem(self, dados64, nome="imagem"):
        try:
            dados = base64.b64decode(dados64, validate=True)
        except ValueError as e:
            raise ErroEpub("A imagem enviada está corrompida.") from e
        tipo = next(((t, x) for inicio, t, x in ASSINATURAS if dados.startswith(inicio)), None)
        if not tipo:
            raise ErroEpub("Use uma imagem JPG, PNG ou GIF.")
        caminho = self.caminho_novo(nome, tipo[1])
        self.epub.arquivos[caminho] = dados
        return caminho, self.adicionar_item(caminho, tipo[0])

    def op_imagem(self, op):
        arvore = self.pagina(op)
        lista, elementos = blocos(arvore)
        if op["bloco"] >= len(lista):
            raise ErroPagina("Bloco inexistente.")
        el = elementos[op["bloco"]]
        if op["modo"] == "alt":
            if el.tag != X + "img":
                raise ErroPagina("Não é uma imagem.")
            el.set("alt", limpar(op["alt"]))
            return
        caminho, _ = self.guardar_imagem(op["dados"])
        href = self.relativo(op["arquivo"], caminho)
        if op["modo"] == "trocar":
            alvo, attr = endereco_da_imagem(el) if lista[op["bloco"]]["tipo"] == "imagem" else (None, "")
            if alvo is None:
                raise ErroPagina("Não é uma imagem.")
            alvo.set(attr, href)
            for medida in ("width", "height"):  # as da imagem antiga distorceriam a nova
                if el.tag == X + "img":
                    alvo.attrib.pop(medida, None)
            return
        # A imagem nova fica num parágrafo próprio, depois do bloco indicado.
        while el.getparent().tag != X + "body" and el.tag not in (X + "p",):
            el = el.getparent()
        while recipiente(el) or el.getparent().tag in LISTAS:
            el = el.getparent()
        p = etree.Element(X + "p")
        etree.SubElement(p, X + "img", src=href, alt=limpar(op["alt"]))
        por_depois(el, p)

    def op_capa(self, op):
        epub = self.epub
        antiga = next((c for i, c in epub.itens() if "cover-image" in i.get("properties", "").split()), None)
        if antiga is None:
            ids = epub.opf.xpath("//opf:meta[@name='cover']/@content", namespaces=NS)
            antiga = next((c for i, c in epub.itens() if i.get("id") in ids), None)
        caminho, item = self.guardar_imagem(op["dados"], "capa")
        for i, _ in epub.itens():
            sobra = [p for p in i.get("properties", "").split() if p != "cover-image"]
            if sobra:
                i.set("properties", " ".join(sobra))
            else:
                i.attrib.pop("properties", None)
        if epub.versao == 3:
            item.set("properties", "cover-image")
        meta = self.garantir_metadados()
        for m in meta.findall(OPF + "meta"):
            if m.get("name") == "cover":
                meta.remove(m)
        etree.SubElement(meta, OPF + "meta", name="cover", content=item.get("id"))
        if not antiga:
            return
        for pagina in epub.documentos():
            for el in self.arvores[pagina].iter(X + "img", "{http://www.w3.org/2000/svg}svg") if pagina in self.arvores else ():
                alvo, attr = endereco_da_imagem(el)
                if alvo is not None and resolver(pagina, alvo.get(attr, ""))[0] == antiga:
                    alvo.set(attr, self.relativo(pagina, caminho))
                    self.alterados.add(pagina)

    # capítulos

    def refs(self):
        por_id = {i.get("id"): c for i, c in self.epub.itens()}
        return [(r, por_id.get(r.get("idref"))) for r in self.epub.espinha.findall("opf:itemref", NS)]

    def op_capitulo_novo(self, op):
        caminho = self.caminho_novo("capitulo", ".xhtml")
        titulo = limpar(op["titulo"]) or "Novo capítulo"
        raiz = etree.Element(X + "html", nsmap={None: NS["x"]})
        cabeca = etree.SubElement(raiz, X + "head")
        etree.SubElement(cabeca, X + "title").text = titulo
        vizinho = op["depois_de"]
        refs = self.refs()
        if vizinho is not None and vizinho not in [c for _, c in refs]:
            raise ErroPagina("Página inexistente.")
        modelo = vizinho or next((c for _, c in refs), None)
        if modelo in self.arvores:  # usa o mesmo visual do capítulo ao lado
            for link in self.arvores[modelo].iter(X + "link"):
                destino = resolver(modelo, link.get("href", ""))[0]
                if link.get("rel") == "stylesheet" and destino:
                    etree.SubElement(cabeca, X + "link", rel="stylesheet", type="text/css",
                                     href=self.relativo(caminho, destino))
        corpo = etree.SubElement(raiz, X + "body")
        etree.SubElement(corpo, X + "h1").text = titulo
        for texto in op["paragrafos"] or [""]:
            etree.SubElement(corpo, X + "p").text = limpar(texto) or None
        self.arvores[caminho] = raiz.getroottree()
        self.epub.arquivos[caminho] = b""
        self.alterados.add(caminho)
        item = self.adicionar_item(caminho, TIPO_XHTML)
        ref = etree.Element(OPF + "itemref", idref=item.get("id"))
        anterior = next((r for r, c in refs if c == vizinho), None) if vizinho else None
        if anterior is not None:
            anterior.addnext(ref)
        else:
            self.epub.espinha.insert(0, ref)
        for lista, entradas in self.listas_do_sumario():
            achada = next((e for e, destino, _ in reversed(entradas) if destino == vizinho), None)
            self.inserir_no_sumario(lista, achada, vizinho is None, caminho, titulo)

    def op_capitulo_apagar(self, op):
        self.pagina(op)
        if len(self.epub.ordem_de_leitura()) < 2:
            raise ErroEpub("O livro precisa ter pelo menos um capítulo.")
        caminho = op["arquivo"]
        item = next(i for i, c in self.epub.itens() if c == caminho)
        for ref, c in self.refs():
            if c == caminho:
                self.epub.espinha.remove(ref)
        self.opf_alterado = True
        if "nav" in item.get("properties", "").split():
            return  # o sumário sai da leitura, mas o arquivo é obrigatório
        self.epub.manifesto.remove(item)
        guia = self.epub.opf.getroot().find("opf:guide", NS)
        for g in list(guia) if guia is not None else ():
            if resolver(self.epub.opf_caminho, g.get("href", ""))[0] == caminho:
                guia.remove(g)
        if guia is not None and not len(guia):
            guia.getparent().remove(guia)
        for _, entradas in self.listas_do_sumario():
            for entrada, destino, _ in entradas:
                if destino == caminho:
                    filhos = entrada.findall(entrada.tag) or entrada.findall(X + "ol/" + X + "li")
                    for filho in filhos:
                        entrada.addprevious(filho)
                    remover_entrada(entrada)
        self.numerar_ncx()
        del self.arvores[caminho], self.epub.arquivos[caminho]
        self.ocorrencias = [o for o in self.ocorrencias if o.arquivo != caminho]
        self.alterados.discard(caminho)

    def op_capitulo_mover(self, op):
        self.pagina(op)
        refs = self.refs()
        ref = next((r for r, c in refs if c == op["arquivo"]), None)
        alvo = next((r for r, c in refs if c == op["depois_de"]), None)
        if ref is None or ref is alvo or (op["depois_de"] is not None and alvo is None):
            raise ErroPagina("Página inexistente.")
        if alvo is None:
            self.epub.espinha.insert(0, ref)
        else:
            alvo.addnext(ref)
        self.opf_alterado = True
        for _, entradas in self.listas_do_sumario():
            minha = next((e for e, d, _ in entradas if d == op["arquivo"]), None)
            outra = next((e for e, d, _ in reversed(entradas) if d == op["depois_de"]), None)
            if minha is None:
                continue
            if op["depois_de"] is None:
                primeira = entradas[0][0]
                if primeira is not minha and primeira.getparent() is minha.getparent():
                    primeira.addprevious(minha)
            elif outra is not None and outra.getparent() is minha.getparent():
                outra.addnext(minha)
        self.numerar_ncx()

    # sumário

    def listas_do_sumario(self):
        """Para cada sumário do livro: (caminho, [(entrada, destino, elemento do título)])."""
        saida = []
        for item, caminho in self.epub.itens():
            arvore = self.arvores.get(caminho)
            if arvore is None:
                continue
            if item.get("media-type") == TIPO_NCX:
                pontos = arvore.xpath("//ncx:navPoint", namespaces=NS)
                saida.append((caminho, [
                    (p, resolver(caminho, (p.xpath("ncx:content/@src", namespaces=NS) or [""])[0])[0],
                     p.find("ncx:navLabel/ncx:text", NS)) for p in pontos]))
            elif "nav" in item.get("properties", "").split():
                links = arvore.xpath("//x:nav[contains(concat(' ',@ops:type,' '),' toc ')]//x:li/x:a", namespaces=NS)
                saida.append((caminho, [(a.getparent(), resolver(caminho, a.get("href", ""))[0], a) for a in links]))
        return saida

    def renomear_no_sumario(self, arquivo, velho, novo):
        for caminho, entradas in self.listas_do_sumario():
            for _, destino, titulo in entradas:
                if destino != arquivo or titulo is None:
                    continue
                if titulo.tag == X + "a" and texto_do_bloco(titulo) == velho:
                    trocar_texto(titulo, novo)
                elif titulo.tag != X + "a" and limpar(titulo.text or "") == velho:
                    titulo.text = novo
                else:
                    continue
                self.alterados.add(caminho)

    def inserir_no_sumario(self, sumario, vizinha, no_inicio, destino, titulo):
        arvore = self.arvores[sumario]
        ncx = arvore.getroot().tag == "{%s}ncx" % NS["ncx"]
        href = self.relativo(sumario, destino)
        if ncx:
            N = "{%s}" % NS["ncx"]
            pai = arvore.getroot().find(N + "navMap")
            usados, n = set(arvore.xpath("//@id")), 1
            while f"releia-{n}" in usados:
                n += 1
            nova = etree.Element(N + "navPoint", id=f"releia-{n}", playOrder="0")
            etree.SubElement(etree.SubElement(nova, N + "navLabel"), N + "text").text = titulo
            etree.SubElement(nova, N + "content", src=href)
        else:
            pai = arvore.xpath("//x:nav[contains(concat(' ',@ops:type,' '),' toc ')]/x:ol", namespaces=NS)
            pai = pai[0] if pai else None
            nova = etree.Element(X + "li")
            etree.SubElement(nova, X + "a", href=href).text = titulo
        if pai is None:
            return
        if vizinha is not None:
            vizinha.addnext(nova)
        elif no_inicio:
            pai.insert(0, nova)
        else:
            pai.append(nova)
        self.alterados.add(sumario)
        self.numerar_ncx()

    def numerar_ncx(self):
        for caminho, _ in self.listas_do_sumario():
            self.alterados.add(caminho)
            for n, ponto in enumerate(self.arvores[caminho].xpath("//ncx:navPoint", namespaces=NS), 1):
                ponto.set("playOrder", str(n))

    # ---------- parágrafos ----------

    def paragrafos(self):
        for caminho in self.epub.ordem_de_leitura():
            arvore = self.arvores.get(caminho)
            for p in arvore.iter(X + "p") if arvore is not None else ():
                prox = p.getnext()
                if prox is not None and parece_cortado(p, prox):
                    fim, inicio = texto_do_bloco(p).split()[-3:], texto_do_bloco(prox).split()[:3]
                    self.anotar("paragrafo", "Parágrafo que parece cortado no meio: "
                                f"“…{' '.join(fim)} ¶ {' '.join(inicio)}…”", caminho, corrigido=False, elemento=p)

    # ---------- metadados ----------

    def garantir_metadados(self):
        meta = self.epub.metadados
        if meta is None:
            meta = etree.Element(OPF + "metadata", nsmap={"dc": NS["dc"]})
            self.epub.opf.getroot().insert(0, meta)
            self.opf_alterado = True
        return meta

    def metadados(self):
        raiz = self.epub.opf.getroot()
        meta = self.garantir_metadados()

        def preencher(nome, valor, aviso):
            existentes = meta.findall(DC + nome)
            for el in existentes:
                if (el.text or "").strip():
                    return el
            el = existentes[0] if existentes else etree.SubElement(meta, DC + nome)
            el.text = valor
            self.opf_alterado = True
            self.anotar("metadado", aviso, self.epub.opf_caminho)
            return el

        preencher("title", "Sem título", "O livro não tinha título. Ficou “Sem título”: escreva o certo na ficha.")
        preencher("language", self.idioma, f"O idioma não estava informado. Foi definido como {self.idioma}.")
        ident = preencher("identifier", f"urn:uuid:{uuid.uuid4()}", "O livro não tinha identificador. Foi criado um.")

        alvo = raiz.get("unique-identifier")
        ids = {e.get("id"): e for e in meta.findall(DC + "identifier") if (e.text or "").strip()}
        if alvo not in ids:
            if not ident.get("id"):
                usados = set(self.epub.opf.xpath("//@id"))
                nome = "releia-id"
                while nome in usados:
                    nome += "x"
                ident.set("id", nome)
            raiz.set("unique-identifier", ident.get("id"))
            self.opf_alterado = True
            self.anotar("metadado", "O identificador principal do livro foi ligado corretamente.",
                        self.epub.opf_caminho)
        else:
            ident = ids[alvo]
        if hasattr(self, "uid_ncx"):
            self.uid_ncx.set("content", ident.text.strip())

        if self.epub.versao == 3 and (self.opf_alterado or self.alterados):
            datas = [m for m in meta.findall(OPF + "meta")
                     if m.get("property") == "dcterms:modified" and not m.get("refines")]
            data = datas[0] if datas else etree.SubElement(meta, OPF + "meta", property="dcterms:modified")
            data.text = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            self.opf_alterado = True


# ---------- funções auxiliares ----------

ASSINATURAS = [(b"\xff\xd8\xff", "image/jpeg", ".jpg"), (b"\x89PNG\r\n\x1a\n", "image/png", ".png"),
               (b"GIF8", "image/gif", ".gif")]
IDIOMA = re.compile(r"[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*")
ENTIDADE = re.compile(r"&(#\d+;|#[xX][0-9a-fA-F]+;|[A-Za-z][A-Za-z0-9]*;)?")
XML_BASICAS = {"amp;", "lt;", "gt;", "quot;", "apos;"}
VAZIAS = re.compile(r"<(br|hr|img|meta|link|input|col|wbr)\b((?:[^>\"']|\"[^\"]*\"|'[^']*')*?)\s*/?>", re.I)


def _entidade(m):
    nome = m.group(1)
    if nome is None:
        return "&amp;"
    if nome.startswith("#") or nome in XML_BASICAS:
        return m.group(0)
    return html.unescape(m.group(0)) if nome in html.entities.html5 else "&amp;" + nome


def so_texto(codigo: str) -> str:
    """Texto visível sem espaços, para comparar o antes e o depois."""
    codigo = re.sub(r"<!--.*?-->|<\?.*?\?>|<!DOCTYPE[^>]*>", "", codigo, flags=re.S | re.I)
    codigo = re.sub(r"</?[A-Za-z][^>]*>", "", codigo)
    return "".join(html.unescape(codigo).split())


def reparar_html(dados: bytes):
    """Repara XHTML inválido. Devolve None se algum texto se perderia."""
    declarada = re.match(rb"\s*<\?xml[^>]*encoding=[\"']([\w.-]+)", dados)
    codigo = None
    for enc in ("utf-8-sig", declarada.group(1).decode() if declarada else "", "cp1252"):
        try:
            codigo = dados.decode(enc) if enc else None
        except (UnicodeDecodeError, LookupError):
            continue
        if codigo is not None:
            break
    if codigo is None:
        return None
    codigo = re.sub(r"^\s*<\?xml.*?\?>\s*", "", codigo, flags=re.S)
    codigo = VAZIAS.sub(r"<\1\2/>", ENTIDADE.sub(_entidade, codigo))
    antes = so_texto(codigo)
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, recover=True)
    try:
        raiz = etree.fromstring(codigo.encode(), parser)
    except etree.XMLSyntaxError:
        return None
    if raiz is None or raiz.tag != X + "html":
        return None
    arvore = raiz.getroottree()
    corpos = raiz.findall("x:body", NS)
    if len(corpos) != 1 or so_texto(etree.tostring(arvore, encoding="unicode")) != antes:
        return None
    return arvore


def parece_cortado(p, prox) -> bool:
    if prox.tag != X + "p" or (p.tail or "").strip() or p.get("class") != prox.get("class"):
        return False
    if prox.get("id") or p.find(".//" + X + "br") is not None or prox.find(".//" + X + "br") is not None:
        return False
    a, b = "".join(p.itertext()).strip(), "".join(prox.itertext()).strip()
    # Linhas curtas costumam ser versos, listas ou endereços.
    return len(a) >= 40 and bool(b) and (a[-1].islower() or a[-1] == ",") and b[0].islower()


def remover_entrada(entrada):
    pai = entrada.getparent()
    pai.remove(entrada)
    # Lista vazia é inválida: some junto com o item que a continha, se ele não tiver título.
    if pai.tag == X + "ol" and not len(pai) and pai.getparent().tag == X + "li":
        pai.getparent().remove(pai)


def consertar(dados: bytes, operacoes=()) -> tuple[bytes, list[dict]]:
    epub = Epub(dados)
    ocorrencias = Consertador(epub).executar(operacoes)
    return epub.salvar(), ocorrencias
