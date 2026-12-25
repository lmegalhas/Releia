"""Sintaxe: a construção das frases."""

import re

from .base import PALAVRA, Camada, nota

FRASE = re.compile(r"[^.!?…]+(?:[.!?…]+[”\"’)]*|$)")
MAX_PALAVRAS = 60
MAX_QUES = 5


def revisar(livro):
    for p, n, texto in livro.textos():
        for m in FRASE.finditer(texto):
            frase = m[0].strip()
            inicio = m.start() + len(m[0]) - len(m[0].lstrip())
            palavras = PALAVRA.findall(frase)
            if len(palavras) > MAX_PALAVRAS:
                yield nota("sintaxe", "Período longo", p, n, inicio, frase,
                           f"Este período tem {len(palavras)} palavras. Confira se quem lê ainda sabe quem fez o quê no fim dele.",
                           chave="Período longo")
            elif livro.pt and (ques := sum(x.lower() == "que" for x in palavras)) >= MAX_QUES:
                yield nota("sintaxe", "Excesso de “que”", p, n, inicio, frase,
                           f"São {ques} “que” no mesmo período, e isso costuma embaralhar as orações.", chave="Excesso de “que”")
        for abre, fecha, nome in (("(", ")", "parêntese"), ("[", "]", "colchete")):
            # Enumerações como "a)" fecham sem abrir.
            if texto.count(abre) > texto.count(fecha):
                i = texto.rindex(abre)
                yield nota("sintaxe", "Sinal sem par", p, n, i, texto[i:i + 30], f"Este {nome} abre e não fecha no parágrafo.",
                           chave="Sinal sem par")


CAMADA = Camada(
    "sintaxe", "Sintaxe", "Frases truncadas, ambíguas, fora de ordem ou sem paralelismo.", revisar,
    "Problemas na construção da frase: período truncado, oração sem verbo ou sem continuação, ordem de termos que confunde, "
    "ambiguidade de estrutura, falta de paralelismo. Fragmento de frase usado como estilo não é erro. Explique o que "
    "atrapalha a leitura e sugira só o ajuste mínimo. Se a correção pedir reescrita, não sugira troca: só comente. "
    "Categorias: Período truncado, Ambiguidade, Ordem dos termos, Paralelismo.", 8)
