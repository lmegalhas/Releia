"""A janela do programa.

A tela é desenhada pelo componente que o próprio sistema oferece (no Windows, o WebView2) e conversa
com o Python por um endereço interno deste computador, em porta sorteada e com uma chave que só esta
janela tem. Nada fica acessível para o navegador nem para a rede.
"""

import faulthandler
import json
import logging
import os
import socket
import sys
import threading
import time
import urllib.request
from html import escape
from pathlib import Path

from . import biblioteca, computador, dados, protecao

NOME, ABERTO, TAMANHO = "Releia", "aberto.json", "janela.json"
MENOR = (640, 420)
ESPERA = """<title>Releia</title><body style="margin:0;height:100vh;display:grid;place-items:center;background:#f9fbfd;color:#444746;font:17px 'Segoe UI',system-ui,sans-serif">
<p style="max-width:30em;padding:24px;line-height:1.5">%s</p>"""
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


def pegar_trava():
    """Só um Releia por vez usa a pasta de ajustes. O sistema solta a trava sozinho se o programa cair."""
    f = open(dados.pasta() / "aberto.trava", "ab")
    try:
        if sys.platform == "win32":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return f
    except OSError:
        f.close()
        return None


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
    def __init__(self, webview, chave: str):
        self.webview, self.pode_fechar, self.esperando_desde, self.minimizada, self.registro = webview, False, None, False, None
        t = dados.ler(TAMANHO) or {}
        self.largura, self.altura, self.cheia = max(MENOR[0], t.get("largura", 1360)), max(MENOR[1], t.get("altura", 860)), bool(t.get("cheia"))
        self.chave = chave
        self.w = w = webview.create_window(NOME, html=ESPERA % "Abrindo o Releia…", width=self.largura, height=self.altura, maximized=self.cheia, min_size=MENOR,
                                           background_color="#F9FBFD", text_select=True, zoomable=True)
        w.events.closing += self.ao_fechar
        w.events.resized += self.ao_mudar_tamanho
        w.events.minimized += lambda: self.ao_mudar_estado(minimizada=True)
        w.events.maximized += lambda: self.ao_mudar_estado(cheia=True)
        w.events.restored += lambda: self.ao_mudar_estado(cheia=False)
        computador.salvar_como, computador.fechar = self.salvar_como, self.fechar
        computador.mostrar, computador.mudar_titulo = self.mostrar, w.set_title

    def carregar(self):
        """Roda enquanto a janela abre. O resto do programa leva alguns segundos para carregar, e a janela também."""
        pronta = self.w.events.loaded
        try:
            porta = ligar_servidor()
            dados.gravar(ABERTO, {"porta": porta, "chave": self.chave})
            if not pronta.wait(90):
                raise RuntimeError("A peça do sistema que desenha a tela não iniciou. Reinicie o computador e tente de novo.")
            if sys.platform == "win32":
                try:
                    self.acertar_windows()
                except Exception:
                    log.exception("A janela abriu sem os acertos do Windows")
            self.w.load_url(f"http://127.0.0.1:{porta}/?chave={self.chave}")
        except Exception as e:
            log.exception("O programa não carregou")
            texto = f"O Releia não conseguiu abrir. {e} Os detalhes estão em {dados.pasta() / 'releia.log'}"
            if pronta.is_set():
                self.w.load_html(ESPERA % escape(texto))
            else:
                computador.recado(texto)
                self.fechar(True)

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

    def ao_mudar_estado(self, cheia=None, minimizada=False):
        self.minimizada = minimizada
        if cheia is not None:
            self.cheia = cheia

    def ao_mudar_tamanho(self, largura, altura):
        if not self.cheia and largura >= MENOR[0] and altura >= MENOR[1]:  # minimizada, ela diz um tamanho minúsculo
            self.largura, self.altura = int(largura), int(altura)

    def ao_fechar(self):
        """Pede para a tela guardar o que falta. Um segundo clique em fechar, depois de um tempo, fecha de qualquer jeito."""
        if self.pode_fechar or (self.esperando_desde and time.time() - self.esperando_desde > 4):
            return self.encerrar()
        self.esperando_desde = self.esperando_desde or time.time()
        return False if computador.avisar("fechar") else self.encerrar()

    def encerrar(self):
        """Daqui em diante está tudo salvo. Se o sistema prender o programa na saída, ele se encerra sozinho e anota onde parou."""
        if not self.registro:
            self.registro = open(dados.pasta() / "releia.log", "ab")
            faulthandler.dump_traceback_later(8, exit=True, file=self.registro)
        return True

    def fechar(self, agora: bool):
        self.esperando_desde = None  # a tela respondeu: não está travada
        if agora:
            self.pode_fechar = True
            self.w.destroy()

    def mostrar(self):
        if sys.platform == "win32":
            return self.mostrar_windows()
        if self.minimizada:
            self.w.maximize() if self.cheia else self.w.restore()
        self.w.show()
        self.w.on_top = True
        self.w.on_top = False

    def mostrar_windows(self):
        # Tudo na linha da própria janela, e sem esperar por ela. O `on_top` da biblioteca mexe na janela de fora,
        # segurando o Python: se a janela precisasse dele no mesmo instante, um esperava o outro para sempre.
        from System import Action
        from System.Windows.Forms import FormWindowState

        form = self.w.native
        if not form or not form.IsHandleCreated:
            return  # ainda está abrindo: já vai aparecer

        def trazer():
            if form.WindowState == FormWindowState.Minimized:
                form.WindowState = FormWindowState.Maximized if self.cheia else FormWindowState.Normal
            form.TopMost = True
            form.TopMost = False
            form.Activate()
        form.BeginInvoke(Action(trazer))

    def salvar_como_windows(self, nome: str, pasta: str, final: str, tipo: str) -> str | None:
        # Na linha da janela, como o Windows pede. A biblioteca abre a pergunta em outra, e às vezes ela fica presa.
        from System import Action
        from System.Windows.Forms import DialogResult, SaveFileDialog

        form, escolhido = self.w.native, []

        def perguntar():
            d = SaveFileDialog()
            d.Filter, d.DefaultExt = f"{tipo} (*{final})|*{final}", final.lstrip(".")
            d.InitialDirectory, d.FileName, d.RestoreDirectory = pasta, nome, True
            if d.ShowDialog(form) == DialogResult.OK:
                escolhido.append(str(d.FileName))
        form.Invoke(Action(perguntar))
        return escolhido[0] if escolhido else None

    def salvar_como(self, nome: str) -> Path | None:
        final = Path(nome).suffix
        tipos = {".epub": "Livro EPUB", ".pdf": "PDF", ".docx": "Documento do Word", ".releia": "Projeto do Releia"}
        ultima = computador.ultimo.parent if computador.ultimo else next((p for p in (Path.home() / "Documents", Path.home() / "Documentos") if p.is_dir()), Path.home())
        if sys.platform == "win32":
            caminho = self.salvar_como_windows(nome, str(ultima), final, tipos.get(final, "Arquivo"))
        else:
            r = self.w.create_file_dialog(self.webview.FileDialog.SAVE, directory=str(ultima), save_filename=nome,
                                          file_types=(f"{tipos[final]} (*{final})",) if final in tipos else ())
            caminho = r if isinstance(r, str) else r[0] if r else None
        if not caminho:
            return None
        if Path(caminho).suffix.lower() == final.lower():
            return Path(caminho)
        # Com o final completado aqui, o sistema não perguntou se podia substituir: nunca passa por cima.
        p, n = Path(caminho + final), 2
        while p.exists():
            p, n = Path(f"{caminho} ({n}){final}"), n + 1
        return p


