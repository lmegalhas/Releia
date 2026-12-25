"""Monta o que a tela mostra: capa, ficha do livro e páginas com os problemas marcados."""

import base64

from .consertos import Consertador
from .epub import NS
from .paginas import blocos

MAX_CAPA = 8 * 1024 * 1024


def capa(epub):
    itens = list(epub.itens())
    alvo = next((x for x in itens if "cover-image" in x[0].get("properties", "").split()), None)
    if alvo is None:
        ids = epub.opf.xpath("//opf:meta[@name='cover']/@content", namespaces=NS)
        alvo = next((x for x in itens if x[0].get("id") in ids), None)
    if alvo is None:
        return None
    tipo, dados = alvo[0].get("media-type", ""), epub.arquivos.get(alvo[1])
    if not tipo.startswith("image/") or not dados or len(dados) > MAX_CAPA:
        return None
    return f"data:{tipo};base64,{base64.b64encode(dados).decode()}"


def montar(c: Consertador) -> dict:
    epub = c.epub
    ordem = list(dict.fromkeys(epub.ordem_de_leitura()))
    paginas, indices = [], {}
    for n, caminho in enumerate(ordem, 1):
        arvore = c.arvores.get(caminho)
        lista, elementos = blocos(arvore) if arvore is not None else ([], [])
        indices[caminho] = {el: i for i, el in enumerate(elementos)}
        titulo = next((b["texto"] for b in lista if b["tipo"] == "titulo"), "")
        paginas.append({"arquivo": caminho, "titulo": titulo or f"Página {n}", "blocos": lista,
                        "legivel": arvore is not None})

    ocorrencias = []
    for o in c.ocorrencias:
        d = o.para_dict()
        d["pagina"] = ordem.index(o.arquivo) if o.arquivo in indices else None
        d["bloco"] = None
        el = o.elemento
        while el is not None and d["pagina"] is not None:
            if el in indices[o.arquivo]:
                d["bloco"] = indices[o.arquivo][el]
                break
            el = el.getparent()
        ocorrencias.append(d)

    def meta(nome):
        achados = epub.metadados.findall("dc:" + nome, NS)
        return [t for e in achados if (t := (e.text or "").strip())]

    return {
        "ficha": {nome: ", ".join(meta(nome)) for nome in ("title", "creator", "language")},
        "varios_autores": len(meta("creator")) > 1,
        "capa": capa(epub), "paginas": paginas, "ocorrencias": ocorrencias,
    }
