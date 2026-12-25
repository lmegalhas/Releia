"""Cria EPUBs do zero: livro em branco, texto simples ou documento do Word."""

import io
import posixpath
import re
import uuid
import zipfile
from datetime import datetime, timezone
from xml.sax.saxutils import escape, quoteattr

from lxml import etree

from .epub import MAX_ARQUIVOS, MAX_DESCOMPACTADO, ErroEpub, ler_xml
from .paginas import limpar

CSS = """body { margin: 5%; line-height: 1.5; }
h1, h2, h3 { line-height: 1.2; text-align: left; page-break-after: avoid; }
h1 { margin: 2em 0 1.5em; }
p { margin: 0; text-indent: 1.4em; }
h1 + p, h2 + p, h3 + p, hr + p { text-indent: 0; }
blockquote { margin: 1em 1.4em; }
hr { border: 0; text-align: center; margin: 1.5em 0; }
hr::after { content: "* * *"; }
img { max-width: 100%; }
"""
CAPITULO = re.compile(r"(cap[ií]tulo|parte|chapter)\s+([\dIVXLC]+|\w+)\b.{0,80}|pr[óo]logo|ep[íi]logo|introdu[çc][ãa]o", re.I)
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
TIPOS_IMAGEM = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".gif": "image/gif"}


