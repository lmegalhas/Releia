"""Endereços do Drive usados pela tela. Todos, menos os da senha, exigem o cofre aberto."""

from html import escape
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Cookie, Depends, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .cofre import Cofre, ErroCofre, Trancado
from .google import Drive

COOKIE = "releia_drive"
CAMINHO = "/api/drive"

cofre = Cofre()
drive = Drive(cofre)
rotas = APIRouter(prefix=CAMINHO)
Ficha = Annotated[str | None, Cookie(alias=COOKIE)]


def erro(e: ErroCofre) -> HTTPException:
    return HTTPException(401 if isinstance(e, Trancado) else 422, str(e))


def aberto(ficha: Ficha = None):
    try:
        cofre.exigir(ficha)
    except Trancado as e:
        raise erro(e) from e


def _entrar(resposta: Response, abrir):
    try:
        ficha = abrir()
    except ErroCofre as e:
        raise erro(e) from e
    # Só o navegador guarda: nenhum script lê, e outro site não consegue usar.
    resposta.set_cookie(COOKIE, ficha, httponly=True, samesite="strict", path=CAMINHO)
    return _estado(True)


def _estado(livre: bool):
    base = {"criado": cofre.existe(), "aberto": livre, "espera": cofre.espera()}
    if livre:
        base |= drive.situacao() | {"limites": cofre.ler("limites"), "usados": cofre.uso_de_hoje()}
    return base


class Senha(BaseModel):
    senha: str = Field(max_length=500)


class SenhaNova(Senha):
    nova: str = Field(max_length=500)


class Cliente(BaseModel):
    cliente: str = Field(max_length=300)
    segredo: str = Field(max_length=300)


class Limites(Senha):
    minutos: int = Field(ge=1, le=240)
    arquivos_por_dia: int = Field(ge=1, le=1000)
    mb_por_arquivo: int = Field(ge=1, le=100)


@rotas.get("/estado")
def estado(ficha: Ficha = None):
    return _estado(cofre.aberto(ficha))


@rotas.post("/senha")
def criar_senha(d: Senha, resposta: Response):
    return _entrar(resposta, lambda: cofre.criar(d.senha))


@rotas.post("/entrar")
def entrar(d: Senha, resposta: Response):
    return _entrar(resposta, lambda: cofre.abrir(d.senha))


@rotas.post("/trocar-senha")
def trocar_senha(d: SenhaNova, resposta: Response):
    return _entrar(resposta, lambda: cofre.trocar_senha(d.senha, d.nova))


@rotas.post("/trancar")
def trancar(resposta: Response):
    cofre.fechar()
    resposta.delete_cookie(COOKIE, path=CAMINHO)
    return _estado(False)


@rotas.post("/esqueci")
def esqueci(resposta: Response):
    cofre.destruir()
    resposta.delete_cookie(COOKIE, path=CAMINHO)
    return _estado(False)


@rotas.post("/cliente", dependencies=[Depends(aberto)])
def cliente(d: Cliente):
    try:
        drive.configurar(d.cliente, d.segredo)
    except ErroCofre as e:
        raise erro(e) from e
    return _estado(True)


@rotas.post("/limites", dependencies=[Depends(aberto)])
def limites(d: Limites):
    try:
        cofre.conferir(d.senha)
        cofre.mudar("limites", d.model_dump(exclude={"senha"}))
    except ErroCofre as e:
        raise erro(e) from e
    return _estado(True)


@rotas.post("/login", dependencies=[Depends(aberto)])
def login(pedido: Request, escolher: bool = False):
    try:
        return {"endereco": drive.endereco_de_login(f"{pedido.url.scheme}://{pedido.url.netloc}{CAMINHO}/volta", escolher)}
    except ErroCofre as e:
        raise erro(e) from e


@rotas.get("/volta", response_class=HTMLResponse)
def volta(state: str = "", code: str = "", picked_file_ids: str = "", error: str = ""):
    # Chega do Google, sem o cookie da tela. Quem prova a origem é o state, de uso único.
    try:
        drive.voltar(state, code, picked_file_ids, error)
        titulo, texto = "Tudo certo", "Pode fechar esta página e voltar para o Releia."
    except ErroCofre as e:
        titulo, texto = "Não deu certo", str(e)
    return HTMLResponse(f'<!DOCTYPE html><html lang="pt-BR"><meta charset="utf-8"><title>Releia</title>'
                        f'<link rel="stylesheet" href="/web/estilo.css"><main class="recado"><h1>{escape(titulo)}</h1><p>{escape(texto)}</p></main></html>')


@rotas.get("/escolha", dependencies=[Depends(aberto)])
def escolha():
    return drive.escolha()


@rotas.post("/desligar", dependencies=[Depends(aberto)])
def desligar():
    drive.desligar()
    return _estado(True)


@rotas.get("/arquivos", dependencies=[Depends(aberto)])
def arquivos():
    try:
        return drive.listar()
    except ErroCofre as e:
        raise erro(e) from e


@rotas.get("/arquivos/{id_}", dependencies=[Depends(aberto)])
def baixar(id_: str):
    try:
        nome, dados = drive.baixar(id_)
    except ErroCofre as e:
        raise erro(e) from e
    return Response(dados, media_type="application/octet-stream", headers={"X-Releia-Nome": quote(nome)})


@rotas.post("/arquivos", dependencies=[Depends(aberto)])
def enviar(arquivo: UploadFile, id: str = Form("")):
    try:
        limite = cofre.ler("limites")["mb_por_arquivo"] * 1024 * 1024
        return drive.enviar(arquivo.filename or "livro", arquivo.content_type or "application/octet-stream",
                            arquivo.file.read(limite + 1), id or None)
    except ErroCofre as e:
        raise erro(e) from e
