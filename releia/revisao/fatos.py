"""Fontes e fatos: acha o que precisa de comprovação e confere citações com a lista de referências.

As regras só localizam. Quem pesquisa na internet se a fonte existe e diz aquilo é a IA.
"""

import re

from .base import Camada, nota

NORMAS = {
    "abnt": "ABNT (NBR 6023 e NBR 10520)", "apa": "APA, 7ª edição", "chicago": "Chicago",
    "mla": "MLA", "vancouver": "Vancouver",
}
ANO = r"(?:1[5-9]|20)\d\d[a-z]?"
SOBRENOME = r"[A-ZÀ-Ý][\w’'-]+(?: [A-ZÀ-Ý][\w’'-]+)?"
CITACAO = re.compile(
    rf"\((?P<a>{SOBRENOME})(?:(?:;| e| &|,) {SOBRENOME})*(?: et al\.?)?,? (?P<b>{ANO})(?:, (?:p|pp|v|cap)\. ?[\d\-–, ]+)?\)"
    rf"|(?P<c>{SOBRENOME})(?: (?:e|&) {SOBRENOME})?(?: et al\.?)? \((?P<d>{ANO})(?:, (?:p|pp|v|cap)\. ?[\d\-–, ]+)?\)")
TITULO_REFERENCIAS = re.compile(r"refer[êe]ncias(?: bibliogr[áa]ficas)?|bibliografia|obras citadas|references|works cited", re.I)
DADO = re.compile(
    r"\d+(?:[.,]\d+)?(?: ?%| por cento)|\d+(?:[.,]\d+)? (?:mil|milh(?:ão|ões)|bilh(?:ão|ões)) de \w+"
    r"|(?:segundo|de acordo com|conforme) (?:uma |a |as |um |o |os )?(?:pesquisas?|estudos?|relatórios?|levantamentos?|especialistas?|cientistas?)"
    r"|(?:pesquisas?|estudos?|cientistas|especialistas) (?:recentes? )?(?:mostra|aponta|indica|comprova|afirma|revela|dize)\w*", re.I)
LINK = re.compile(r"(?:https?://|www\.)[^\s)\]>”\"]*[^\s)\]>”\".,;:!?]")


def _sobrenome(nome):
    return nome.split(",")[0].strip().split(" ")[-1].casefold()


def localizar(livro):
    """(notas, fontes): fontes são todas as citações, dados e links, à espera de conferência."""
    notas, fontes, citadas = [], [], {}
    lista, dentro = [], False
    for p, pagina in enumerate(livro.paginas):
        for n, b in enumerate(pagina["blocos"]):
            if b["tipo"] == "titulo":
                dentro = bool(TITULO_REFERENCIAS.fullmatch(b["texto"].strip(" .:")))
            elif dentro and b["tipo"] == "texto" and b["texto"].strip():
                lista.append((p, n, b["texto"]))
    nas_referencias = {(p, n) for p, n, _ in lista}

    def fonte(tipo, p, n, m):
        fontes.append({"especie": tipo, "pagina": p, "bloco": n, "inicio": m.start(), "trecho": m[0],
                       "situacao": "sem_verificacao", "explicacao": "", "links": []})

    for p, n, texto in livro.textos():
        if (p, n) in nas_referencias:
            continue
        achadas = list(CITACAO.finditer(texto))
        for m in achadas:
            autor, ano = m["a"] or m["c"], m["b"] or m["d"]
            citadas.setdefault((_sobrenome(autor), ano), (p, n, m))
            fonte("citacao", p, n, m)
        links = list(LINK.finditer(texto))
        for m in links:
            fonte("link", p, n, m)
        for m in DADO.finditer(texto) if livro.pt else ():
            fonte("dado", p, n, m)
            if not achadas and not links:
                notas.append(nota("fatos", "Falta a fonte", p, n, m.start(), m[0],
                                  "Este dado aparece sem dizer de onde veio. Se o livro for de ficção, ignore.", chave="Falta a fonte"))
    for (autor, ano), (p, n, m) in citadas.items():
        if not any(autor in t.casefold() and ano in t for _, _, t in lista):
            notas.append(nota("fatos", "Citação sem referência", p, n, m.start(), m[0],
                              "Esta obra é citada aqui, mas não está na lista de referências." if lista
                              else "O livro cita esta obra, mas não tem uma lista de referências."))
    for p, n, texto in lista:
        ano = re.search(ANO, texto)
        autor = re.match(r"[^\W\d_]+(?:[ -][^\W\d_]+)*", texto)
        if autor and citadas and not any(a in texto.casefold() for a, _ in citadas):
            notas.append(nota("fatos", "Referência não citada", p, n, 0, autor[0], "Esta obra está na lista, mas não é citada no texto."))
        if not ano:
            notas.append(nota("fatos", "Referência incompleta", p, n, 0, texto[:80], "Não encontrei o ano de publicação.",
                              chave="Referência incompleta"))
    return notas, fontes


CAMADA = Camada(
    "fatos", "Fontes e fatos", "Citações, datas, dados e referências, conferidos na internet.", lambda livro: localizar(livro)[0],
    "Citações, datas, estatísticas, nomes históricos, termos técnicos e referências. Pesquise na internet se a fonte existe e "
    "se diz o que o texto afirma. Registre cada conferência com registrar_fonte, inclusive as confirmadas. Só diga que algo "
    "foi confirmado ou é falso com base em página que você abriu ou resultado que você leu, e informe o link. Sem achar "
    "nada, a situação é nao_encontrada, que não quer dizer falso. Em ficção, fato inventado pelo autor não se confere: olhe "
    "só pessoas, lugares, datas e obras reais. Anote com anotar o que diverge, o que precisa de citação e a referência fora "
    "do padrão. Categorias: Divergência, Falta a fonte, Fonte não encontrada, Formato da referência.", 6)
