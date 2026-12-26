"""Usa o programa pronto como uma pessoa usaria, na janela de verdade, e confere o que ficou no disco.

    python empacotar/conferir.py "C:\\...\\Releia.exe"
"""

import base64
import contextlib
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

import websocket

PORTA, WINDOWS = "9333", sys.platform == "win32"
sem_proxy = urllib.request.build_opener(urllib.request.ProxyHandler({}))
EXPORTAR = """(async formato => {
  const f = new FormData();
  f.append("arquivo", await (await fetch("/api/exemplo")).blob(), "livro.epub");
  f.append("formato", formato);
  const r = await fetch("/api/exportar", {method: "POST", body: f}), b = new Uint8Array(await r.arrayBuffer());
  return [r.status, b.length, String.fromCharCode(...b.slice(0, 4))];
})"""


class Tela:
    """Mexe na tela pela porta de teste do componente que a desenha."""

    def __init__(self, endereco):
        self.ws, self.n = websocket.create_connection(endereco, timeout=60, suppress_origin=True, http_no_proxy=["*"]), 0

    def mandar(self, metodo, **dados):
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": metodo, "params": dados}))
        while (r := json.loads(self.ws.recv())).get("id") != self.n:
            pass
        assert "error" not in r, r
        return r["result"]

    def js(self, codigo):
        r = self.mandar("Runtime.evaluate", expression=codigo, awaitPromise=True, returnByValue=True, userGesture=True)
        assert "exceptionDetails" not in r, r["exceptionDetails"]
        return r["result"].get("value")

    def esperar(self, codigo, segundos=20):
        return esperar(lambda: self.js(codigo), segundos, codigo)

    def clicar(self, seletor):
        self.esperar(f"!!document.querySelector({seletor!r})?.checkVisibility()")
        self.js(f"document.querySelector({seletor!r}).click()")

    def escrever(self, texto, posicao):
        """Escreve no primeiro parágrafo, depois de tantas letras."""
        self.js(f"""document.getElementById("papel").focus(); getSelection().collapse(document.querySelector("#papel p").firstChild, {posicao})""")
        for letra in texto:
            self.mandar("Input.insertText", text=letra)


def esperar(que, segundos, o_que):
    limite = time.time() + segundos
    while time.time() < limite:
        if r := que():
            return r
        time.sleep(0.25)
    raise SystemExit(f"Demorou demais: {o_que}")


def janelas(pid):
    """As janelas visíveis do programa no Windows: (número, tipo, título)."""
    import ctypes
    from ctypes import wintypes
    u, achadas = ctypes.windll.user32, []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def ver(janela, _):
        dono, tipo, titulo = wintypes.DWORD(), ctypes.create_unicode_buffer(200), ctypes.create_unicode_buffer(200)
        u.GetWindowThreadProcessId(janela, ctypes.byref(dono))
        if dono.value == pid and u.IsWindowVisible(janela):
            u.GetClassNameW(janela, tipo, 200)
            u.GetWindowTextW(janela, titulo, 200)
            achadas.append((janela, tipo.value, titulo.value))
        return True
    u.EnumWindows(ver, 0)
    return achadas


def responder_salvar_como(pid, botao):
    """Aperta Salvar (1) ou Cancelar (2) na janela do Windows, até ela sumir."""
    import ctypes
    esperar(lambda: any(tipo == "#32770" for _, tipo, _ in janelas(pid)), 15, "a janela Salvar como")

    def apertar():
        abertas = [n for n, tipo, _ in janelas(pid) if tipo == "#32770"]
        for n in abertas:
            ctypes.windll.user32.PostMessageW(n, 0x0111, botao, 0)
        time.sleep(0.5)
        return not abertas
    esperar(apertar, 15, "o Salvar como fechar")


