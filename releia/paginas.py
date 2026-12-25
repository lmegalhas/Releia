"""Lê e troca o texto das páginas, preservando itálicos, links e demais marcações."""

import difflib
import html
import re

from lxml import etree

from .epub import NS

X = "{%s}" % NS["x"]
BLOCOS = {X + t for t in ("p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "blockquote",
                          "pre", "td", "th", "dt", "dd", "div", "figcaption", "img")}
TITULOS = {X + t for t in ("h1", "h2", "h3", "h4", "h5", "h6")}
# Só o espaço comum é agrupado: o espaço fixo (nbsp) faz parte do texto.
ESPACO = " \t\r\n\f"
CONTROLE = re.compile(r"[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")


def limpar(texto: str) -> str:
    return re.sub(f"[{ESPACO}]+", " ", CONTROLE.sub("", texto)).strip(ESPACO)


def _trechos(el):
    """Pedaços de texto do bloco: (nó, "text" ou "tail", texto). Nó None: não editável."""
    yield el, "text", el.text or ""
    for filho in el:
        if filho.tag is etree.Entity:
            yield None, "", html.unescape(filho.text)
        elif filho.tag == X + "br":
            yield None, "", " "
        elif isinstance(filho.tag, str) and filho.tag not in BLOCOS:
            yield from _trechos(filho)
        yield filho, "tail", filho.tail or ""


def texto_do_bloco(el) -> str:
    return limpar("".join(t for _, _, t in _trechos(el)))


def blocos(arvore):
    """Devolve (blocos de texto, elementos correspondentes)."""
    corpo = arvore.getroot().find("x:body", NS)
    lista, elementos = [], []
    if corpo is None:
        return lista, elementos
    for el in corpo.iter(*BLOCOS):
        if el.tag == X + "img":
            tipo, texto = "imagem", el.get("alt") or ""
        else:
            texto = texto_do_bloco(el)
            if not texto:
                continue
            tipo = "titulo" if el.tag in TITULOS else "codigo" if el.tag == X + "pre" else "texto"
        lista.append({"tipo": tipo, "texto": texto})
        elementos.append(el)
    return lista, elementos


def _resolver_entidades(el):
    for no in list(el.iter(etree.Entity)):
        texto, pai, antes = html.unescape(no.text) + (no.tail or ""), no.getparent(), no.getprevious()
        if antes is None:
            pai.text = (pai.text or "") + texto
        else:
            antes.tail = (antes.tail or "") + texto
        no.tail = None
        pai.remove(no)


def trocar_texto(el, novo: str):
    """Troca o texto do bloco mexendo só no que mudou."""
    _resolver_entidades(el)
    trechos = list(_trechos(el))
    # Cada letra do texto atual, com o trecho de onde veio.
    letras, donos = [], []
    for n, (_, _, texto) in enumerate(trechos):
        for c in texto:
            if c in ESPACO:
                if not letras or letras[-1] == " ":
                    continue
                c = " "
            letras.append(c)
            donos.append(n)
    if letras and letras[-1] == " ":
        letras.pop()
        donos.pop()

    def editavel(i):
        """Trecho que recebe texto novo na posição i."""
        for j in list(range(min(i, len(donos) - 1), -1, -1)) + list(range(i, len(donos))):
            if trechos[donos[j]][0] is not None:
                return donos[j]
        return 0

    a, b = (re.findall(r"\s+|\w+|[^\w\s]", t) for t in ("".join(letras), limpar(novo)))
    inicio = [0]
    for palavra in a:
        inicio.append(inicio[-1] + len(palavra))
    saida = [""] * len(trechos)
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            for i in range(inicio[i1], inicio[i2]):
                saida[donos[i]] += letras[i]
        elif op != "delete":
            posicao = inicio[i1] if op == "replace" else inicio[i1] - 1
            saida[editavel(max(0, posicao))] += "".join(b[j1:j2])
    for (no, attr, _), texto in zip(trechos, saida):
        if no is not None:
            setattr(no, attr, texto or None)
