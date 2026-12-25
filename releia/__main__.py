"""`python -m releia` ou o programa de dois cliques: liga o servidor e abre o navegador."""

import json
import socket
import sys
import threading
import urllib.request
import webbrowser

import uvicorn

# A estante fica no navegador, presa a este endereço. Por isso a porta não muda.
ENDERECO = ("127.0.0.1", 8000)
URL = "http://{}:{}".format(*ENDERECO)


def ocupada() -> bool:
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(ENDERECO) == 0


def ja_aberto() -> bool:
    try:
        with urllib.request.urlopen(URL + "/api/estado", timeout=3) as r:
            return json.load(r).get("app") == "releia"
    except (OSError, ValueError):
        return False


def main():
    if ocupada():
        if ja_aberto():
            print("O Releia já está aberto. Abrindo a página.")
            webbrowser.open(URL)
            return
        print(f"Outro programa está usando o endereço {URL}. Feche ele e abra o Releia de novo.")
        if getattr(sys, "frozen", False):
            input("Aperte Enter para sair.")
        sys.exit(1)

    from releia.app import app

    print(f"Releia aberto em {URL}\nDeixe esta janela aberta enquanto usa. Para desligar, feche a janela ou aperte Ctrl+C.")
    if "--sem-navegador" not in sys.argv:
        threading.Timer(1.2, webbrowser.open, [URL]).start()
    uvicorn.run(app, host=ENDERECO[0], port=ENDERECO[1], log_level="warning")


if __name__ == "__main__":
    main()
