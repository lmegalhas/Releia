"""Livro em Word (.docx), com estilos de verdade para abrir no Word, LibreOffice ou Google Docs."""

import io

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from .comum import Original, alinhamento

LADOS = {"center": WD_ALIGN_PARAGRAPH.CENTER, "right": WD_ALIGN_PARAGRAPH.RIGHT, "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
         "left": WD_ALIGN_PARAGRAPH.LEFT}
FONTE = "Georgia"


def _el(tag, **atributos):
    e = OxmlElement(tag)
    for nome, valor in atributos.items():
        e.set(qn("w:" + nome), str(valor))
    return e


def _campo(paragrafo, codigo):
    for tipo in ("begin", None, "end"):
        r = paragrafo.add_run()._r
        if tipo:
            r.append(_el("w:fldChar", fldCharType=tipo))
        else:
            t = OxmlElement("w:instrText")
            t.text = codigo
            r.append(t)


def _estilos(doc, idioma):
    normal = doc.styles["Normal"]
    normal.font.name, normal.font.size = FONTE, Pt(12)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONTE)
    normal.element.rPr.append(_el("w:lang", val=idioma))
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.space_after = Pt(0)
    normal.paragraph_format.widow_control = True
    for nome, corpo, antes, depois in (("Title", 28, 0, 12), ("Heading 1", 20, 48, 24), ("Heading 2", 15, 24, 10), ("Heading 3", 13, 18, 8)):
        e = doc.styles[nome]
        e.font.name, e.font.size, e.font.color.rgb = FONTE, Pt(corpo), RGBColor(0, 0, 0)
        for a in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
            e.element.rPr.rFonts.attrib.pop(qn("w:" + a), None)
        e.paragraph_format.space_before, e.paragraph_format.space_after = Pt(antes), Pt(depois)
        e.paragraph_format.line_spacing = 1.15
    borda = doc.styles["Title"].element.find(qn("w:pPr") + "/" + qn("w:pBdr"))
    if borda is not None:
        borda.getparent().remove(borda)


def _numeracao(doc):
    """Uma lista numerada nova, que recomeça do 1."""
    raiz = doc.part.numbering_part.element
    abstrato = doc.styles["List Number"].element.pPr.numPr.numId.val
    base = next(n for n in raiz.num_lst if n.numId == abstrato).abstractNumId.val
    num = raiz.add_num(base)
    num.add_lvlOverride(ilvl=0).add_startOverride(1)
    return num.numId


def _link(paragrafo, destino):
    h = OxmlElement("w:hyperlink")
    especie, alvo = destino
    if especie == "url":
        h.set(qn("r:id"), paragrafo.part.relate_to(
            alvo, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True))
    else:
        h.set(qn("w:anchor"), alvo)
    paragrafo._p.append(h)
    return h


def _escrever(livro, arquivo, bloco, paragrafo, largura):
    for texto, estilos, link in livro.corridas(arquivo, bloco):
        if texto is None:
            if im := livro.imagem(*estilos):
                dados, w, _ = im
                paragrafo.add_run().add_picture(dados, width=min(Cm(w * 2.54 / 150), largura))
            continue
        for i, parte in enumerate(texto.split("\n")):
            r = paragrafo.add_run()
            if i:
                r.add_break()
            r.add_text(parte)
            f = r.font
            f.bold, f.italic, f.underline = "b" in estilos or None, "i" in estilos or None, "u" in estilos or None
            f.strike, f.superscript, f.subscript = "s" in estilos or None, "sup" in estilos or None, "sub" in estilos or None
            if link:
                f.underline = True
                _link(paragrafo, link).append(r._r)


def gerar(livro: Original) -> bytes:
    doc = Document()
    idioma = livro.ficha["language"] or "pt-BR"
    _estilos(doc, idioma)
    secao = doc.sections[0]
    secao.page_width, secao.page_height = Cm(21), Cm(29.7)
    secao.left_margin = secao.right_margin = Cm(3)
    secao.top_margin = secao.bottom_margin = Cm(2.5)
    secao.different_first_page_header_footer = True
    largura = secao.page_width - secao.left_margin - secao.right_margin
    pe = secao.footer.paragraphs[0]
    pe.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _campo(pe, "PAGE")

    p = doc.core_properties
    p.title, p.author, p.language, p.comments = livro.ficha["title"], livro.ficha["creator"], idioma, ""

    titulo = doc.add_paragraph(livro.ficha["title"], style="Title")
    titulo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    titulo.paragraph_format.space_before = Cm(7)
    if livro.ficha["creator"]:
        doc.add_paragraph(livro.ficha["creator"]).alignment = WD_ALIGN_PARAGRAPH.CENTER

    for n, cap in enumerate(livro.capitulos):
        numeracao, recuar = None, False
        for i, b in enumerate(cap["blocos"]):
            if b["tipo"] == "imagem":
                par = doc.add_paragraph()
                par.alignment = WD_ALIGN_PARAGRAPH.CENTER
                if im := livro.imagem(b["src"]):
                    dados, w, h = im
                    foto = par.add_run().add_picture(dados, width=min(Cm(w * 2.54 / 150), largura))
                    if foto.height > (alto := Cm(20)):
                        foto.width, foto.height = int(foto.width * alto / foto.height), alto
                    foto._inline.docPr.set("descr", b["alt"])
            elif b["tipo"] == "separador":
                par = doc.add_paragraph("* * *")
                par.alignment = WD_ALIGN_PARAGRAPH.CENTER
                par.paragraph_format.space_before = par.paragraph_format.space_after = Pt(12)
            else:
                estilo, numerada = "Normal", b.get("recipiente") == "ol"
                if b["tipo"] == "titulo":
                    estilo = f"Heading {min(int(b['marca'][1]), 3)}"
                elif b["marca"] == "li":
                    estilo = "List Number" if numerada else "List Bullet"
                elif b.get("recipiente") == "blockquote":
                    estilo = "Quote"
                par = doc.add_paragraph(style=estilo)
                if numerada:
                    numeracao = numeracao or _numeracao(doc)
                    par._p.get_or_add_pPr().get_or_add_numPr().get_or_add_numId().val = numeracao
                    par._p.pPr.numPr.get_or_add_ilvl().val = 0
                _escrever(livro, cap["arquivo"], b, par, largura)
                lado = alinhamento(b)
                if lado in LADOS:
                    par.alignment = LADOS[lado]
                elif estilo == "Normal":
                    par.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                    if recuar:
                        par.paragraph_format.first_line_indent = Cm(1)
            if not (b.get("recipiente") == "ol"):
                numeracao = None
            recuar = b["tipo"] == "texto"
            if i == 0:
                par.paragraph_format.page_break_before = True
                par._p.insert(1 if par._p.pPr is not None else 0, _el("w:bookmarkStart", id=n, name=livro.nomes[cap["arquivo"]]))
                par._p.append(_el("w:bookmarkEnd", id=n))
    saida = io.BytesIO()
    doc.save(saida)
    return saida.getvalue()