def montar_epub(titulo, autor, capitulos, idioma="pt-BR", imagens=None) -> bytes:
    """capitulos: [(título, html interno)]. imagens: {nome: dados}."""
    imagens = imagens or {}
    dc = f"<dc:creator>{escape(autor)}</dc:creator>" if autor else ""
    itens = "".join(f'<item id="c{n}" href="cap{n}.xhtml" media-type="application/xhtml+xml"/>'
                    for n in range(1, len(capitulos) + 1))
    itens += "".join(f'<item id="i{n}" href={quoteattr(nome)} media-type="{TIPOS_IMAGEM[posixpath.splitext(nome)[1].lower()]}"/>'
                     for n, nome in enumerate(imagens, 1))
    ordem = "".join(f'<itemref idref="c{n}"/>' for n in range(1, len(capitulos) + 1))
    links = "".join(f'<li><a href="cap{n}.xhtml">{escape(t)}</a></li>' for n, (t, _) in enumerate(capitulos, 1))
    agora = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    saida = io.BytesIO()
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("mimetype", "application/epub+zip", zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml", '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OEBPS/livro.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        z.writestr("OEBPS/livro.opf", f'<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="id">urn:uuid:{uuid.uuid4()}</dc:identifier><dc:title>{escape(titulo)}</dc:title><dc:language>{idioma}</dc:language>{dc}<meta property="dcterms:modified">{agora}</meta></metadata><manifest><item id="nav" href="sumario.xhtml" media-type="application/xhtml+xml" properties="nav"/><item id="css" href="estilo.css" media-type="text/css"/>{itens}</manifest><spine>{ordem}</spine></package>')
        z.writestr("OEBPS/estilo.css", CSS)
        z.writestr("OEBPS/sumario.xhtml", f'<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"><head><title>Sumário</title></head><body><nav epub:type="toc"><h1>Sumário</h1><ol>{links}</ol></nav></body></html>')
        for n, (t, corpo) in enumerate(capitulos, 1):
            z.writestr(f"OEBPS/cap{n}.xhtml", f'<html xmlns="http://www.w3.org/1999/xhtml"><head><title>{escape(t)}</title><link rel="stylesheet" type="text/css" href="estilo.css"/></head><body>{corpo}</body></html>')
        for nome, dados in imagens.items():
            z.writestr("OEBPS/" + nome, dados)
    return saida.getvalue()


def em_branco(titulo, autor) -> bytes:
    return montar_epub(limpar(titulo) or "Sem título", limpar(autor),
                       [("Capítulo 1", "<h1>Capítulo 1</h1><p></p>")])


def dividir(blocos, titulo_livro):
    """Separa [(nível do título ou 0, html, texto)] em capítulos pelo maior nível de título usado."""
    niveis = [n for n, _, _ in blocos if n]
    corte = min(niveis) if niveis else None
    if corte and niveis.count(corte) == 1 and len(set(niveis)) > 1 and blocos[0][0] == corte:
        corte = sorted(set(niveis))[1]  # um único título no topo é o nome do livro
    capitulos = []
    for nivel, html, texto in blocos:
        if not capitulos or (nivel and nivel == corte):
            capitulos.append([texto if nivel else titulo_livro, []])
        capitulos[-1][1].append(html)
    return [(t or titulo_livro, "\n".join(c)) for t, c in capitulos]


def de_texto(dados: bytes, nome: str) -> bytes:
    for enc in ("utf-8-sig", "utf-16" if dados[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8", "cp1252", "latin-1"):
        try:
            texto = dados.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    linhas = texto.replace("\r\n", "\n").replace("\r", "\n")
    # Com linhas em branco entre parágrafos, as quebras simples são só da largura do texto.
    partes = re.split(r"\n\s*\n", linhas) if re.search(r"\n\s*\n", linhas) else linhas.split("\n")
    blocos = []
    for parte in partes:
        t = limpar(parte)
        if not t:
            continue
        marcado = re.match(r"(#{1,3}) (.+)", t)
        if marcado:
            nivel, t = len(marcado[1]), marcado[2]
        else:
            nivel = 1 if len(t) < 100 and CAPITULO.fullmatch(t) else 0
        if re.fullmatch(r"[*\-_\s]{3,}", t):
            blocos.append((0, "<hr/>", ""))
            continue
        tag = f"h{nivel}" if nivel else "p"
        blocos.append((nivel, f"<{tag}>{escape(t)}</{tag}>", t))
    if not blocos:
        raise ErroEpub("O arquivo está vazio.")
    return montar_epub(nome, "", dividir(blocos, nome))


def de_word(dados: bytes, nome: str) -> bytes:
    try:
        with zipfile.ZipFile(io.BytesIO(dados)) as z:
            infos = z.infolist()
            if len(infos) > MAX_ARQUIVOS or sum(i.file_size for i in infos) > MAX_DESCOMPACTADO:
                raise ErroEpub("O documento é grande demais.")
            arq = {i.filename: z.read(i) for i in infos}
        corpo = ler_xml(arq["word/document.xml"]).getroot().find(W + "body")
        estilos = _estilos(arq)
        rels = {}
        if "word/_rels/document.xml.rels" in arq:
            rels = {r.get("Id"): r.get("Target") for r in ler_xml(arq["word/_rels/document.xml.rels"]).getroot()}
    except (zipfile.BadZipFile, KeyError, etree.XMLSyntaxError, RuntimeError) as e:
        raise ErroEpub("O arquivo não é um documento do Word (.docx) válido.") from e

    imagens, blocos, titulo, autor = {}, [], "", ""
    for p in corpo.iter(W + "p"):
        # Caixas de texto repetem o parágrafo dentro de outro.
        if any(a.tag == W + "p" for a in p.iterancestors()):
            continue
        estilo = p.find(f"{W}pPr/{W}pStyle")
        nivel = estilos.get(estilo.get(W + "val"), 0) if estilo is not None else 0
        html, texto = _conteudo(p, rels, arq, imagens)
        texto = limpar(texto)
        if nivel == "titulo":
            if not titulo:
                titulo = texto
                continue
            nivel = 0
        if not texto and "<img" not in html:
            continue
        if not nivel and len(texto) < 100 and CAPITULO.fullmatch(texto):
            nivel = 1
        if nivel:
            blocos.append((min(nivel, 3), f"<h{min(nivel, 3)}>{escape(texto)}</h{min(nivel, 3)}>", texto))
        elif re.fullmatch(r"[*\-_\s]{3,}", texto):
            blocos.append((0, "<hr/>", ""))
        else:
            jc = p.find(f"{W}pPr/{W}jc")
            alinhado = {"center": "center", "right": "right", "end": "right"}.get(jc.get(W + "val") if jc is not None else "")
            attr = f' style="text-align: {alinhado}"' if alinhado else ""
            if p.find(f"{W}pPr/{W}numPr") is not None:
                blocos.append((0, f"<ul><li>{html}</li></ul>", texto))
            else:
                blocos.append((0, f"<p{attr}>{html}</p>", texto))
    if not blocos:
        raise ErroEpub("O documento está vazio.")
    if "docProps/core.xml" in arq:
        try:
            for el in ler_xml(arq["docProps/core.xml"]).getroot():
                if el.tag == "{http://purl.org/dc/elements/1.1/}creator":
                    autor = limpar(el.text or "")
        except etree.XMLSyntaxError:
            pass
    titulo = titulo or nome
    capitulos = [(t, c.replace("</ul>\n<ul>", "\n")) for t, c in dividir(blocos, titulo)]
    return montar_epub(titulo, autor, capitulos, imagens=imagens)


def _estilos(arq):
    """Estilo do Word → nível de título. O id muda com o idioma, o nome interno não."""
    niveis = {}
    if "word/styles.xml" in arq:
        for e in ler_xml(arq["word/styles.xml"]).getroot().iter(W + "style"):
            nome = e.find(W + "name")
            nome = nome.get(W + "val", "").lower() if nome is not None else ""
            if m := re.fullmatch(r"heading (\d)", nome):
                niveis[e.get(W + "styleId")] = int(m[1])
            elif nome == "title":
                niveis[e.get(W + "styleId")] = "titulo"
    return niveis


def _conteudo(p, rels, arq, imagens):
    html, texto = "", ""
    for r in p.iter(W + "r"):
        if any(a.tag == W + "del" for a in r.iterancestors()):
            continue
        parte = ""
        for el in r:
            if el.tag == W + "t":
                parte += escape(el.text or "")
                texto += el.text or ""
            elif el.tag == W + "tab":
                parte += " "
                texto += " "
            elif el.tag == W + "br" and el.get(W + "type") is None:
                parte += "<br/>"
                texto += " "
            elif el.tag == W + "drawing":
                for blip in el.iter(A + "blip"):
                    origem = posixpath.normpath(posixpath.join("word", rels.get(blip.get(R + "embed")) or ""))
                    ext = posixpath.splitext(origem)[1].lower()
                    if origem in arq and ext in TIPOS_IMAGEM:
                        nome = f"imagem{len(imagens) + 1}{ext}"
                        imagens[nome] = arq[origem]
                        parte += f'<img src="{nome}" alt=""/>'
        pr = r.find(W + "rPr")
        for tag, marca in ((W + "b", "strong"), (W + "i", "em")):
            el = pr.find(tag) if pr is not None else None
            if el is not None and el.get(W + "val") not in ("0", "false") and parte.strip():
                parte = f"<{marca}>{parte}</{marca}>"
        html += parte
    return html, texto


def importar(dados: bytes, arquivo: str) -> bytes:
    nome, ext = posixpath.splitext(posixpath.basename(arquivo.replace("\\", "/")))
    nome = limpar(re.sub(r"[_-]+", " ", nome)) or "Sem título"
    if ext.lower() == ".docx":
        return de_word(dados, nome)
    if ext.lower() in (".txt", ".md"):
        return de_texto(dados, nome)
    raise ErroEpub("Envie um arquivo EPUB, Word (.docx) ou texto (.txt, .md).")
