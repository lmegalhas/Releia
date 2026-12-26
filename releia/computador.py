"""O que a tela pede ao computador: escolher onde salvar, abrir pastas e links, fechar o programa.

Quem faz de verdade é a janela (janela.py), que liga as funções daqui quando abre. A janela também
manda avisos para a tela por `avisar`, por exemplo quando a pessoa clica em fechar.
"""

import asyncio
import os
import subprocess
import sys
import webbrowser
from pathlib import Path

ouvintes: set[tuple[asyncio.AbstractEventLoop, asyncio.Queue]] = set()
pedido: Path | None = None  # livro que o sistema mandou abrir
ultimo: Path | None = None  # último arquivo salvo


def _sem_janela(*_):
    raise RuntimeError("A janela do Releia não está aberta.")


salvar_como = _sem_janela  # (nome sugerido) -> Path, ou None se a pessoa desistiu
fechar = _sem_janela
mudar_titulo = _sem_janela
mostrar = _sem_janela


def avisar(texto: str) -> bool:
    """Manda o aviso para a tela. Devolve se tinha tela para ouvir."""
    for laco, fila in list(ouvintes):
        laco.call_soon_threadsafe(fila.put_nowait, texto)
    return bool(ouvintes)


def pedir_para_abrir(caminho: str | None):
    global pedido
    if caminho and Path(caminho).is_file():
        pedido = Path(caminho)
        avisar("abrir")


def recado(texto: str, pergunta=False) -> bool:
    """Janela simples do sistema, para quando a do Releia não consegue abrir."""
    if sys.platform != "win32":
        print(texto, file=sys.stderr)
        return False
    import ctypes
    return ctypes.windll.user32.MessageBoxW(None, texto, "Releia", 0x24 if pergunta else 0x10) == 6


def abrir_link(url: str):
    webbrowser.open(url)


def abrir_pasta(pasta: Path):
    if sys.platform == "win32":
        os.startfile(pasta)
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(pasta)])
