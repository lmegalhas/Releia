"""Chave da IA e limite de gasto, guardados na pasta de dados."""

import os
from datetime import date

from . import dados

ARQUIVO = "ia.json"
GASTO = "gasto.json"


def ligar_chave():
    """Usa a chave salva na tela de Ajustes quando o ambiente não traz uma."""
    chave = (dados.ler(ARQUIVO) or {}).get("chave")
    if chave:
        os.environ.setdefault("ANTHROPIC_API_KEY", chave)


def guardar_chave(chave: str):
    if chave:
        dados.gravar(ARQUIVO, {"chave": chave})
        os.environ["ANTHROPIC_API_KEY"] = chave
    else:
        dados.apagar(ARQUIVO)
        os.environ.pop("ANTHROPIC_API_KEY", None)


def gasto() -> dict:
    """{"mes", "total", "limite"}, em dólares. O limite None quer dizer sem limite."""
    g = dados.ler(GASTO) or {"limite": None}
    mes = date.today().strftime("%Y-%m")
    return g if g.get("mes") == mes else {"mes": mes, "total": 0.0, "limite": g.get("limite")}


def somar_gasto(valor: float) -> dict:
    g = gasto()
    g["total"] += valor
    dados.gravar(GASTO, g)
    return g


def limitar_gasto(limite: float | None):
    dados.gravar(GASTO, gasto() | {"limite": limite})


def passou_do_limite() -> bool:
    g = gasto()
    return g["limite"] is not None and g["total"] >= g["limite"]
