"""`python -m releia` ou o programa instalado: abre a janela do Releia."""

import logging
import os
import sys

from . import dados

SEM_WEBVIEW2 = ("O Releia precisa do WebView2, uma peça da Microsoft que já vem no Windows 11 e na maioria dos Windows 10.\n\n"
                "Quer abrir a página da Microsoft para instalar?")


def recado(texto: str, pergunta=False) -> bool:
    """Janela simples do sistema, para quando a do Releia não consegue abrir."""
    if sys.platform != "win32":
        print(texto, file=sys.stderr)
        return False
    import ctypes
    return ctypes.windll.user32.MessageBoxW(None, texto, "Releia", 0x24 if pergunta else 0x10) == 6


def falta_webview2() -> bool:
    if sys.platform != "win32":
        return False
    import winreg
    cliente = r"Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
    for raiz, caminho in ((winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node"), (winreg.HKEY_LOCAL_MACHINE, "SOFTWARE"), (winreg.HKEY_CURRENT_USER, "Software")):
        try:
            with winreg.OpenKey(raiz, rf"{caminho}\{cliente}") as c:
                if winreg.QueryValueEx(c, "pv")[0] not in ("", "0.0.0.0"):
                    return False
        except OSError:
            pass
    return True


def main():
    logging.basicConfig(filename=dados.pasta() / "releia.log", level=logging.WARNING, encoding="utf-8",
                        format="%(asctime)s %(name)s %(levelname)s %(message)s")
    if falta_webview2():
        if recado(SEM_WEBVIEW2, pergunta=True):
            import webbrowser
            webbrowser.open("https://developer.microsoft.com/microsoft-edge/webview2/consumer/")
        return 1
    try:
        from .janela import abrir
        abrir(next((os.path.abspath(a) for a in sys.argv[1:] if not a.startswith("-")), None))
    except Exception as e:
        logging.exception("O programa parou")
        recado(f"O Releia não conseguiu abrir.\n\n{e}\n\nOs detalhes estão em {dados.pasta() / 'releia.log'}")
        return 1
    return 0


def sair(codigo: int):
    """Encerra na hora. A esta altura está tudo gravado, e no Windows a saída comum pode ficar presa no componente da janela."""
    logging.shutdown()
    os._exit(codigo)


def programa():
    sair(main())


if __name__ == "__main__":
    programa()
