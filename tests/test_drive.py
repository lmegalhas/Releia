import json
import os
from urllib.parse import parse_qs, unquote, urlsplit

import httpx2 as httpx
import pytest
from fastapi.testclient import TestClient

from releia import dados
from releia.app import app
from releia.drive import cofre as modulo_cofre
from releia.drive import google, rotas

SENHA = "farol torto 9"


@pytest.fixture
def c():
    return TestClient(app, base_url="http://127.0.0.1")


@pytest.fixture
def relogio(monkeypatch):
    r = {"agora": 1000.0}
    monkeypatch.setattr(modulo_cofre.time, "time", lambda: r["agora"])
    monkeypatch.setattr(modulo_cofre.time, "monotonic", lambda: r["agora"])
    return r


class GoogleFalso:
    def __init__(self, monkeypatch):
        self.pedidos, self.arquivos = [], {"arquivo-epub-1": ("Livro.epub", "application/epub+zip", b"EPUB"), "documento-1": ("Doc", google.DOC, b"DOCX")}
        self.envio = google.API + "/envio/1"
        monkeypatch.setattr(google.httpx, "request", self.request)
        monkeypatch.setattr(google.httpx, "post", lambda url, **k: self.request("POST", url, **k))

    def request(self, metodo, url, **k):
        self.pedidos.append((metodo, url, k))
        resposta = lambda corpo, status=200, **h: httpx.Response(status, headers=h, **({"content": corpo} if isinstance(corpo, bytes) else {"json": corpo}))
        if url == google.TOKEN:
            assert k["data"]["client_id"].endswith("googleusercontent.com")
            return resposta({"access_token": "curto", "expires_in": 3600, "refresh_token": "longo", "scope": google.ESCOPO})
        if url == google.REVOGAR:
            return resposta({})
        assert k["headers"]["Authorization"] == "Bearer curto"
        if url == self.envio:
            return resposta({"id": "novo-arquivo-1", "webViewLink": "https://drive.google.com/x"})
        if "/upload/" in url:
            return resposta({}, location=self.envio)
        id_ = url.split("/files")[1].strip("/").split("/")[0]
        if not id_:
            return resposta({"id": "pasta-releia-1", "files": []})
        if id_ not in self.arquivos:
            return resposta({}, 404)
        nome, tipo, corpo = self.arquivos[id_]
        return resposta(corpo) if "export" in url or k["params"].get("alt") else resposta({"name": nome, "mimeType": tipo, "size": "4"})


def ligar(c, escolhidos=""):
    c.post("/api/drive/senha", json={"senha": SENHA})
    assert c.post("/api/drive/cliente", json={"cliente": "1-a.apps.googleusercontent.com", "segredo": "s3gr3do"}).status_code == 200
    url = c.post("/api/drive/login?escolher=true").json()["endereco"]
    q = {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}
    # O Google volta sem o cookie da tela.
    volta = TestClient(app, base_url="http://127.0.0.1").get(
        "/api/drive/volta", params={"state": q["state"], "code": "abc", "picked_file_ids": escolhidos}, headers={"Sec-Fetch-Site": "cross-site"})
    return q, volta


def test_sem_senha_nada_do_drive_responde(c):
    assert c.get("/api/drive/estado").json() == {"criado": False, "aberto": False, "espera": 0}
    for metodo, url in (("get", "arquivos"), ("get", "arquivos/abcdefghijk"), ("post", "login"), ("post", "desligar"), ("get", "escolha")):
        assert getattr(c, metodo)("/api/drive/" + url).status_code == 401
    assert c.post("/api/drive/senha", json={"senha": "curta"}).status_code == 422
    assert c.post("/api/drive/senha", json={"senha": "12345678"}).status_code == 422
    assert c.post("/api/drive/senha", json={"senha": SENHA}).json()["aberto"]
    # Outra tela, sem a ficha, continua de fora.
    assert TestClient(app, base_url="http://127.0.0.1").get("/api/drive/arquivos").status_code == 401
    assert c.post("/api/drive/senha", json={"senha": "outra senha 1"}).status_code == 422


def test_senha_errada_trava_e_reiniciar_nao_adianta(c, relogio):
    c.post("/api/drive/senha", json={"senha": SENHA})
    c.post("/api/drive/trancar")
    entrar = lambda s: c.post("/api/drive/entrar", json={"senha": s})
    for resta in (4, 3, 2):
        assert f"Restam {resta}" in entrar("errada").json()["detail"]
    assert "Resta 1" in entrar("errada").json()["detail"] and "travado" in entrar("errada").json()["detail"]
    assert "Espere" in entrar(SENHA).json()["detail"]  # nem a certa entra durante a espera
    assert modulo_cofre.Cofre().espera() == 60
    relogio["agora"] += 61
    entrar("errada")
    assert modulo_cofre.Cofre().espera() == 120
    relogio["agora"] += 121
    assert entrar(SENHA).json()["aberto"] and rotas.cofre.espera() == 0