def insistir(p, dados: Path, vezes=150):
    """Chama a janela para a frente muitas vezes enquanto ela trabalha. Já houve uma trava aqui, que só aparecia às vezes."""
    aberto = json.loads((dados / "aberto.json").read_text())
    p.js("window.aperto = setInterval(() => fetch('/api/computador').catch(() => {}), 4), 0")
    inicio = time.time()
    for n in range(vezes):
        pedido = urllib.request.Request(f"http://127.0.0.1:{aberto['porta']}/api/computador/chamar", b"{}",
                                        {"Content-Type": "application/json", "X-Releia-Chave": aberto["chave"]})
        try:
            sem_proxy.open(pedido, timeout=10).read()
        except OSError as e:
            raise SystemExit(f"A janela travou na chamada {n + 1}: {e}")
    p.js("clearInterval(window.aperto)")
    print(f"Chamada {vezes} vezes em {time.time() - inicio:.1f} s, sem travar.")


def medir_janela():
    import ctypes
    from ctypes import wintypes
    u, r = ctypes.windll.user32, wintypes.RECT()
    janela = esperar(lambda: u.FindWindowW(None, "O farol da ilha torta · Releia"), 10, "o título da janela")
    u.GetWindowRect(janela, ctypes.byref(r))
    tela = u.GetSystemMetrics(0), u.GetSystemMetrics(1)
    print("Janela:", (r.left, r.top, r.right, r.bottom), "na tela de", tela)
    assert r.right - r.left <= tela[0] and r.bottom - r.top <= tela[1], "A janela não cabe na tela."


def fechar_janela(programa):
    if WINDOWS:
        subprocess.run(["taskkill", "/PID", str(programa.pid)], check=True)  # sem /F: é o mesmo que clicar no X
        return
    from Xlib import X, display
    from Xlib.protocol import event
    d = display.Display()
    atomo = d.intern_atom
    for w in d.screen().root.query_tree().children:
        if "Releia" in (w.get_wm_name() or ""):
            w.send_event(event.ClientMessage(window=w, client_type=atomo("WM_PROTOCOLS"), data=(32, [atomo("WM_DELETE_WINDOW"), X.CurrentTime, 0, 0, 0])))
    d.sync()


