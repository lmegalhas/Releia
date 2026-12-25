"""Fecha o servidor local para outros sites.

O Releia roda no computador da pessoa. Sem isto, qualquer página aberta no mesmo navegador
poderia mandar pedidos para ele e chegar aos livros ou ao Drive.
"""

import os
from urllib.parse import urlsplit

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse

HOSTS = {"127.0.0.1", "localhost", "::1"} | {h.strip() for h in os.getenv("RELEIA_HOSTS", "").split(",") if h.strip()}
CABECALHOS = {
    # O livro é conteúdo de fora: a página só executa e carrega o que é do próprio Releia.
    "Content-Security-Policy": "default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; "
                               "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}
DO_GOOGLE = "/api/drive/volta"


class Protecao:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        h = Headers(scope=scope)
        host = h.get("host", "")
        origem = h.get("origin")
        estranho = (origem is not None and urlsplit(origem).netloc != host) or h.get("sec-fetch-site") in ("cross-site", "same-site")
        if urlsplit("//" + host).hostname not in HOSTS or (scope["path"].startswith("/api/") and estranho and scope["path"] != DO_GOOGLE):
            return await JSONResponse({"detail": "Pedido recusado: não veio da tela do Releia."}, 403)(scope, receive, send)

        async def enviar(mensagem):
            if mensagem["type"] == "http.response.start":
                cabecalhos = MutableHeaders(scope=mensagem)
                cabecalhos.update(CABECALHOS)
                if scope["path"].startswith("/web/"):
                    # Depois de atualizar o Releia, o navegador não pode misturar a tela nova com arquivos antigos.
                    cabecalhos["Cache-Control"] = "no-cache"
            await send(mensagem)

        await self.app(scope, receive, enviar)
