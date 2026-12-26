"""A parte interna do Releia: junta as rotas, entrega a tela e protege o acesso."""

import json
import mimetypes
from html import escape
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from . import ajustes, dados
from .drive.rotas import rotas as drive
from .protecao import Protecao
from .rotas.computador import PREFERENCIAS
from .rotas.computador import rotas as computador
from .rotas.livro import rotas as livro
from .rotas.revisao import rotas as revisao

WEB = Path(__file__).parent / "web"

ajustes.ligar_chaves()
app = FastAPI(title="Releia", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(Protecao)
for r in (livro, revisao, drive, computador):
    app.include_router(r)
# No Windows, estes tipos vêm do registro, que às vezes está errado. Com o tipo errado, a tela não abre.
for ext, tipo in {".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".woff2": "font/woff2"}.items():
    mimetypes.add_type(tipo, ext)
app.mount("/web", StaticFiles(directory=WEB), name="web")


@app.get("/")
def inicio():
    # As preferências vão junto com a página, para a tela já abrir do jeito que a pessoa deixou.
    pagina = (WEB / "index.html").read_text("utf-8")
    preferencias = escape(json.dumps(dados.ler(PREFERENCIAS) or {}, ensure_ascii=False))
    return HTMLResponse(pagina.replace('name="preferencias" content="{}"', f'name="preferencias" content="{preferencias}"'),
                        headers={"Cache-Control": "no-store"})