def usar(comando, base: Path, foto=None):
    livros, dados = base / "livros", base / "dados"
    ambiente = {**os.environ, "RELEIA_DADOS": str(dados), "RELEIA_LIVROS": str(livros), "RELEIA_PORTA_DE_TESTE": PORTA}
    # Dois cliques impacientes no atalho: só um fica aberto.
    inicio, dois = time.time(), [subprocess.Popen(comando, env=ambiente) for _ in range(2)]
    programa = dois[0]
    try:
        def achar_tela():
            assert any(x.poll() is None for x in dois), "O programa fechou sozinho."
            try:
                with sem_proxy.open(f"http://127.0.0.1:{PORTA}/json", timeout=2) as r:
                    return next((x["webSocketDebuggerUrl"] for x in json.load(r) if x["url"].startswith("http://127.0.0.1:")), None)
            except OSError:
                return None
        p = Tela(esperar(achar_tela, 100, "a janela abrir"))
        p.esperar("document.readyState === 'complete' && document.getElementById('exemplo')?.checkVisibility()")
        print(f"A janela abriu em {time.time() - inicio:.1f} s.")

        esperar(lambda: any(x.poll() is not None for x in dois), 30, "o segundo programa dar lugar ao primeiro")
        assert sorted(str(x.poll()) for x in dois) == ["0", "None"], [x.poll() for x in dois]
        programa = next(x for x in dois if x.poll() is None)
        print("Aberto duas vezes seguidas, ficou uma janela só.")
        insistir(p, dados)

        p.clicar("#exemplo")
        p.esperar("!document.getElementById('editor').hidden || document.getElementById('erro-inicio').textContent")
        assert p.js("!document.getElementById('editor').hidden"), p.js("document.getElementById('erro-inicio').textContent")
        p.escrever(" sim ", 1)
        pasta = livros / "O farol da ilha torta"
        esperar(lambda: (pasta / "edicao.json").exists() and " sim " in (pasta / "edicao.json").read_text("utf-8"), 15, "salvar o livro no disco")
        p.esperar("document.getElementById('estado').innerText.includes('Salvo no computador')")
        print("Livro no disco:", sorted(a.name for a in pasta.iterdir()))
        if WINDOWS:
            medir_janela()
        if foto:
            time.sleep(1)
            if WINDOWS:
                from PIL import ImageGrab
                ImageGrab.grab().save(Path(foto).with_name("tela-inteira.png"))
            Path(foto).write_bytes(base64.b64decode(p.mandar("Page.captureScreenshot", format="png")["data"]))

        for formato, comeco in (("epub", "PK"), ("docx", "PK"), ("pdf", "%PDF")):
            situacao, tamanho, primeiros = p.js(f"{EXPORTAR}({formato!r})")
            assert situacao == 200 and primeiros.startswith(comeco), (formato, situacao, primeiros)
            print(formato, tamanho, "bytes")

        aberto = json.loads((dados / "aberto.json").read_text())
        try:
            sem_proxy.open(f"http://127.0.0.1:{aberto['porta']}/api/livros", timeout=5)
            raise SystemExit("Outro programa conseguiu ler os livros.")
        except urllib.error.HTTPError as e:
            assert e.code == 403, e.code
        print("Fechado para quem é de fora.")

        if WINDOWS:
            p.clicar("#publicar")
            for _ in range(6):
                p.js("document.querySelector('.aviso-exportar').textContent = ''")
                p.clicar("#janela .formato .botao:enabled")
                responder_salvar_como(programa.pid, 2)
                p.esperar("document.querySelector('.aviso-exportar').textContent === 'Nada foi salvo.'")
            print("Desistir do Salvar como, 6 vezes: tudo bem.")
            p.clicar("#janela .formato .botao:enabled")
            responder_salvar_como(programa.pid, 1)
            aviso = p.esperar("document.getElementById('recado').matches(':popover-open') && document.querySelector('#recado span').textContent")
            salvo = Path(aviso.removeprefix("Salvo em ").strip())
            assert salvo.read_bytes()[:2] == b"PK", aviso
            salvo.unlink()
            print("Salvar como:", salvo)
            p.js("document.getElementById('janela').close()")

        conto = base / "conto.txt"
        conto.write_text("Capítulo 1\n\nEra uma vez.\n\nCapítulo 2\n\nFim.", "utf-8")
        assert subprocess.run([*comando, str(conto)], env=ambiente, timeout=40).returncode == 0
        p.esperar("document.getElementById('titulo').value === 'conto' && !document.getElementById('editor').hidden")
        print("Um arquivo do computador abriu na mesma janela.")

        apagar = "(async () => { const l = (await (await fetch('/api/livros')).json()).find(x => x.titulo.startsWith('O farol')); return (await fetch('/api/livros/' + l.id, {method: 'DELETE'})).status; })()"
        assert p.js(apagar) == 200 and not pasta.exists(), "O livro não foi para a Lixeira."
        print("Livro apagado foi para a Lixeira.")

        p.escrever(" única", 3)
        fechar_janela(programa)
        assert programa.wait(20) == 0, programa.returncode
        assert "Era única uma vez" in (livros / "conto" / "edicao.json").read_text("utf-8"), "A última palavra se perdeu ao fechar."
        assert not (dados / "aberto.json").exists()
        print("Fechou guardando a última palavra.")
    except (Exception, SystemExit):
        if programa.poll() is None and "p" in locals():
            if WINDOWS:
                print("Janelas:", janelas(programa.pid))
            p.ws.settimeout(5)
            with contextlib.suppress(Exception):  # a tela pode estar travada: vale o erro de antes
                print("Na tela:", p.js("[document.hasFocus(), document.getElementById('estado').innerText, document.getElementById('recado').innerText, document.querySelector('#papel p')?.innerText].join(' | ')"))
        raise
    finally:
        for x in dois:
            if x.poll() is None:
                x.kill()
        registro = dados / "releia.log"
        if registro.exists() and registro.stat().st_size:
            print("releia.log:", registro.read_text("utf-8")[-4000:])


if WINDOWS:
    sys.stdout.reconfigure(encoding="utf-8")
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
    usar(sys.argv[1].split("|"), Path(t), *sys.argv[2:3])
print("Tudo certo.")
