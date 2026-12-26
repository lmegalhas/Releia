"""A janela do programa.

A tela é desenhada pelo componente que o próprio sistema oferece (no Windows, o WebView2) e conversa
com o Python por um endereço interno deste computador, em porta sorteada e com uma chave que só esta
janela tem. Nada fica acessível para o navegador nem para a rede.
"""

import json
import logging
import os
import socket
import sys
import threading
import time
import urllib.request
from pathlib import Path

from . import biblioteca, computador, dados, protecao

NOME, ABERTO, TAMANHO = "Releia", "aberto.json", "janela.json"
MENOR = (640, 420)
log = logging.getLogger("releia")


def chamar_o_que_ja_esta_aberto(arquivo: str | None) -> bool:
    d = dados.ler(ABERTO)
    if not d:
        return False
    pedido = urllib.request.Request(f"http://127.0.0.1:{d['porta']}/api/computador/chamar", json.dumps({"arquivo": arquivo}).encode(),
                                    {"Content-Type": "application/json", protecao.CABECALHO: d["chave"]})
    try:
        # Sem o proxy do sistema: a conversa é dentro do computador.
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(pedido, timeout=5) as r:
            json.load(r)
        return True
    except (OSError, ValueError):
        return False  # o programa foi derrubado e deixou o recado para trás


def ligar_servidor() -> int:
    import uvicorn

    from .app import app

    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    # Sem log_config: o programa instalado não tem terminal para escrever.
    servidor = uvicorn.Server(uvicorn.Config(app, log_config=None, log_level="warning", access_log=False))
    threading.Thread(target=servidor.run, kwargs={"sockets": [s]}, daemon=True).start()
    limite = time.time() + 20
    while not servidor.started:
        if time.time() > limite:
            raise RuntimeError("A parte interna do programa não respondeu.")
        time.sleep(0.02)
    return s.getsockname()[1]


class Janela:
    def __init__(self, webview, endereco: str):
        self.webview, self.pode_fechar, self.esperando_desde = webview, False, None
        t = dados.ler(TAMANHO) or {}
        self.largura, self.altura, self.cheia = max(MENOR[0], t.get("largura", 1360)), max(MENOR[1], t.get("altura", 860)), bool(t.get("cheia"))
        self.endereco = endereco
        self.w = w = webview.create_window(NOME, html="<title>Releia</title>", width=self.largura, height=self.altura, maximized=self.cheia, min_size=MENOR,
                                           background_color="#F9FBFD", text_select=True, zoomable=True)
        w.events.closing += self.ao_fechar
        w.events.resized += self.ao_mudar_tamanho
        w.events.maximized += lambda: setattr(self, "cheia", True)
        w.events.restored += lambda: setattr(self, "cheia", False)
        computador.salvar_como, computador.fechar = self.salvar_como, self.fechar
        computador.mostrar, computador.mudar_titulo = self.mostrar, w.set_title

    def carregar(self):
        """Roda quando a janela já existe."""
        self.w.events.loaded.wait(20)
        if sys.platform == "win32":
            try:
                self.acertar_windows()
            except Exception:
                log.exception("A janela abriu sem os acertos do Windows")
        self.w.load_url(self.endereco)

    def acertar_windows(self):
        from System import Action
        from System.Drawing import Point, Size
        from System.Windows.Forms import FormWindowState, Screen

        form = self.w.native

        def acertar():
            # O menu do botão direito precisa ser ligado antes de a tela abrir.
            form.browser.webview.CoreWebView2.Settings.AreDefaultContextMenusEnabled = True
            livre = Screen.FromControl(form).WorkingArea
            if form.WindowState == FormWindowState.Normal and (form.Width > livre.Width or form.Height > livre.Height):
                largura, altura = min(form.Width, livre.Width), min(form.Height, livre.Height)
                form.Size = Size(largura, altura)
                form.Location = Point(livre.X + (livre.Width - largura) // 2, livre.Y + (livre.Height - altura) // 2)
        form.Invoke(Action(acertar))

    def ao_mudar_tamanho(self, largura, altura):
        if not self.cheia and largura >= MENOR[0] and altura >= MENOR[1]:  # minimizada, ela diz um tamanho minúsculo
            self.largura, self.altura = int(largura), int(altura)

    def ao_fechar(self):
        """Pede para a tela guardar o que falta. Um segundo clique em fechar, depois de um tempo, fecha de qualquer jeito."""
        if self.pode_fechar or (self.esperando_desde and time.time() - self.esperando_desde > 4):
            return True
        self.esperando_desde = self.esperando_desde or time.time()
        return not computador.avisar("fechar")

    def fechar(self, agora: bool):
        self.esperando_desde = None  # a tela respondeu: não está travada
        if agora:
            self.pode_fechar = True
            self.w.destroy()

    def mostrar(self):
        self.w.restore()
        self.w.show()
        self.w.on_top = True
        self.w.on_top = False

    def salvar_como(self, nome: str) -> Path | None:
        final = Path(nome).suffix
        tipos = {".epub": "Livro EPUB", ".pdf": "PDF", ".docx": "Documento do Word", ".releia": "Projeto do Releia"}
        ultima = computador.ultimo.parent if computador.ultimo else next((p for p in (Path.home() / "Documents", Path.home() / "Documentos") if p.is_dir()), Path.home())
        r = self.w.create_file_dialog(self.webview.FileDialog.SAVE, directory=str(ultima), save_filename=nome,
                                      file_types=(f"{tipos[final]} (*{final})",) if final in tipos else ())
        caminho = r if isinstance(r, str) else r[0] if r else None
        if not caminho:
            return None
        return Path(caminho) if Path(caminho).suffix.lower() == final.lower() else Path(caminho + final)


def abrir(arquivo: str | None = None):
    if chamar_o_que_ja_esta_aberto(arquivo):
        return
    import webview

    webview.settings["ALLOW_FILE_URLS"] = False
    if porta_de_teste := os.getenv("RELEIA_PORTA_DE_TESTE"):
        webview.settings["REMOTE_DEBUGGING_PORT"] = int(porta_de_teste)
    biblioteca.pasta()
    computador.pedir_para_abrir(arquivo)
    chave, porta = protecao.trancar(), ligar_servidor()
    dados.gravar(ABERTO, {"porta": porta, "chave": chave})
    j = Janela(webview, f"http://127.0.0.1:{porta}/?chave={chave}")
    try:
        webview.start(j.carregar, gui="edgechromium" if sys.platform == "win32" else None)
    finally:
        dados.gravar(TAMANHO, {"largura": j.largura, "altura": j.altura, "cheia": j.cheia})
        dados.apagar(ABERTO)
