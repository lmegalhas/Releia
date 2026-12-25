from dataclasses import dataclass, field

MAX_RODADAS = 30


class ErroAgente(Exception):
    """Falha da IA; a mensagem é mostrada à pessoa."""


@dataclass
class Rodada:
    chamadas: list = field(default_factory=list)  # [(ferramenta, dados)]
    texto: str = ""
    custo: float | None = None  # em dólares, ou None se o preço não é conhecido
    fim: str = ""  # "", "pronto", "cortado" ou "recusado"
    recado: str = ""  # aviso de andamento; uma rodada com recado não tem mais nada
