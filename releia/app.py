"""Servidor web do Releia."""

import base64
from pathlib import Path, PurePath

from fastapi import FastAPI, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from .consertos import consertar
from .epub import ErroEpub

MAX_ENVIO = 100 * 1024 * 1024
WEB = Path(__file__).parent / "web"

app = FastAPI(title="Releia")


@app.get("/")
def inicio():
    return FileResponse(WEB / "index.html")


# Sem async: o conserto é pesado e roda fora do laço principal. Nada vai para o disco do projeto.
@app.post("/api/consertar")
def api_consertar(arquivo: UploadFile, juntar_paragrafos: bool = Form(False)):
    dados = arquivo.file.read(MAX_ENVIO + 1)
    if len(dados) > MAX_ENVIO:
        raise HTTPException(413, "O ebook passa do limite de 100 MB.")
    try:
        novo, ocorrencias = consertar(dados, juntar_paragrafos)
    except ErroEpub as e:
        raise HTTPException(422, str(e)) from e
    return {
        "nome": PurePath(arquivo.filename or "ebook").stem + "-releia.epub",
        "ocorrencias": ocorrencias,
        "epub": base64.b64encode(novo).decode(),
    }
