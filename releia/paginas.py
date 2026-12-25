"""Lê e altera as páginas do livro como uma lista de blocos editáveis.

Cada bloco de texto é uma lista de "corridas": {"t": texto, "m": marcas}. As marcas são as
tags em volta do texto (itálico, link…), com todos os atributos, para nada se perder na volta.
O que não é texto vira um "átomo": {"br": True} ou {"x": xml original}.
"""

import difflib
import html
import re

from lxml import etree

from .epub import NS, ler_xml, resolver

X = "{%s}" % NS["x"]
SVG = "{http://www.w3.org/2000/svg}"
XLINK = "{http://www.w3.org/1999/xlink}href"
TITULOS = {X + f"h{n}" for n in range(1, 7)}
BLOCOS = TITULOS | {X + t for t in ("p", "li", "blockquote", "pre", "td", "th", "dt", "dd", "div",
                                    "figcaption", "figure", "ul", "ol", "dl", "table", "section",
                                    "article", "aside", "nav", "header", "footer", "main", "hr")}
# Aparecem no editor mesmo vazios; os outros só quando têm texto.
SEMPRE = TITULOS | {X + "p", X + "li"}
LIVRES = TITULOS | {X + "p"}  # podem trocar de tipo entre si
LISTAS = {X + "ul", X + "ol"}
RECIPIENTES = LISTAS | {X + "blockquote"}
IMAGENS = {X + "img", SVG + "svg"}
INLINE = set("a abbr b big cite code del dfn em font i ins kbd mark q s samp small span strike "
             "strong sub sup time tt u var".split())
# Só o espaço comum é agrupado: o espaço fixo (nbsp) faz parte do texto.
ESPACO = " \t\r\n\f"
CONTROLE = re.compile(r"[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")
OBJETO = "\ufffc"


class ErroPagina(ValueError):
    pass


def limpar(texto: str) -> str:
    return re.sub(f"[{ESPACO}]+", " ", CONTROLE.sub("", texto)).strip(ESPACO)


# ---------- leitura ----------

def _colher(no, marcas, saida):
    """Junta as corridas de um nó; devolve True se houver outro bloco dentro dele."""
    composto = False
    if no.text:
        saida.append({"t": no.text, "m": marcas})
    for filho in no:
        tag = filho.tag
        if tag is etree.Entity:
            saida.append({"t": html.unescape(filho.text), "m": marcas})
        elif not isinstance(tag, str):
            pass  # comentários não aparecem
        elif tag == X + "br":
            saida.append({"br": True, "m": marcas})
        elif tag in BLOCOS:
            composto = True
        elif (tag.startswith(X) and tag[len(X):] in INLINE
              and ("".join(filho.itertext()).strip() or filho.find(".//" + X + "img") is not None)):
            composto |= _colher(filho, marcas + [{"e": tag[len(X):], "a": dict(filho.attrib)}], saida)
        else:
            saida.append({"x": etree.tostring(filho, encoding="unicode", with_tail=False), "m": marcas})
        if filho.tail:
            saida.append({"t": filho.tail, "m": marcas})
    return composto


def normalizar(corridas):
    """Agrupa espaços como o navegador faz e junta corridas vizinhas iguais."""
    saida, espaco = [], True
    for c in corridas:
        if "t" not in c:
            saida.append(dict(c))
            espaco = "br" in c
            continue
        texto = re.sub(f"[{ESPACO}]+", " ", CONTROLE.sub("", c["t"]))
        if espaco:
            texto = texto.lstrip(ESPACO)
        if not texto:
            continue
        espaco = texto[-1] == " "
        if saida and "t" in saida[-1] and saida[-1]["m"] == c["m"]:
            saida[-1]["t"] += texto
        else:
            saida.append({"t": texto, "m": c["m"]})
    while saida and "t" in saida[-1] and not saida[-1]["t"].rstrip(ESPACO):
        saida.pop()
    if saida and "t" in saida[-1]:
        saida[-1]["t"] = saida[-1]["t"].rstrip(ESPACO)
    return saida


def texto_de(corridas) -> str:
    return "".join(c["t"] if "t" in c else " " if c.get("br") else OBJETO for c in corridas)


def ler_bloco(el):
    corridas = []
    composto = _colher(el, [], corridas)
    return normalizar(corridas), composto


def texto_do_bloco(el) -> str:
    return limpar(texto_de(ler_bloco(el)[0]).replace(OBJETO, ""))


def endereco_da_imagem(el):
    """(elemento, atributo) que guarda o endereço da imagem."""
    if el.tag == X + "img":
        return el, "src"
    imagem = el.find(".//" + SVG + "image")
    return (None, "") if imagem is None else (imagem, XLINK if XLINK in imagem.attrib else "href")


def recipiente(el):
    """Lista ou citação em que o bloco está, quando dá para tirá-lo de lá."""
    pai = el.getparent()
    if pai is not None and pai.tag in RECIPIENTES and pai.getparent().tag not in LISTAS | {X + "li"}:
        return pai.tag[len(X):]
    return None


