"""Endereços do livro: abrir, criar, importar, consertar e exportar.

O livro não fica guardado aqui. A tela manda sempre o arquivo original com a lista de edições
aceitas, e o servidor refaz o caminho. Por isso o manuscrito original nunca se perde.
"""

import base64
import json
import re
from pathlib import PurePath
from typing import Annotated, Literal
from urllib.parse import quote

from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from .. import criar, exemplo
from ..consertos import Consertador
from ..epub import Epub, ErroEpub
from ..exportar import TIPOS, exportar
from ..visao import montar

MAX_ENVIO = 100 * 1024 * 1024
rotas = APIRouter(prefix="/api")


# ---------- o que o editor pode fazer com o livro ----------

class Marca(BaseModel):
    e: str
    a: dict[str, str] = {}


class Corrida(BaseModel):
    t: str | None = None
    br: bool | None = None
    x: str | None = None
    m: list[Marca] = []


class BlocoEditado(BaseModel):
    tipo: Literal["texto", "titulo", "imagem", "separador", "codigo"]
    marca: str = "p"
    atributos: dict[str, str] = {}
    corridas: list[Corrida] | None = None
    recipiente: str | None = None


class Trocar(BaseModel):
    tipo: Literal["trocar"]
    arquivo: str
    bloco: int = Field(ge=0)
    antes: list[BlocoEditado]
    depois: list[BlocoEditado]


class Ficha(BaseModel):
    tipo: Literal["ficha"]
    campo: Literal["title", "creator", "language", "publisher", "description"]
    valor: str


class Imagem(BaseModel):
    tipo: Literal["imagem"]
    modo: Literal["trocar", "inserir", "alt"]
    arquivo: str
    bloco: int = Field(ge=0)
    dados: str = ""
    alt: str = ""


class Capa(BaseModel):
    tipo: Literal["capa"]
    dados: str


class CapituloNovo(BaseModel):
    tipo: Literal["capitulo_novo"]
    depois_de: str | None
    titulo: str
    paragrafos: list[str] = []


class CapituloApagar(BaseModel):
    tipo: Literal["capitulo_apagar"]
    arquivo: str


class CapituloMover(BaseModel):
    tipo: Literal["capitulo_mover"]
    arquivo: str
    depois_de: str | None


Operacoes = TypeAdapter(list[Annotated[
    Trocar | Ficha | Imagem | Capa | CapituloNovo | CapituloApagar | CapituloMover,
    Field(discriminator="tipo")]])


class OpcoesPdf(BaseModel):
    pagina: Literal["a5", "14x21", "16x23", "a4"] = "a5"
    corpo: float = Field(10.5, ge=8, le=18)
    com_capa: bool = True
    abrir_na_direita: bool = True


@rotas.get("/exemplo/capa")
def api_exemplo_capa():
    return Response(exemplo.CAPA.read_bytes(), media_type="image/png")


@rotas.get("/exemplo")
def api_exemplo():
    return Response(exemplo.criar(), media_type=TIPOS["epub"])


@rotas.post("/novo")
def api_novo(titulo: str = Form(max_length=300), autor: str = Form("", max_length=300)):
    return Response(criar.em_branco(titulo, autor), media_type=TIPOS["epub"])


def ler_envio(arquivo: UploadFile) -> bytes:
    dados = arquivo.file.read(MAX_ENVIO + 1)
    if len(dados) > MAX_ENVIO:
        raise HTTPException(413, "O arquivo passa do limite de 100 MB.")
    return dados


@rotas.post("/importar")
def api_importar(arquivo: UploadFile):
    try:
        return Response(criar.importar(ler_envio(arquivo), arquivo.filename or ""), media_type=TIPOS["epub"])
    except ErroEpub as e:
        raise HTTPException(422, str(e)) from e


# Sem async: o trabalho é pesado e roda fora do laço principal.
def refazer(arquivo: UploadFile, operacoes: UploadFile | None) -> Consertador:
    try:
        lista = Operacoes.validate_json(operacoes.file.read()) if operacoes else []
        consertador = Consertador(Epub(ler_envio(arquivo)))
        consertador.executar([o.model_dump(exclude_none=o.tipo == "trocar") for o in lista])
    except ValidationError as e:
        raise HTTPException(422, "A lista de edições está inválida.") from e
    except ErroEpub as e:
        raise HTTPException(422, str(e)) from e
    return consertador


@rotas.post("/consertar")
def api_consertar(arquivo: UploadFile, operacoes: UploadFile | None = File(None)):
    c = refazer(arquivo, operacoes)
    return {"epub": base64.b64encode(c.epub.salvar()).decode(), **montar(c)}


@rotas.post("/exportar")
def api_exportar(arquivo: UploadFile, operacoes: UploadFile | None = File(None),
                 formato: Literal["epub", "pdf", "docx"] = Form("epub"), opcoes: str = Form("{}")):
    try:
        extras = OpcoesPdf.model_validate_json(opcoes).model_dump() if formato == "pdf" else {}
    except ValidationError as e:
        raise HTTPException(422, "As opções do PDF estão inválidas.") from e
    c = refazer(arquivo, operacoes)
    dados, avisos = exportar(c, formato, **extras)
    titulo = montar_nome(c, arquivo.filename)
    return Response(dados, media_type=TIPOS[formato],
                    headers={"X-Releia-Nome": quote(f"{titulo}.{formato}"), "X-Releia-Avisos": quote(json.dumps(avisos, ensure_ascii=False))})


def montar_nome(c, arquivo):
    titulo = c.epub.metadados.findtext("{http://purl.org/dc/elements/1.1/}title") or PurePath(arquivo or "livro").stem
    return " ".join(re.sub(r'[\\/:*?"<>|\x00-\x1f]', " ", titulo).split()).strip(".")[:120] or "livro"
