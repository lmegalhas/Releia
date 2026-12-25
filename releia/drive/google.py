"""Conversa com o Google Drive.

O Releia só pede a permissão drive.file: enxerga os arquivos que ele mesmo criou e os que a
pessoa escolheu na janela do Google. O resto do Drive continua invisível para ele.
"""

import base64
import hashlib
import json
import re
import secrets
import time
from urllib.parse import urlencode, urlsplit

import httpx2 as httpx

from .cofre import Cofre, ErroCofre

AUTORIZAR = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN = "https://oauth2.googleapis.com/token"
REVOGAR = "https://oauth2.googleapis.com/revoke"
API = "https://www.googleapis.com"
ESCOPO = "https://www.googleapis.com/auth/drive.file"
PASTA = "Releia"
DOC = "application/vnd.google-apps.document"
WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
ACEITOS = {"application/epub+zip": ".epub", WORD: ".docx", "text/plain": ".txt", "text/markdown": ".md"}
PRAZO = 600  # segundos para terminar o login no Google
ID = re.compile(r"[\w-]{10,200}")


class ErroDrive(ErroCofre):
    pass


class Drive:
    def __init__(self, cofre: Cofre):
        self.cofre = cofre
        self.pedido = None  # login em andamento
        self.acesso = ("", 0.0)  # token de curta duração, só na memória

    # ---------- ligar a conta ----------

    def configurar(self, cliente, segredo):
        cliente, segredo = cliente.strip(), segredo.strip()
        if not re.fullmatch(r"[\w.-]+\.apps\.googleusercontent\.com", cliente):
            raise ErroDrive("O ID do cliente termina em .apps.googleusercontent.com. Confira o que você copiou.")
        self.cofre.mudar("google", {"cliente": cliente, "segredo": segredo})
        self.acesso = ("", 0.0)

    def situacao(self):
        g = self.cofre.ler("google")
        return {"configurado": bool(g.get("cliente")), "ligado": bool(g.get("renovar"))}

    def endereco_de_login(self, volta: str, escolher: bool) -> str:
        g = self.cofre.ler("google")
        if not g.get("cliente"):
            raise ErroDrive("Falta configurar o acesso ao Google em Ajustes.")
        segredo = secrets.token_urlsafe(48)
        self.pedido = {"estado": secrets.token_urlsafe(32), "prova": segredo, "volta": volta,
                       "ate": time.monotonic() + PRAZO, "pronto": False, "ids": [], "erro": ""}
        extra = {"trigger_onepick": "true", "mimetypes": ",".join([*ACEITOS, DOC])} if escolher else {}
        desafio = base64.urlsafe_b64encode(hashlib.sha256(segredo.encode()).digest()).rstrip(b"=").decode()
        return AUTORIZAR + "?" + urlencode({
            "client_id": g["cliente"], "redirect_uri": volta, "response_type": "code", "scope": ESCOPO,
            "access_type": "offline", "prompt": "consent", "state": self.pedido["estado"],
            "code_challenge": desafio, "code_challenge_method": "S256", **extra})

    def voltar(self, estado, codigo, escolhidos="", erro=""):
        """O Google devolve a pessoa para cá. O estado prova que o pedido saiu desta tela."""
        p = self.pedido
        if not p or p["pronto"] or time.monotonic() > p["ate"] or not secrets.compare_digest(p["estado"], estado or ""):
            raise ErroDrive("Este login venceu ou não foi pedido pelo Releia. Volte e tente de novo.")
        p["pronto"] = True
        try:
            if erro or not codigo:
                raise ErroDrive("O acesso não foi liberado no Google.")
            g = self.cofre.ler("google")
            d = self._token({"grant_type": "authorization_code", "code": codigo, "redirect_uri": p["volta"], "code_verifier": p["prova"]}, g)
            if ESCOPO not in d.get("scope", ESCOPO).split():
                raise ErroDrive("Faltou marcar a permissão do Drive na tela do Google.")
            if d.get("refresh_token"):
                self.cofre.mudar("google", g | {"renovar": d["refresh_token"]})
            p["ids"] = [i for i in escolhidos.split(",") if ID.fullmatch(i)]
        except ErroCofre as e:
            p["erro"] = str(e)
            raise

    def escolha(self):
        """O que a tela pergunta enquanto a pessoa está na janela do Google."""
        p = self.pedido
        if not p or time.monotonic() > p["ate"]:
            return {"pronto": True, "ids": [], "erro": "O login no Google demorou demais. Tente de novo."}
        return {k: p[k] for k in ("pronto", "ids", "erro")}

    def desligar(self):
        g = self.cofre.ler("google")
        if g.get("renovar"):
            try:
                httpx.post(REVOGAR, data={"token": g["renovar"]}, timeout=20)
            except httpx.HTTPError:
                pass  # sem internet, ao menos o acesso guardado aqui some
        self.cofre.mudar("google", {k: v for k, v in g.items() if k != "renovar"})
        self.acesso = ("", 0.0)

    def _token(self, campos, g):
        try:
            r = httpx.post(TOKEN, data=campos | {"client_id": g["cliente"], "client_secret": g["segredo"]}, timeout=30)
        except httpx.HTTPError as e:
            raise ErroDrive("Não consegui falar com o Google. Confira sua internet.") from e
        d = self._json(r)
        if r.status_code != 200:
            if d.get("error") == "invalid_grant":
                self.cofre.mudar("google", {k: v for k, v in g.items() if k != "renovar"})
                raise ErroDrive("O acesso ao Drive venceu. Ligue a conta de novo.")
            if d.get("error") in ("invalid_client", "unauthorized_client"):
                raise ErroDrive("O Google não reconheceu o ID ou a chave secreta do cliente. Confira em Ajustes.")
            raise ErroDrive("O Google recusou o login. Tente de novo.")
        self.acesso = (d["access_token"], time.monotonic() + d.get("expires_in", 3600) - 60)
        return d

    @staticmethod
    def _json(r):
        try:
            d = r.json()
        except ValueError:
            return {}
        return d if isinstance(d, dict) else {}

    def _pedir(self, metodo, url, **k):
        if time.monotonic() > self.acesso[1]:
            g = self.cofre.ler("google")
            if not g.get("renovar"):
                raise ErroDrive("Ligue sua conta do Google Drive primeiro.")
            self._token({"grant_type": "refresh_token", "refresh_token": g["renovar"]}, g)
        k["headers"] = k.get("headers", {}) | {"Authorization": f"Bearer {self.acesso[0]}"}
        try:
            r = httpx.request(metodo, url, timeout=120, **k)
        except httpx.HTTPError as e:
            raise ErroDrive("A conexão com o Drive caiu. Tente de novo.") from e
        if r.status_code >= 400:
            motivo = json.dumps(self._json(r))
            if r.status_code == 404:
                raise ErroDrive("O arquivo não está mais no Drive, ou o Releia perdeu a permissão de ver.")
            if "storageQuotaExceeded" in motivo:
                raise ErroDrive("Seu Drive está sem espaço.")
            if "accessNotConfigured" in motivo:
                raise ErroDrive("Falta ativar a Google Drive API no seu projeto do Google Cloud.")
            raise ErroDrive(f"O Drive devolveu um erro ({r.status_code}). Tente de novo.")
        return r

    # ---------- arquivos ----------

    def listar(self):
        r = self._pedir("GET", f"{API}/drive/v3/files", params={
            "q": "trashed = false and mimeType != 'application/vnd.google-apps.folder'", "orderBy": "modifiedTime desc",
            "pageSize": 50, "fields": "files(id,name,mimeType,modifiedTime,size)"})
        return [{"id": f["id"], "nome": f["name"], "quando": f.get("modifiedTime", ""), "tamanho": int(f.get("size", 0))}
                for f in self._json(r).get("files", [])
                if f.get("mimeType") in ACEITOS or f.get("mimeType") == DOC or f["name"].endswith(".releia")]

    def baixar(self, id_):
        """(nome, bytes). Documento do Google vem como Word."""
        self._conferir_id(id_)
        f = self._json(self._pedir("GET", f"{API}/drive/v3/files/{id_}", params={"fields": "name,mimeType,size"}))
        limite = self.cofre.ler("limites")["mb_por_arquivo"]
        nome = f["name"]
        self._conferir_tamanho(int(f.get("size", 0)), limite)
        if f["mimeType"] == DOC:
            nome += ".docx"
        elif f["mimeType"] in ACEITOS and not nome.lower().endswith((*ACEITOS.values(), ".releia")):
            nome += ACEITOS[f["mimeType"]]
        self.cofre.gastar()
        if f["mimeType"] == DOC:
            r = self._pedir("GET", f"{API}/drive/v3/files/{id_}/export", params={"mimeType": WORD})
        else:
            r = self._pedir("GET", f"{API}/drive/v3/files/{id_}", params={"alt": "media"})
        self._conferir_tamanho(len(r.content), limite)
        return nome, r.content

    def enviar(self, nome, tipo, conteudo, id_=None):
        """Cria o arquivo na pasta Releia ou, com id_, guarda uma versão nova dele. Devolve {"id", "link"}."""
        self._conferir_tamanho(len(conteudo), self.cofre.ler("limites")["mb_por_arquivo"])
        self.cofre.gastar()
        if id_:
            self._conferir_id(id_)
            try:
                return self._subir("PATCH", f"/{id_}", {"name": nome}, tipo, conteudo)
            except ErroDrive as e:
                if "não está mais" not in str(e):
                    raise
        return self._subir("POST", "", {"name": nome, "parents": [self._pasta()]}, tipo, conteudo)

    def _subir(self, metodo, caminho, ficha, tipo, conteudo):
        r = self._pedir(metodo, f"{API}/upload/drive/v3/files{caminho}", json=ficha,
                        params={"uploadType": "resumable", "fields": "id,webViewLink"}, headers={"X-Upload-Content-Type": tipo})
        destino = r.headers.get("location", "")
        # O endereço vem do Google. Mesmo assim, o livro e o acesso só vão para o próprio Google.
        if urlsplit(destino)[:2] != urlsplit(API)[:2]:
            raise ErroDrive("O Drive devolveu um endereço de envio estranho. Nada foi enviado.")
        d = self._json(self._pedir("PUT", destino, content=conteudo, headers={"Content-Type": tipo}))
        return {"id": d.get("id", ""), "link": d.get("webViewLink", "")}

    def _pasta(self):
        r = self._pedir("GET", f"{API}/drive/v3/files", params={
            "q": f"mimeType = 'application/vnd.google-apps.folder' and name = '{PASTA}' and trashed = false", "fields": "files(id)"})
        achadas = self._json(r).get("files", [])
        if achadas:
            return achadas[0]["id"]
        r = self._pedir("POST", f"{API}/drive/v3/files", params={"fields": "id"},
                        json={"name": PASTA, "mimeType": "application/vnd.google-apps.folder"})
        return self._json(r)["id"]

    @staticmethod
    def _conferir_id(id_):
        if not ID.fullmatch(id_):
            raise ErroDrive("Este arquivo do Drive não existe.")

    @staticmethod
    def _conferir_tamanho(tamanho, limite):
        if tamanho > limite * 1024 * 1024:
            raise ErroDrive(f"O arquivo passa do limite de {limite} MB que você definiu para o Drive.")
