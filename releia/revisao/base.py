"""Peças comuns às camadas de revisão.

Uma camada nunca muda o livro. Ela só produz notas: um trecho do texto, um comentário que
explica o porquê e, quando cabe, uma sugestão. Quem aceita ou recusa é o autor, na tela.
"""

import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass

PALAVRA = re.compile(r"\w+(?:[-’']\w+)*")


@dataclass(frozen=True)
class Camada:
    id: str
    nome: str
    descricao: str
    regras: Callable | None  # função que recebe o Livro e devolve notas, sem IA
    ia: str  # instruções para a IA; vazio se a camada não usa IA
    # Quantas palavras uma sugestão pode pôr ou tirar. Zero: a camada só aponta, nunca sugere troca.
    limite: int


class Livro:
    def __init__(self, paginas, idioma="pt-BR", dicionario=()):
        self.paginas, self.idioma = paginas, idioma
        self.pt = idioma.lower().startswith("pt")
        self.dicionario = {p.strip().casefold() for p in dicionario if p.strip()}

    def textos(self):
        """(página, bloco, texto) de tudo o que é texto do autor."""
        for p, pagina in enumerate(self.paginas):
            for n, b in enumerate(pagina["blocos"]):
                if b["tipo"] in ("texto", "titulo"):
                    yield p, n, b["texto"]

    def conhece(self, texto) -> bool:
        return texto.strip().casefold() in self.dicionario


def nota(camada, categoria, p, n, inicio, trecho, motivo, novo=None, chave=None, outros=()):
    """chave é o que "Ignorar em todo o livro" silencia; outros são trechos ligados a este."""
    return {"tipo": "nota" if novo is None else "texto", "modulo": camada, "categoria": categoria,
            "pagina": p, "bloco": n, "inicio": inicio, "trecho": trecho, "novo": novo, "motivo": motivo,
            "chave": (chave or trecho).casefold(), "outros": list(outros)}


def lugar(p, n, inicio, trecho):
    return {"pagina": p, "bloco": n, "inicio": inicio, "trecho": trecho}


def palavras_mudadas(velho: str, novo: str):
    """(tiradas, postas), sem contar mudança de ordem."""
    a = Counter(p.casefold() for p in PALAVRA.findall(velho))
    b = Counter(p.casefold() for p in PALAVRA.findall(novo))
    return a - b, b - a


def reescreve(camada: Camada, livro: Livro, velho: str, novo: str) -> str | None:
    """A trava do texto autoral: diz por que uma sugestão passa do ajuste mínimo, ou None se está bem."""
    if not camada.limite:
        return "esta camada só aponta, não sugere troca. Deixe a sugestão vazia e explique no comentário."
    tiradas, postas = palavras_mudadas(velho, novo)
    if max(tiradas.total(), postas.total()) > camada.limite:
        return ("a sugestão reescreve o texto do autor. Aponte só as palavras que estão erradas "
                "ou deixe a sugestão vazia e explique o problema no comentário.")
    if conhecidas := [p for p in tiradas if p in livro.dicionario]:
        return f"o autor marcou “{conhecidas[0]}” como correta."
    return None
