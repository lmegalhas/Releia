"""Endereços da revisão: camadas, bíblia do livro, IA e ajustes da IA."""

import json
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from .. import ajustes, provedores
from ..revisao import CAMADAS, consistencia, ia, revisar
from ..revisao.base import Livro
from ..revisao.fatos import NORMAS

rotas = APIRouter(prefix="/api")


class Bloco(BaseModel):
    tipo: str
    texto: str


class Pagina(BaseModel):
    titulo: str
    blocos: list[Bloco]


class LivroEnviado(BaseModel):
    paginas: list[Pagina]
    idioma: str = "pt-BR"
    dicionario: list[str] = []

    def abrir(self) -> Livro:
        return Livro(self.model_dump(include={"paginas"})["paginas"], self.idioma, self.dicionario)


class PedidoRegras(LivroEnviado):
    camadas: list[str]


class Fala(BaseModel):
    papel: Literal["user", "assistant"]
    texto: str


class PedidoIA(LivroEnviado):
    titulo: str
    pagina: int | None = Field(None, ge=0)
    modelo: str = ""  # vazio: o padrão
    # Conversa
    pedido: str = Field("", max_length=8000)
    historico: list[Fala] = []
    # Revisão: com camadas, a IA só anota
    camadas: list[str] = []
    de: int = Field(0, ge=0)
    ate: int | None = Field(None, ge=0)
    biblia: str = Field("", max_length=60000)
    ignoradas: list[str] = []
    norma: str = "abnt"


class Chave(BaseModel):
    chave: str = Field("", max_length=400)
    provedor: Literal["gemini", "claude"] | None = None  # só para apagar; ao guardar, a chave diz de quem é


class LimiteDeGasto(BaseModel):
    limite: float | None = Field(None, ge=0, le=10000)


def estado():
    modelos = provedores.modelos()
    return {"app": "releia", "ia": bool(modelos), "modelos": modelos,
            "provedores": {i: p.ligado() for i, p in provedores.PROVEDORES.items()}, "gasto": ajustes.gasto(), "normas": NORMAS,
            "camadas": [{"id": c.id, "nome": c.nome, "descricao": c.descricao, "regras": bool(c.regras), "ia": bool(c.ia)}
                        for c in CAMADAS.values()]}


@rotas.get("/estado")
def api_estado():
    return estado()


@rotas.post("/ajustes/chave")
def api_chave(d: Chave):
    chave = d.chave.strip()
    if chave:
        provedor = provedores.da_chave(chave)
        if not provedor or not chave.isascii() or " " in chave:
            raise HTTPException(422, "Não reconheci essa chave. A do Gemini começa com AQ. ou AIza, e a do Claude com sk-ant-.")
        try:
            provedores.PROVEDORES[provedor].conferir_chave(chave)
        except ia.ErroAgente as e:
            raise HTTPException(422, str(e)) from e
    elif not (provedor := d.provedor):
        raise HTTPException(422, "Falta dizer qual chave tirar.")
    ajustes.guardar_chave(provedor, chave)
    return estado()


@rotas.post("/ajustes/gasto")
def api_gasto(d: LimiteDeGasto):
    ajustes.limitar_gasto(d.limite)
    return estado()


@rotas.post("/revisar")
def api_revisar(d: PedidoRegras):
    return revisar(d.abrir(), d.camadas)


@rotas.post("/biblia")
def api_biblia(d: LivroEnviado):
    return consistencia.biblia(d.abrir())


@rotas.post("/agente")
def api_agente(d: PedidoIA):
    if d.pagina is not None and d.pagina >= len(d.paginas):
        raise HTTPException(422, "Essa página não existe.")
    prontos = [m["id"] for m in provedores.modelos()]
    if d.modelo and prontos and d.modelo not in prontos:
        raise HTTPException(422, "Esse modelo não está disponível. Escolha outro no chat.")
    if any(i not in CAMADAS for i in d.camadas) or d.norma not in NORMAS:
        raise HTTPException(422, "Camada de revisão ou norma desconhecida.")
    if not d.camadas and not d.pedido.strip() or d.camadas and d.pagina is None:
        raise HTTPException(422, "Falta dizer o que fazer.")
    livro = d.abrir()

    def trabalho():
        if d.camadas:
            return ia.revisar(d.titulo, livro, d.pagina, d.camadas, (d.de, d.ate), d.biblia, d.ignoradas[:200], d.norma, d.modelo)
        return ia.conversar(d.titulo, livro, d.pagina, d.pedido, [f.model_dump() for f in d.historico[-12:]], d.modelo)

    def eventos():
        """Um JSON por linha, para a tela mostrar o trabalho enquanto ele acontece."""
        try:
            conferir_gasto()
            for evento in trabalho():
                if "custo" in evento:
                    evento["gasto"] = ajustes.somar_gasto(evento["custo"])
                yield json.dumps(evento, ensure_ascii=False) + "\n"
                if "custo" in evento:
                    conferir_gasto()
        except ia.ErroAgente as e:
            yield json.dumps({"erro": str(e)}, ensure_ascii=False) + "\n"

    return StreamingResponse(eventos(), media_type="application/x-ndjson")


def conferir_gasto():
    if ajustes.passou_do_limite():
        raise ia.ErroAgente("O limite de gasto com a IA neste mês acabou. Mude em Ajustes se quiser continuar.")
