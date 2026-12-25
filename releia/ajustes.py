"""Chaves da IA e limite de gasto, guardados na pasta de dados."""

import os
from datetime import date

from . import dados
from .provedores import PROVEDORES

ARQUIVO = "ia.json"
GASTO = "gasto.json"


def _chaves() -> dict:
    """{"gemini": "...", "claude": "..."}. Antes do Gemini o arquivo guardava só {"chave"}, do Claude."""
    salvas = dados.ler(ARQUIVO) or {}
    if "chave" in salvas:
        salvas = {"claude": salvas["chave"]}
    return {i: c for i, c in salvas.items() if i in PROVEDORES and c}


def ligar_chaves():
    """Usa as chaves salvas na tela de Ajustes quando o ambiente não traz uma."""
    for provedor, chave in _chaves().items():
        os.environ.setdefault(PROVEDORES[provedor].VARIAVEL, chave)


def guardar_chave(provedor: str, chave: str):
    """Chave vazia apaga a que estava guardada."""
    chaves, variavel = _chaves(), PROVEDORES[provedor].VARIAVEL
    if chave:
        chaves[provedor] = os.environ[variavel] = chave
    else:
        chaves.pop(provedor, None)
        os.environ.pop(variavel, None)
    dados.gravar(ARQUIVO, chaves) if chaves else dados.apagar(ARQUIVO)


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