def test_tranca_sozinho(c, relogio):
    c.post("/api/drive/senha", json={"senha": SENHA})
    relogio["agora"] += 14 * 60
    assert c.get("/api/drive/escolha").status_code == 200  # usar renova o prazo
    relogio["agora"] += 14 * 60
    assert c.get("/api/drive/estado").json()["aberto"]
    relogio["agora"] += 2 * 60
    assert not c.get("/api/drive/estado").json()["aberto"] and c.get("/api/drive/arquivos").status_code == 401


def test_acesso_fica_cifrado_no_disco(c, monkeypatch):
    GoogleFalso(monkeypatch)
    ligar(c)
    arquivo = dados.pasta() / "cofre.json"
    texto = arquivo.read_text()
    assert all(x not in texto for x in ("longo", "s3gr3do", "googleusercontent", SENHA))
    if os.name == "posix":  # no Windows, quem protege é a pasta do usuário
        assert arquivo.stat().st_mode & 0o077 == 0
    antes = json.loads(texto)
    r = c.post("/api/drive/trocar-senha", json={"senha": SENHA, "nova": "outra senha 1"})
    assert r.json()["ligado"] and json.loads(arquivo.read_text())["sal"] != antes["sal"]
    c.post("/api/drive/trancar")
    assert c.post("/api/drive/entrar", json={"senha": SENHA}).status_code == 401
    assert c.post("/api/drive/entrar", json={"senha": "outra senha 1"}).json()["ligado"]


def test_login_e_arquivos(c, monkeypatch):
    g = GoogleFalso(monkeypatch)
    q, volta = ligar(c, "arquivo-epub-1,../../x,documento-1")
    assert q["scope"] == google.ESCOPO and q["trigger_onepick"] == "true" and q["code_challenge_method"] == "S256"
    assert q["redirect_uri"] == "http://127.0.0.1/api/drive/volta"
    assert "Tudo certo" in volta.text
    assert c.get("/api/drive/escolha").json() == {"pronto": True, "ids": ["arquivo-epub-1", "documento-1"], "erro": ""}
    # O mesmo retorno não vale duas vezes, nem um inventado.
    assert "Não deu certo" in c.get("/api/drive/volta", params={"state": q["state"], "code": "abc"}).text
    r = c.get("/api/drive/arquivos/documento-1")
    assert (unquote(r.headers["X-Releia-Nome"]), r.content) == ("Doc.docx", b"DOCX")
    assert c.get("/api/drive/arquivos/arquivo-sumido").status_code == 422
    r = c.post("/api/drive/arquivos", files={"arquivo": ("Livro.epub", b"novo", "application/epub+zip")}).json()
    assert r == {"id": "novo-arquivo-1", "link": "https://drive.google.com/x"}
    assert g.pedidos[-1][2]["content"] == b"novo" and g.pedidos[-2][2]["json"]["parents"] == ["pasta-releia-1"]
    g.envio = "https://outro.site/roubo"
    assert "estranho" in c.post("/api/drive/arquivos", files={"arquivo": ("L.epub", b"x")}).json()["detail"]
    assert not any("outro.site" in u for _, u, _ in g.pedidos)
    assert c.post("/api/drive/desligar").json()["ligado"] is False
    assert c.get("/api/drive/arquivos").status_code == 422


def test_limites_pedem_a_senha_de_novo(c, monkeypatch):
    GoogleFalso(monkeypatch)
    ligar(c)
    novo = {"minutos": 5, "arquivos_por_dia": 1, "mb_por_arquivo": 1}
    assert c.post("/api/drive/limites", json=novo | {"senha": "errada"}).status_code == 401
    assert c.post("/api/drive/limites", json=novo | {"senha": SENHA}).json()["limites"] == novo
    grande = c.post("/api/drive/arquivos", files={"arquivo": ("g.epub", b"0" * (1024 * 1024 + 1))})
    assert "1 MB" in grande.json()["detail"]
    assert c.get("/api/drive/arquivos/arquivo-epub-1").status_code == 200
    assert "limite de hoje" in c.get("/api/drive/arquivos/arquivo-epub-1").json()["detail"]
    assert c.get("/api/drive/estado").json()["usados"] == 1


def test_esqueci_a_senha_apaga_o_acesso(c, monkeypatch):
    GoogleFalso(monkeypatch)
    ligar(c)
    assert c.post("/api/drive/esqueci").json() == {"criado": False, "aberto": False, "espera": 0}
    assert not (dados.pasta() / "cofre.json").exists()


@pytest.mark.parametrize("cabecalhos", [{"Origin": "https://mau.com"}, {"Origin": "null"}, {"Sec-Fetch-Site": "cross-site"}, {"Host": "mau.com"}])
def test_outro_site_nao_entra(c, cabecalhos):
    assert c.post("/api/drive/senha", json={"senha": SENHA}, headers=cabecalhos).status_code == 403
    assert c.get("/api/estado", headers=cabecalhos).status_code == 403
    assert c.post("/api/drive/esqueci", headers={"Origin": "http://127.0.0.1"}).status_code == 200
