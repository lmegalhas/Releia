"""Servidor web do Releia: junta as rotas e protege o acesso."""

import mimetypes
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import ajustes
from .drive.rotas import rotas as drive
from .protecao import Protecao
from .rotas.livro import rotas as livro
from .rotas.revisao import rotas as revisao

WEB = Path(__file__).parent / "web"

ajustes.ligar_chaves()
app = FastAPI(title="Releia", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(Protecao)
for r in (livro, revisao, drive):
    app.include_router(r)
# No Windows, estes tipos vêm do registro, que às vezes está errado. Com o tipo errado, o navegador recusa a tela.
for ext, tipo in {".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".woff2": "font/woff2"}.items():
    mimetypes.add_type(tipo, ext)
app.mount("/web", StaticFiles(directory=WEB), name="web")


@app.get("/")
def inicio():
    return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})
