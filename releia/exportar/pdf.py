"""Livro em PDF diagramado: folha de rosto, sumário com páginas, cabeçalhos, hifenização e margens espelhadas."""

import io
from html import escape
from pathlib import Path

from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Flowable, Frame, Image, NextPageTemplate, PageBreak,
                                PageTemplate, Paragraph, Spacer)
from reportlab.platypus.tableofcontents import TableOfContents

from .comum import Original, alinhamento

FORMATOS = {"a5": (14.8 * cm, 21 * cm), "14x21": (14 * cm, 21 * cm), "16x23": (16 * cm, 23 * cm), "a4": (21 * cm, 29.7 * cm)}
LADOS = {"center": TA_CENTER, "right": TA_RIGHT, "left": TA_LEFT, "justify": TA_JUSTIFY}
TAGS = {"b": "b", "i": "i", "u": "u", "s": "strike", "sup": "super", "sub": "sub"}
FONTES = Path(__file__).parent / "fontes"
_letras = set()


def _fontes():
    if _letras:
        return
    for nome in ("Regular", "Italic", "Bold", "BoldItalic"):
        pdfmetrics.registerFont(TTFont("Literata-" + nome, FONTES / f"Literata-{nome}.ttf"))
    pdfmetrics.registerFontFamily("Literata-Regular", normal="Literata-Regular", bold="Literata-Bold",
                                  italic="Literata-Italic", boldItalic="Literata-BoldItalic")
    _letras.update(pdfmetrics.getFont("Literata-Regular").face.charToGlyph)


class Marco(Flowable):
    """Ponto invisível: diz ao documento que um capítulo começou aqui."""

    def __init__(self, nome, titulo):
        super().__init__()
        self.nome, self.titulo = nome, titulo

    def wrap(self, *_):
        return 0, 0

    def draw(self):
        self.canv.bookmarkPage(self.nome)
        if self.titulo:
            self.canv.addOutlineEntry(self.titulo, self.nome)


class PaginaImpar(Flowable):
    """Pula uma página em branco se for preciso para o capítulo começar à direita."""

    def wrap(self, *_):
        return 0, 0

    def draw(self):
        pass


class Livro(BaseDocTemplate):
    def __init__(self, saida, livro, tamanho, corpo):
        w, h = tamanho
        dentro, fora, topo, baixo = w * .135, w * .115, h * .105, h * .1
        super().__init__(saida, pagesize=tamanho, title=livro.ficha["title"], author=livro.ficha["creator"],
                         subject=livro.ficha["description"], lang=livro.ficha["language"], creator="Releia")
        self.livro, self.corpo, self.capitulo = livro, corpo, ""
        self.margens = dentro, fora, topo, baixo
        util = w - dentro - fora, h - topo - baixo

        def moldura(esquerda):
            return Frame(esquerda, baixo, *util, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)

        self.util = util
        self.addPageTemplates([
            PageTemplate("capa", [Frame(0, 0, w, h, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)]),
            PageTemplate("limpa", [moldura(dentro)]),
            PageTemplate("impar", [moldura(dentro)], onPageEnd=self.enfeitar, autoNextPageTemplate="par"),
            PageTemplate("par", [moldura(fora)], onPageEnd=self.enfeitar, autoNextPageTemplate="impar"),
        ])

    def beforeDocument(self):
        self.capitulo, self.abre = "", False

    def handle_flowable(self, flowables):
        if isinstance(flowables[0], PaginaImpar):
            flowables.pop(0)
            # A página atual já terminou; se a próxima for par, ela fica em branco.
            self.handle_nextPageTemplate("impar" if (self.page + 1) % 2 else "limpa")
            if (self.page + 1) % 2 == 0:
                flowables[:0] = [PageBreak(), Spacer(1, 1), NextPageTemplate("impar")]
            return
        super().handle_flowable(flowables)

    def afterFlowable(self, f):
        if isinstance(f, Marco):
            self.capitulo, self.abre = f.titulo, True
            if f.titulo:
                self.notify("TOCEntry", (0, escape(f.titulo), self.page, f.nome))

    def enfeitar(self, c, _):
        """Cabeçalho com título e capítulo, e número da página. A abertura do capítulo só leva o número."""
        w, h = self.pagesize
        dentro, fora, topo, baixo = self.margens
        direita = self.page % 2 == 1
        c.saveState()
        c.setFont("Literata-Regular", self.corpo * .82)
        c.drawCentredString((w + dentro - fora) / 2 if direita else (w + fora - dentro) / 2, baixo * .48, str(self.page))
        if not self.abre:
            c.setFont("Literata-Italic", self.corpo * .82)
            texto = (self.capitulo if direita else self.livro.ficha["title"]) or ""
            while texto and c.stringWidth(texto) > self.util[0]:
                texto = texto[:-2].rstrip() + "…" if not texto.endswith("…") else texto[:-2].rstrip() + "…"
            texto = limpo(self.livro, texto)
            y = h - topo * .62
            if direita:
                c.drawRightString(w - fora, y, texto)
            else:
                c.drawString(fora, y, texto)
        c.restoreState()
        self.abre = False


