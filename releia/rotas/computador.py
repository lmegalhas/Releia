"""Endereços da biblioteca no disco e do que depende do computador."""

import asyncio
import json
import os
from typing import Literal
from urllib.parse import quote, urlsplit

from fastapi import APIRouter, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from .. import biblioteca, computador, dados
from .livro import MAX_ENVIO

rotas = APIRouter(prefix="/api")
PREFERENCIAS = "preferencias.json"


class Ficha(BaseModel):
    id: str = Field(pattern=r"^[\w-]{1,64}$")
    titulo: str = Field(max_length=1000)
    data: int
    capa: str | None = None


def erro(e: Exception) -> HTTPException:
    if isinstance(e, biblioteca.ErroBiblioteca):
        return HTTPException(404 if isinstance(e, biblioteca.Sumiu) else 422, str(e))
    if isinstance(e, PermissionError):
        return HTTPException(500, f"O sistema não deu permissão para usar {e.filename or 'a pasta'}. Se ele estiver aberto em outro programa, feche e tente de novo.")
    if isinstance(e, OSError) and e.errno == 28:
        return HTTPException(507, "O disco está cheio.")
    return HTTPException(500, f"O computador não deixou gravar ou ler o arquivo: {getattr(e, 'strerror', None) or e}.")


FALHAS = (biblioteca.ErroBiblioteca, OSError)


# ---------- livros ----------

@rotas.get("/livros")
def listar():
    try:
        return biblioteca.listar()
    except FALHAS as e:
        raise erro(e) from e


@rotas.put("/livros")
def guardar(ficha: UploadFile, edicao: UploadFile, original: UploadFile | None = None, fonte: UploadFile | None = None):
    try:
        f = Ficha.model_validate_json(ficha.file.read()).model_dump()
        conteudo = edicao.file.read()
        TypeAdapter(dict).validate_json(conteudo)
    except ValidationError as e:
        raise HTTPException(422, "O livro veio incompleto e não foi gravado.") from e
    try:
        biblioteca.guardar(f, conteudo, *[a and (a.filename or "livro.epub", a.file.read()) for a in (original, fonte)])
    except FALHAS as e:
        raise erro(e) from e


@rotas.get("/livros/{id_}")
def ler(id_: str):
    try:
        return Response(biblioteca.ler(id_), media_type="application/json")
    except FALHAS as e:
        raise erro(e) from e


@rotas.get("/livros/{id_}/{qual}")
def arquivo(id_: str, qual: Literal["original", "fonte"]):
    try:
        return FileResponse(biblioteca.arquivo(id_, qual), media_type="application/octet-stream")
    except FALHAS as e:
        raise erro(e) from e


@rotas.delete("/livros/{id_}")
def apagar(id_: str):
    try:
        biblioteca.apagar(id_)
    except FALHAS as e:
        raise erro(e) from e


# ---------- preferências ----------

@rotas.put("/preferencias")
def preferencias(d: dict):
    if len(json.dumps(d)) > 20_000:
        raise HTTPException(413, "Preferências grandes demais.")
    dados.gravar(PREFERENCIAS, d)


# ---------- sistema ----------

@rotas.get("/computador")
def situacao():
    return {"pasta": str(biblioteca.pasta())}


@rotas.post("/computador/salvar")
def salvar(arquivo: UploadFile):
    """Pergunta onde salvar e grava. Devolve o caminho, ou null se a pessoa desistiu."""
    destino = computador.salvar_como(arquivo.filename or "livro")
    if destino:
        try:
            dados.gravar_em(destino, arquivo.file.read())
        except OSError as e:
            raise erro(e) from e
        computador.ultimo = destino
    return {"caminho": destino and str(destino)}


class Link(BaseModel):
    url: str = Field(max_length=4000)


@rotas.post("/computador/link")
def link(d: Link):
    if urlsplit(d.url).scheme not in ("http", "https"):
        raise HTTPException(422, "Só dá para abrir endereços da internet.")
    computador.abrir_link(d.url)


@rotas.post("/computador/pasta/{qual}")
def pasta(qual: Literal["livros", "salvo"]):
    alvo = biblioteca.pasta() if qual == "livros" else computador.ultimo and computador.ultimo.parent
    if alvo and alvo.is_dir():
        computador.abrir_pasta(alvo)


class Titulo(BaseModel):
    titulo: str = Field(max_length=1000)


@rotas.post("/computador/titulo")
def titulo(d: Titulo):
    computador.mudar_titulo(d.titulo)


@rotas.get("/computador/pedido")
def pedido():
    """O livro que a pessoa abriu com dois cliques no arquivo. Cada pedido vale uma vez."""
    p, computador.pedido = computador.pedido, None
    if not p:
        return Response(status_code=204)
    try:
        if p.stat().st_size > MAX_ENVIO:
            raise HTTPException(413, "O arquivo passa do limite de 100 MB.")
        return Response(p.read_bytes(), media_type="application/octet-stream", headers={"X-Releia-Nome": quote(p.name)})
    except OSError as e:
        raise erro(e) from e


class Fechar(BaseModel):
    agora: bool


@rotas.post("/computador/fechar")
def fechar(d: Fechar):
    """Com agora, a tela já guardou tudo e a janela pode fechar. Sem agora, ela só avisa que está cuidando disso."""
    computador.fechar(d.agora)


class Chamado(BaseModel):
    arquivo: str | None = None


@rotas.post("/computador/chamar")
def chamar(d: Chamado):
    """O programa foi aberto de novo: a janela que já existe vem para a frente."""
    computador.mostrar()
    computador.pedir_para_abrir(d.arquivo)
    return {"pid": os.getpid()}


@rotas.get("/computador/avisos")
async def avisos():
    async def correr():
        meu = (asyncio.get_running_loop(), asyncio.Queue())
        computador.ouvintes.add(meu)
        try:
            yield ": oi\n\n"
            while True:
                try:
                    yield f"data: {await asyncio.wait_for(meu[1].get(), 15)}\n\n"
                except asyncio.TimeoutError:
                    yield ": oi\n\n"
        finally:
            computador.ouvintes.discard(meu)
    return StreamingResponse(correr(), media_type="text/event-stream", headers={"Cache-Control": "no-store"})
