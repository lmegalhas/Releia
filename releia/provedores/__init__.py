"""Quem faz o trabalho de IA. Cada provedor vive no próprio arquivo, com o mesmo contrato:

- NOME, VARIAVEL (onde fica a chave), PREFIXOS (como a chave começa) e MODELOS ({id: nome na tela});
  o primeiro modelo é o padrão;
- ligado(): se há alguma credencial. Só serve para avisar cedo; quem decide de verdade é a API;
- conferir_chave(chave): levanta ErroAgente se já dá para saber que ela não serve;
- rodar(modelo, sistema, ferramentas, mensagens, pesquisar): gerador de Rodada. Entrega a rodada
  antes de executar as ferramentas que ela pediu, para quem chama poder parar no meio.
"""

import os

from . import claude, gemini
from .base import ErroAgente

PROVEDORES = {"gemini": gemini, "claude": claude}  # na ordem de preferência


def do_modelo(modelo):
    return claude if modelo.startswith("claude") else gemini


def da_chave(chave):
    """Id do provedor de uma chave, pelo começo dela, ou None."""
    return next((i for i, p in PROVEDORES.items() if chave.startswith(p.PREFIXOS)), None)


def modelos():
    """Os modelos que dá para usar agora, na ordem da tela."""
    prontos = [{"id": m, "nome": nome, "provedor": i, "marca": p.NOME}
               for i, p in PROVEDORES.items() if p.ligado() for m, nome in p.MODELOS.items()]
    proprio = os.getenv("RELEIA_MODELO")
    if proprio and do_modelo(proprio).ligado():
        prontos.sort(key=lambda m: m["id"] != proprio)
        if not prontos or prontos[0]["id"] != proprio:
            p = do_modelo(proprio)
            prontos.insert(0, {"id": proprio, "nome": proprio, "provedor": p.__name__.rpartition(".")[2], "marca": p.NOME})
    return prontos


def modelo_padrao():
    return next((m["id"] for m in modelos()), next(iter(gemini.MODELOS)))
