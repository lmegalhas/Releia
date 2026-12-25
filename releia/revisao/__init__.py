"""Camadas de revisão do Releia. Cada uma vive no próprio arquivo e pode rodar sozinha.

Para criar outra: escreva um módulo com uma CAMADA e ponha na lista abaixo. A tela, a IA e o
relatório de qualidade passam a mostrar a camada nova sem mais mudanças.
"""

from . import consistencia, fatos, ortografia, repeticoes, semantica, sintaxe
from .base import Livro

CAMADAS = {m.CAMADA.id: m.CAMADA for m in (ortografia, sintaxe, semantica, fatos, consistencia, repeticoes)}


def revisar(livro: Livro, ids) -> dict:
    """Roda as regras que não precisam de IA."""
    notas = [x for i in CAMADAS if i in ids and CAMADAS[i].regras for x in CAMADAS[i].regras(livro)
             if not livro.conhece(x["trecho"]) and not livro.conhece(x["chave"])]
    return {"notas": notas, "fontes": fatos.localizar(livro)[1] if "fatos" in ids else []}