def blocos(arvore, caminho=""):
    """Devolve (blocos da página, elementos correspondentes)."""
    lista, elementos = [], []

    def imagem(el):
        alvo, attr = endereco_da_imagem(el)
        if alvo is not None:
            lista.append({"tipo": "imagem", "src": resolver(caminho, alvo.get(attr, ""))[0],
                          "alt": el.get("alt") or ""})
            elementos.append(el)

    def visitar(el):
        if not isinstance(el.tag, str):
            return
        if el.tag in IMAGENS:
            return imagem(el)
        if el.tag == X + "hr":
            lista.append({"tipo": "separador"})
            elementos.append(el)
            return
        if el.tag in BLOCOS:
            corridas, composto = ler_bloco(el)
            texto = texto_de(corridas).replace(OBJETO, "").strip()
            tem_imagem = any(True for _ in el.iter(*IMAGENS))
            if texto or (el.tag in SEMPRE and not composto and not tem_imagem):
                lista.append({
                    "tipo": "titulo" if el.tag in TITULOS else "codigo" if el.tag == X + "pre" else "texto",
                    "marca": el.tag[len(X):], "atributos": dict(el.attrib),
                    "corridas": corridas, "composto": composto, "recipiente": recipiente(el),
                })
                elementos.append(el)
            if texto and not composto:
                return
        for filho in el:
            visitar(filho)

    corpo = arvore.getroot().find("x:body", NS)
    for filho in corpo if corpo is not None else ():
        visitar(filho)
    return lista, elementos


# ---------- escrita ----------

def escrever(el, corridas):
    """Refaz o conteúdo de um bloco a partir das corridas."""
    for filho in list(el):
        el.remove(filho)
    el.text = None
    abertos, ids = [], set(el.xpath("@id"))  # abertos: [(marca, elemento)]
    try:
        for c in normalizar(corridas):
            marcas, n = c["m"], 0
            while n < len(abertos) and n < len(marcas) and abertos[n][0] == marcas[n]:
                n += 1
            del abertos[n:]
            for marca in marcas[n:]:
                if marca["e"] not in INLINE:
                    raise ErroPagina("Formatação desconhecida.")
                pai = abertos[-1][1] if abertos else el
                novo = etree.SubElement(pai, X + marca["e"])
                for nome, valor in marca["a"].items():
                    if nome == "id":
                        # Um trecho partido em dois não pode repetir o identificador.
                        if valor in ids:
                            continue
                        ids.add(valor)
                    novo.set(nome, valor)
                abertos.append((marca, novo))
            pai = abertos[-1][1] if abertos else el
            if "t" in c:
                if len(pai):
                    pai[-1].tail = (pai[-1].tail or "") + c["t"]
                else:
                    pai.text = (pai.text or "") + c["t"]
            elif c.get("br"):
                etree.SubElement(pai, X + "br")
            else:
                pai.append(ler_xml(c["x"].encode()).getroot())
    except (etree.XMLSyntaxError, ValueError, KeyError, TypeError) as e:
        raise ErroPagina(str(e)) from e


def por_depois(ref, el):
    """Insere el logo depois de ref; o texto que vinha depois de ref passa a vir depois de el."""
    resto, ref.tail = ref.tail, None
    ref.addnext(el)
    el.tail = resto


def remover(el):
    """Tira o elemento sem perder o texto que vem depois, e os recipientes que ficarem vazios."""
    pai, antes = el.getparent(), el.getprevious()
    if el.tail and el.tail.strip():
        if antes is None:
            pai.text = (pai.text or "") + el.tail
        else:
            antes.tail = (antes.tail or "") + el.tail
    el.tail = None
    pai.remove(el)
    if (pai.tag != X + "body" and not len(pai) and not (pai.text or "").strip()
            and pai.tag not in (X + "td", X + "th")):
        remover(pai)


def mudar_recipiente(el, novo):
    """Põe o bloco numa lista ou citação, ou tira de lá. O resto do recipiente continua inteiro."""
    pai = el.getparent()
    if recipiente(el):
        seguintes = list(el.itersiblings())
        if seguintes:
            resto = etree.Element(pai.tag, dict(pai.attrib))
            resto.attrib.pop("id", None)
            por_depois(pai, resto)
            resto.extend(seguintes)
        el.tail = None
        por_depois(pai, el)
        if not len(pai) and not (pai.text or "").strip():
            remover(pai)
    if not novo:
        el.tag = X + "p" if el.tag == X + "li" else el.tag
        return
    if X + novo not in RECIPIENTES:
        raise ErroPagina("Recipiente desconhecido.")
    el.tag = X + ("p" if novo == "blockquote" else "li")
    antes, depois = el.getprevious(), el.getnext()
    if antes is not None and antes.tag == X + novo and not (antes.tail or "").strip():
        caixa = antes
    else:
        caixa = etree.Element(X + novo)
        el.addprevious(caixa)
    fim = el.tail
    el.tail = None
    caixa.append(el)
    if depois is not None and depois.tag == X + novo and not (fim or "").strip():
        caixa.extend(list(depois))
        caixa.tail = depois.tail
        depois.getparent().remove(depois)
    elif fim:
        caixa.tail = (caixa.tail or "") + fim