def limpo(livro, texto):
    """Tira o que a fonte do PDF não desenha e avisa, em vez de imprimir quadradinhos."""
    faltam = {c for c in texto if ord(c) not in _letras and c not in "\n\t\u00ad\u200b\u200d\ufe0f"}
    if faltam:
        livro.avisos.por(f"A fonte do PDF não tem {'este sinal' if len(faltam) == 1 else 'estes sinais'}: {' '.join(sorted(faltam))}")
    return "".join(c for c in texto if ord(c) in _letras or c in "\n\u00a0")


def _marcacao(livro, arquivo, bloco):
    saida, imagens = "", []
    for texto, estilos, link in livro.corridas(arquivo, bloco):
        if texto is None:
            imagens.extend(estilos)
            continue
        parte = escape(limpo(livro, texto)).replace("\n", "<br/>")
        for e in ("sup", "sub", "s", "u", "i", "b"):
            if e in estilos:
                parte = f"<{TAGS[e]}>{parte}</{TAGS[e]}>"
        if link:
            parte = f'<a href="{escape(link[1]) if link[0] == "url" else "#" + link[1]}">{parte}</a>'
        saida += parte
    return saida, imagens


def _imagem(livro, caminho, largura, altura):
    achada = livro.imagem(caminho)
    if not achada:
        return []
    dados, w, h = achada
    escala = min(72 / 150, largura / w, altura / h)
    im = Image(dados, w * escala, h * escala)
    im.hAlign = "CENTER"
    return [Spacer(1, 8), im, Spacer(1, 8)]


