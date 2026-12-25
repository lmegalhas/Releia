"""Servidor web do Releia."""

import base64
from pathlib import Path, PurePath
from typing import Annotated, Literal

from fastapi import FastAPI, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from . import agente, exemplo
from .consertos import Consertador
from .epub import Epub, ErroEpub
from .visao import montar

MAX_ENVIO = 100 * 1024 * 1024
WEB = Path(__file__).parent / "web"

app = FastAPI(title="Releia")
app.mount("/web", StaticFiles(directory=WEB), name="web")


class EditarTexto(BaseModel):
    tipo: Literal["texto"]
    arquivo: str
    bloco: int = Field(ge=0)
    antes: str
    depois: str


class EditarFicha(BaseModel):
    tipo: Literal["ficha"]
    campo: Literal["title", "creator", "language"]
    valor: str


class Unir(BaseModel):
    tipo: Literal["unir"]


Operacoes = TypeAdapter(list[Annotated[EditarTexto | EditarFicha | Unir, Field(discriminator="tipo")]])


class Bloco(BaseModel):
    tipo: str
    texto: str


class Pagina(BaseModel):
    titulo: str
    blocos: list[Bloco]


class Fala(BaseModel):
    papel: Literal["user", "assistant"]
    texto: str


class Pedido(BaseModel):
    titulo: str
    paginas: list[Pagina]
    pagina: int | None = Field(None, ge=0)
    pedido: str = Field(min_length=1, max_length=4000)
    historico: list[Fala] = []


@app.get("/")
def inicio():
    return FileResponse(WEB / "index.html")


@app.get("/api/exemplo")
def api_exemplo():
    return Response(exemplo.criar(), media_type="application/epub+zip")


# Sem async: o trabalho é pesado e roda fora do laço principal. O livro não fica guardado:
# a tela manda sempre o original com a lista de edições, e o servidor refaz o caminho.
@app.post("/api/consertar")
def api_consertar(arquivo: UploadFile, operacoes: str = Form("[]")):
    dados = arquivo.file.read(MAX_ENVIO + 1)
    if len(dados) > MAX_ENVIO:
        raise HTTPException(413, "O ebook passa do limite de 100 MB.")
    try:
        lista = [o.model_dump() for o in Operacoes.validate_json(operacoes)]
        epub = Epub(dados)
        consertador = Consertador(epub)
        consertador.executar(lista)
    except ValidationError as e:
        raise HTTPException(422, "A lista de edições está inválida.") from e
    except ErroEpub as e:
        raise HTTPException(422, str(e)) from e
    return {
        "nome": PurePath(arquivo.filename or "ebook").stem + "-releia.epub",
        "epub": base64.b64encode(epub.salvar()).decode(),
        **montar(consertador),
    }


@app.post("/api/agente")
def api_agente(p: Pedido):
    if p.pagina is not None and p.pagina >= len(p.paginas):
        raise HTTPException(422, "Essa página não existe.")
    d = p.model_dump()
    try:
        return agente.conversar(d["titulo"], d["paginas"], d["pagina"], d["pedido"], d["historico"][-12:])
    except agente.ErroAgente as e:
        raise HTTPException(e.status, str(e)) from e
