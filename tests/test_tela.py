"""Os arquivos da tela: tipos certos, sem cópia velha no navegador e com todos os ícones no lugar."""

import re
import subprocess
import sys

from fastapi.testclient import TestClient

from releia.app import WEB, app


def test_arquivos_da_tela():
    c = TestClient(app, base_url="http://127.0.0.1")
    for nome, tipo in [("tela.js", "text/javascript"), ("estilo.css", "text/css"), ("icones.svg", "image/svg+xml"), ("fontes/literata.woff2", "font/woff2")]:
        r = c.get("/web/" + nome)
        assert r.headers["content-type"].startswith(tipo) and r.headers["cache-control"] == "no-cache"
        assert c.get("/web/" + nome, headers={"If-None-Match": r.headers["etag"]}).status_code == 304
    assert c.get("/api/exemplo/capa").content.startswith(b"\x89PNG")


def test_tipo_errado_no_sistema_nao_atrapalha():
    codigo = ("import mimetypes; mimetypes.add_type('text/plain', '.js'); from releia.app import app; "
              "assert mimetypes.guess_type('tela.js')[0] == 'text/javascript'")
    subprocess.run([sys.executable, "-c", codigo], check=True)


def test_icones_existem():
    tem = set(re.findall(r'<symbol id="(\w+)"', (WEB / "icones.svg").read_text(encoding="utf-8")))
    pagina = (WEB / "index.html").read_text(encoding="utf-8")
    usados = set(re.findall(r"icones\.svg#(\w+)", pagina))
    for js in WEB.glob("*.js"):
        texto = js.read_text(encoding="utf-8")
        usados |= set(re.findall(r'(?:icone|botaoIcone)\("(\w+)"', texto)) | set(re.findall(r'\bicone: "(\w+)"', texto))
        usados |= set(re.findall(r'"(?:discreto|botao)[^"]*", "(\w+)"\)', texto))
    assert len(usados) > 60 and usados <= tem, usados - tem