def gerar(livro: Original, pagina="a5", corpo=10.5, com_capa=True, abrir_na_direita=True) -> bytes:
    _fontes()
    saida = io.BytesIO()
    tamanho = FORMATOS[pagina]
    doc = Livro(saida, livro, tamanho, corpo)
    pt = livro.ficha["language"].lower().startswith("pt")
    texto = ParagraphStyle("texto", fontName="Literata-Regular", fontSize=corpo, leading=corpo * 1.48, alignment=TA_JUSTIFY,
                           allowWidows=0, allowOrphans=0, splitLongWords=1, hyphenationLang="pt_BR" if pt else None,
                           uriWasteReduce=.3, embeddedHyphenation=1)
    novo = lambda nome, **k: ParagraphStyle(nome, parent=texto, **k)
    titulos = {
        1: novo("h1", fontName="Literata-Bold", fontSize=corpo * 1.9, leading=corpo * 2.3, alignment=TA_LEFT, spaceBefore=corpo * 5,
                spaceAfter=corpo * 2.6, keepWithNext=1, hyphenationLang=None),
        2: novo("h2", fontName="Literata-Bold", fontSize=corpo * 1.3, leading=corpo * 1.7, alignment=TA_LEFT, spaceBefore=corpo * 1.8,
                spaceAfter=corpo * .8, keepWithNext=1, hyphenationLang=None),
        3: novo("h3", fontName="Literata-Bold", fontSize=corpo * 1.08, leading=corpo * 1.5, alignment=TA_LEFT, spaceBefore=corpo * 1.2,
                spaceAfter=corpo * .5, keepWithNext=1, hyphenationLang=None),
    }
    recuado = novo("recuado", firstLineIndent=corpo * 1.6)
    citacao = novo("citacao", leftIndent=corpo * 2, rightIndent=corpo * 1.2, fontSize=corpo * .94, spaceBefore=corpo * .5, spaceAfter=corpo * .5)
    item = novo("item", leftIndent=corpo * 1.9, bulletIndent=corpo * .5, bulletFontName="Literata-Regular", bulletFontSize=corpo)
    centro = novo("centro", alignment=TA_CENTER, hyphenationLang=None)
    largura, altura = doc.util

    fluxo = []
    if com_capa and livro.capa and (im := livro.imagem(livro.capa)):
        dados, w, h = im
        escala = min(tamanho[0] / w, tamanho[1] / h)
        capa = Image(dados, w * escala * .999, h * escala * .999)
        capa.hAlign = "CENTER"
        fluxo += [NextPageTemplate("limpa"), Spacer(1, (tamanho[1] - h * escala) / 2), capa, PageBreak(), Spacer(1, 1), PageBreak()]
    else:
        fluxo += [NextPageTemplate("limpa"), Spacer(1, 1), CondPageBreak(tamanho[1])]

    ficha = {k: escape(limpo(livro, v)) for k, v in livro.ficha.items()}
    fluxo += [Spacer(1, altura * .24),
              Paragraph(ficha["title"], novo("rosto", fontName="Literata-Bold", fontSize=corpo * 2.5, leading=corpo * 3, alignment=TA_CENTER, hyphenationLang=None)),
              Spacer(1, corpo * 2), Paragraph(ficha["creator"], novo("autor", fontSize=corpo * 1.25, leading=corpo * 1.8, alignment=TA_CENTER, hyphenationLang=None))]
    if ficha["publisher"]:
        fluxo += [Spacer(1, altura * .42), Paragraph(ficha["publisher"], centro)]
    fluxo += [PageBreak(), Spacer(1, 1), PageBreak()]

    nomeados = [c for c in livro.capitulos if c["nomeada"]]
    if len(nomeados) > 1:
        sumario = TableOfContents(dotsMinLevel=0, levelStyles=[novo("sumario", alignment=TA_LEFT, rightIndent=corpo * 2.5, spaceBefore=corpo * .55, hyphenationLang=None)])
        fluxo += [Paragraph("Sumário" if pt else "Contents", titulos[2]), Spacer(1, corpo), sumario]

    for cap in livro.capitulos:
        titulo = limpo(livro, cap["titulo"]) if cap["nomeada"] else ""
        fluxo += [PaginaImpar() if abrir_na_direita and titulo else NextPageTemplate(["impar", "par"]), PageBreak()]
        fluxo.append(Marco(livro.nomes[cap["arquivo"]], titulo))
        recuar, numero = False, 0
        for i, b in enumerate(cap["blocos"]):
            numero = numero + 1 if b.get("recipiente") == "ol" else 0
            if b["tipo"] == "imagem":
                fluxo += _imagem(livro, b["src"], largura, altura * .8)
            elif b["tipo"] == "separador":
                fluxo += [Spacer(1, corpo), Paragraph("*&nbsp;&nbsp;&nbsp;*&nbsp;&nbsp;&nbsp;*", centro), Spacer(1, corpo)]
            else:
                conteudo, imagens = _marcacao(livro, cap["arquivo"], b)
                if b["tipo"] == "titulo":
                    estilo = titulos[min(int(b["marca"][1]), 3)]
                    if i == 0:
                        # No alto da página o ReportLab ignora o espaço antes do parágrafo.
                        fluxo.append(Spacer(1, corpo * 5))
                elif b["marca"] == "li":
                    estilo = item
                elif b.get("recipiente") == "blockquote":
                    estilo = citacao
                else:
                    estilo = recuado if recuar else texto
                lado = LADOS.get(alinhamento(b))
                if lado is not None and lado != estilo.alignment:
                    estilo = ParagraphStyle(estilo.name + str(lado), parent=estilo, alignment=lado, firstLineIndent=0)
                if conteudo.strip():
                    marcador = {"bulletText": f"{numero}." if numero else "•"} if b["marca"] == "li" else {}
                    fluxo.append(Paragraph(conteudo, estilo, **marcador))
                elif not imagens:
                    fluxo.append(Spacer(1, corpo * 1.48))
                for caminho in imagens:
                    fluxo += _imagem(livro, caminho, largura, altura * .8)
            recuar = b["tipo"] == "texto"
    doc.multiBuild(fluxo)
    return saida.getvalue()
