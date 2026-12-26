"""Fecha a parte interna do programa para todo o resto.

A janela conversa com o Python por um endereço deste computador. Sem isto, um site aberto no navegador
ou outro programa poderia mandar pedidos para ele e chegar aos livros ou ao Drive.
"""

import secrets
from urllib.parse import parse_qs, urlsplit

from starlette.datastructures import Headers, MutableHeaders
from starlette.requests import cookie_parser
from starlette.responses import JSONResponse, RedirectResponse

HOSTS = {"127.0.0.1", "localhost", "::1"}
CABECALHOS = {
    # O livro é conteúdo de fora: a página só executa e carrega o que é do próprio Releia.
    "Content-Security-Policy": "default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; "
                               "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}
DO_GOOGLE = "/api/drive/volta"  # chega pelo navegador, depois do login
COOKIE, CABECALHO = "releia_janela", "X-Releia-Chave"
chave = None  # só existe com o programa aberto; nos testes, a parte interna roda sem ela


def trancar() -> str:
    """Daqui em diante, só entra quem tem a chave. Ela muda cada vez que o programa abre."""
    global chave
    chave = secrets.token_urlsafe(32)
    return chave


def _confere(valor) -> bool:
    return secrets.compare_digest(str(valor or "").encode(), chave.encode())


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
        caminho = scope["path"]
        if chave and caminho != DO_GOOGLE and not caminho.startswith("/web/"):
            if caminho == "/" and _confere(parse_qs(scope["query_string"].decode("latin-1")).get("chave", [""])[0]):
                r = RedirectResponse("/", 303)
                r.set_cookie(COOKIE, chave, httponly=True, samesite="strict")
                return await r(scope, receive, send)
            if not _confere(h.get(CABECALHO) or cookie_parser(h.get("cookie", "")).get(COOKIE)):
                return await JSONResponse({"detail": "Abra o Releia pelo programa."}, 403)(scope, receive, send)

        async def enviar(mensagem):
            if mensagem["type"] == "http.response.start":
                cabecalhos = MutableHeaders(scope=mensagem)
                cabecalhos.update(CABECALHOS)
                if scope["path"].startswith("/web/"):
                    # Depois de atualizar o Releia, a janela não pode misturar a tela nova com arquivos antigos.
                    cabecalhos["Cache-Control"] = "no-cache"
            await send(mensagem)

        await self.app(scope, receive, enviar)