def _aplicar_estilo(el, atributos):
    """Só o alinhamento muda pelo editor; o resto do estilo do livro fica como está."""
    estilo = atributos.get("style", "").strip()
    if estilo != el.get("style", "").strip():
        if estilo:
            el.set("style", estilo)
        else:
            el.attrib.pop("style", None)


def trocar(arvore, n, antes, depois):
    """Troca blocos seguidos: edita, divide, junta, cria ou apaga, conforme as quantidades."""
    lista, elementos = blocos(arvore)
    alvo, els = lista[n:n + len(antes)], elementos[n:n + len(antes)]
    if not antes or len(alvo) != len(antes):
        raise ErroPagina("Bloco inexistente.")
    for atual, esperado in zip(alvo, antes):
        if atual["tipo"] != esperado["tipo"]:
            raise ErroPagina("Bloco diferente.")
        if "corridas" in atual and texto_de(atual["corridas"]) != texto_de(normalizar(esperado["corridas"])):
            raise ErroPagina("Texto diferente.")
    if not depois and len(lista) <= len(antes):
        raise ErroPagina("A página ficaria vazia.")
    if len(antes) != len(depois) and any(b.get("composto") for b in alvo):
        raise ErroPagina("Este bloco não pode ser dividido.")

    # Blocos que continuam iguais no começo e no fim não são tocados.
    while depois and antes and _mesmo(alvo[-1], depois[-1]) and len(antes) > 1 and len(depois) > 1:
        antes, depois, alvo, els = antes[:-1], depois[:-1], alvo[:-1], els[:-1]
    while depois and antes and _mesmo(alvo[0], depois[0]) and len(antes) > 1 and len(depois) > 1:
        antes, depois, alvo, els = antes[1:], depois[1:], alvo[1:], els[1:]

    finais = []
    for el, atual, novo in zip(els, alvo, depois):
        if _mesmo(atual, novo):
            finais.append(el)
            continue
        if "corridas" not in atual or "corridas" not in novo or atual["tipo"] == "codigo":
            if len(antes) == 1 and len(depois) == 1 and atual["tipo"] != "codigo":
                novo_el = _criar(novo, None)
                por_depois(el, novo_el)
                remover(el)
                finais.append(novo_el)
                continue
            raise ErroPagina("Este bloco não pode ser editado.")
        finais.append(el)
        if atual["composto"]:
            trocar_texto(el, texto_de(novo["corridas"]))
            continue
        if normalizar(novo["corridas"]) != atual["corridas"]:
            escrever(el, novo["corridas"])
        _aplicar_estilo(el, novo["atributos"])
        if novo.get("recipiente") != atual["recipiente"]:
            mudar_recipiente(el, novo.get("recipiente"))
        marca = X + novo["marca"]
        if marca != el.tag:
            if marca not in LIVRES or el.tag not in LIVRES:
                raise ErroPagina("Troca de tipo inválida.")
            el.tag = marca

    for novo in depois[len(els):]:
        el = _criar(novo, finais[-1])
        por_depois(finais[-1], el)
        finais.append(el)
        alvo_rec = novo.get("recipiente")
        if "corridas" in novo and recipiente(el) != alvo_rec:
            mudar_recipiente(el, alvo_rec)
        elif "corridas" not in novo and recipiente(el):
            mudar_recipiente(el, None)
    for el in els[len(depois):]:
        remover(el)


def _mesmo(a, b):
    if a["tipo"] != b["tipo"]:
        return False
    if "corridas" not in a:
        return True
    return (a["marca"] == b["marca"] and a["recipiente"] == b.get("recipiente")
            and a["atributos"].get("style", "") == b["atributos"].get("style", "")
            and a["corridas"] == normalizar(b["corridas"]))


def _criar(novo, vizinho):
    if novo["tipo"] == "separador":
        return etree.Element(X + "hr")
    if "corridas" not in novo:
        raise ErroPagina("Novo bloco inválido.")
    marca = X + novo["marca"]
    if marca not in LIVRES | {X + "li"}:
        raise ErroPagina("Novo bloco inválido.")
    el = etree.Element(marca)
    if marca == X + "li" and (vizinho is None or vizinho.tag != marca):
        el.tag = X + "p"  # vira item quando entrar na lista
    for nome, valor in novo["atributos"].items():
        if nome != "id":
            el.set(nome, valor)
    escrever(el, novo["corridas"])
    return el


def _trechos(el):
    """Pedaços de texto do bloco: (nó, "text" ou "tail", texto). Nó None: não editável."""
    yield el, "text", el.text or ""
    for filho in el:
        if filho.tag == X + "br":
            yield None, "", " "
        elif isinstance(filho.tag, str) and filho.tag not in BLOCOS:
            if filho.tag.startswith(X) and filho.tag[len(X):] in INLINE and "".join(filho.itertext()).strip():
                yield from _trechos(filho)
            else:
                yield None, "", OBJETO
        yield filho, "tail", filho.tail or ""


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
    """Troca só as palavras que mudaram. Serve aos blocos que têm outros blocos dentro."""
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
            setattr(no, attr, texto.replace(OBJETO, "") or None)
