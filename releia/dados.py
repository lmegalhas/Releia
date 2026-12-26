"""Pasta de ajustes do Releia neste computador e o jeito seguro de gravar arquivos."""

import json
import os
import time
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


def gravar_em(destino: Path, conteudo: bytes):
    """Troca o arquivo inteiro de uma vez: se a luz cair no meio, fica o de antes. Só o dono lê."""
    provisorio = destino.with_name(destino.name + ".novo")
    provisorio.unlink(missing_ok=True)
    with open(os.open(provisorio, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600), "wb") as f:
        f.write(conteudo)
        f.flush()
        os.fsync(f.fileno())
    for espera in (0.05, 0.1, 0.2, 0.4, 0.8, None):
        try:
            return provisorio.replace(destino)
        except PermissionError:
            # No Windows, o antivírus pode estar lendo o arquivo neste instante.
            if espera is None:
                raise
            time.sleep(espera)


def gravar(nome: str, valor):
    gravar_em(pasta() / nome, json.dumps(valor, ensure_ascii=False).encode())


def apagar(nome: str):
    (pasta() / nome).unlink(missing_ok=True)
