"""Monta o que a tela mostra: capa, ficha do livro e páginas com os problemas marcados."""

import base64

from .consertos import Consertador
from .epub import NS
from .paginas import OBJETO, blocos, limpar, texto_de

MAX_CAPA = 8 * 1024 * 1024


def capa_do_livro(epub):
    """Caminho da imagem de capa dentro do EPUB, ou None."""
    itens = list(epub.itens())
    alvo = next((x for x in itens if "cover-image" in x[0].get("properties", "").split()), None)
    if alvo is None:
        ids = epub.opf.xpath("//opf:meta[@name='cover']/@content", namespaces=NS)
        alvo = next((x for x in itens if x[0].get("id") in ids), None)
    if alvo is None or not alvo[0].get("media-type", "").startswith("image/") or alvo[1] not in epub.arquivos:
        return None
    return alvo[1]


def capa(epub):
    caminho = capa_do_livro(epub)
    if caminho is None or len(dados := epub.arquivos[caminho]) > MAX_CAPA:
        return None
    tipo = next(i.get("media-type") for i, c in epub.itens() if c == caminho)
    return f"data:{tipo};base64,{base64.b64encode(dados).decode()}"


def montar(c: Consertador) -> dict:
    epub = c.epub
    ordem = list(dict.fromkeys(epub.ordem_de_leitura()))
    paginas, indices = [], {}
    rotulos = {}
    for _, entradas in c.listas_do_sumario():
        for _, destino, el in entradas:
            rotulos.setdefault(destino, limpar("".join(el.itertext())) if el is not None else "")
    for n, caminho in enumerate(ordem, 1):
        arvore = c.arvores.get(caminho)
        lista, elementos = blocos(arvore, caminho) if arvore is not None else ([], [])
        indices[caminho] = {el: i for i, el in enumerate(elementos)}
        titulo = next((t for b in lista if b["tipo"] == "titulo" and (t := limpar(texto_de(b["corridas"]).replace(OBJETO, "")))), "")
        paginas.append({"arquivo": caminho, "titulo": titulo or rotulos.get(caminho) or f"Página {n}", "blocos": lista,
                        "legivel": arvore is not None, "nomeada": bool(titulo or rotulos.get(caminho))})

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
        "ficha": {nome: ", ".join(meta(nome)) for nome in ("title", "creator", "language", "publisher", "description")},
        "varios_autores": len(meta("creator")) > 1,
        "capa": capa(epub), "paginas": paginas, "ocorrencias": ocorrencias,
    }
