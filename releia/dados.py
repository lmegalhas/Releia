"""Pasta de dados do Releia neste computador. Os livros não passam por aqui: ficam no navegador."""

import json
import os
from pathlib import Path


def pasta() -> Path:
    p = Path(os.getenv("RELEIA_DADOS") or Path.home() / ".releia")
    p.mkdir(mode=0o700, parents=True, exist_ok=True)
    return p


def ler(nome: str):
    """O JSON guardado, ou None se não existe ou está estragado."""
    try:
        return json.loads((pasta() / nome).read_text("utf-8"))
    except (OSError, ValueError):
        return None


def gravar(nome: str, valor):
    """Grava de uma vez só, em arquivo que apenas o dono lê."""
    destino = pasta() / nome
    provisorio = destino.with_suffix(".novo")
    provisorio.unlink(missing_ok=True)
    with open(os.open(provisorio, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
        json.dump(valor, f, ensure_ascii=False)
    provisorio.replace(destino)


def apagar(nome: str):
    (pasta() / nome).unlink(missing_ok=True)