def abrir(arquivo: str | None = None):
    trava, limite = pegar_trava(), time.time() + 100
    while not trava:
        # O outro pode ainda estar abrindo, como em dois cliques seguidos no atalho.
        if chamar_o_que_ja_esta_aberto(arquivo):
            return
        if time.time() > limite:
            raise RuntimeError("Ele já está aberto, mas não responde. Encerre o Releia no Gerenciador de Tarefas e tente de novo.")
        time.sleep(0.3)
        trava = pegar_trava()
    import webview

    webview.settings["ALLOW_FILE_URLS"] = False
    if porta_de_teste := os.getenv("RELEIA_PORTA_DE_TESTE"):
        webview.settings["REMOTE_DEBUGGING_PORT"] = int(porta_de_teste)
    biblioteca.pasta()
    computador.pedir_para_abrir(arquivo)
    j = Janela(webview, protecao.trancar())
    try:
        # A pasta da janela guarda só o que o componente cria para si; fixa, o programa abre mais rápido.
        webview.start(j.carregar, gui="edgechromium" if sys.platform == "win32" else None, private_mode=False, storage_path=str(dados.pasta() / "janela"))
    finally:
        dados.gravar(TAMANHO, {"largura": j.largura, "altura": j.altura, "cheia": j.cheia})
        dados.apagar(ABERTO)
        trava.close()
