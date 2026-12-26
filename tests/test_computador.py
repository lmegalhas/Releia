"""O programa no computador: livros no disco, janela, chave de acesso e o que a tela pede ao sistema."""

import json
import types

import pytest
from fastapi.testclient import TestClient

from releia import biblioteca, computador, dados, janela, protecao
from releia.app import app

cliente = TestClient(app, base_url="http://127.0.0.1")
FICHA = {"id": "a1", "titulo": "O farol", "data": 5, "capa": None}


def por(ficha=FICHA, edicao=None, **arquivos):
    return cliente.put("/api/livros", files={"ficha": ("f", json.dumps(ficha)), "edicao": ("e", json.dumps(edicao or {"x": "é"})), **arquivos})


@pytest.fixture
def livro(pasta_de_livros):
    assert por(original=("meu.epub", b"PK original"), fonte=("Meu texto.DOCX", b"PK fonte")).status_code == 200
    return pasta_de_livros / "O farol"


def test_um_livro_por_pasta_com_o_original_intacto(livro):
    assert sorted(a.name for a in livro.iterdir()) == ["edicao.json", "ficha.json", "fonte.docx", "original.epub"]
    assert por({**FICHA, "titulo": "Outro nome", "data": 9}, {"x": 2}, original=("z.epub", b"troca")).status_code == 200
    assert (livro / "original.epub").read_bytes() == b"PK original" and [p.name for p in livro.parent.iterdir()] == ["O farol"]
    assert cliente.get("/api/livros").json() == [{"id": "a1", "data": 9, "titulo": "Outro nome", "capa": None}]
    assert cliente.get("/api/livros/a1").json() == {"nomes": {"original": "meu.epub", "fonte": "Meu texto.DOCX"}, "edicao": {"x": 2}}
    assert cliente.get("/api/livros/a1/original").content == b"PK original" and cliente.get("/api/livros/a1/fonte").content == b"PK fonte"


def test_pasta_renomeada_copiada_ou_apagada(livro):
    livro = livro.rename(livro.with_name("Meu preferido"))
    assert por(edicao={"x": 3}).status_code == 200 and json.loads((livro / "edicao.json").read_text())["x"] == 3
    copia = livro.with_name("A copia")
    copia.mkdir()
    for a in livro.iterdir():
        (copia / a.name).write_bytes(a.read_bytes())
    ids = [f["id"] for f in cliente.get("/api/livros").json()]
    assert len(set(ids)) == 2 and json.loads((livro / "ficha.json").read_text())["id"] == "a1"
    for a in livro.iterdir():
        a.unlink()
    livro.rmdir()
    assert por().status_code == 404 and cliente.get("/api/livros/a1").status_code == 404
    assert por(original=("meu.epub", b"PK original")).status_code == 200


@pytest.mark.parametrize("titulo, pasta", [("a/b\\c: d?", "a b c d"), ("../../fora", "fora"), ("...", "Livro"), ("CON", "Livro CON"), ("x" * 300, "x" * 80), ("O farol", "O farol (2)")])
def test_nome_da_pasta_vale_em_qualquer_sistema(livro, titulo, pasta):
    assert por({**FICHA, "id": "b2", "titulo": titulo}, original=("a.epub", b"PK")).status_code == 200
    assert (livro.parent / pasta / "original.epub").exists() and len(list(livro.parent.iterdir())) == 2


def test_pedido_errado_nao_grava(pasta_de_livros):
    assert por({**FICHA, "id": "../x"}, original=("a", b"PK")).status_code == 422
    assert cliente.put("/api/livros", files={"ficha": ("f", json.dumps(FICHA)), "edicao": ("e", "{quebrado"), "original": ("a", b"PK")}).status_code == 422
    assert not list(pasta_de_livros.iterdir())


def test_gravacao_interrompida_deixa_o_arquivo_de_antes(livro, monkeypatch):
    monkeypatch.setattr(dados.os, "fsync", lambda _: (_ for _ in ()).throw(OSError(28, "cheio")))
    r = por(edicao={"x": "novo"})
    assert r.status_code == 507 and "disco" in r.json()["detail"]
    assert json.loads((livro / "edicao.json").read_text("utf-8")) == {"x": "é"}


def test_edicao_estragada_diz_onde_esta_o_original(livro):
    (livro / "edicao.json").write_text("{")
    assert str(livro) in cliente.get("/api/livros/a1").json()["detail"]
    (livro / "ficha.json").write_text("lixo")
    (livro.parent / "solto.txt").write_text("x")
    assert cliente.get("/api/livros").json() == []


def test_apagar_vai_para_a_lixeira(livro, monkeypatch):
    jogados = []
    monkeypatch.setattr(biblioteca, "send2trash", jogados.append)
    assert cliente.delete("/api/livros/a1").status_code == 200 and jogados == [livro]


def test_preferencias_voltam_na_pagina(pasta_de_livros):
    assert 'content="{}"' in cliente.get("/").text
    cliente.put("/api/preferencias", json={"modelo": '"><script>'})
    assert 'content="{&quot;modelo&quot;: &quot;\\&quot;&gt;&lt;script&gt;&quot;}"' in cliente.get("/").text


def test_so_a_janela_tem_a_chave(monkeypatch):
    monkeypatch.setattr(protecao, "chave", None)
    chave = protecao.trancar()
    c = TestClient(app, base_url="http://127.0.0.1")
    for caminho in ("/", "/?chave=errada", "/?chave=", "/api/livros", "/api/estado"):
        assert c.get(caminho).status_code == 403, caminho
    assert c.get("/api/livros", headers={"Cookie": "releia_janela=errada"}).status_code == 403
    assert c.get("/api/drive/volta?state=x").status_code != 403
    r = c.get(f"/?chave={chave}")
    assert r.status_code == 200 and "chave" not in str(r.url) and c.get("/api/livros").status_code == 200
    guardado = r.history[0].headers["set-cookie"].lower()
    assert "httponly" in guardado and "samesite=strict" in guardado
    assert c.get("/api/livros", headers={"Origin": "http://site.com"}).status_code == 403


def test_salvar_como(tmp_path, monkeypatch):
    monkeypatch.setattr(computador, "ultimo", None)
    monkeypatch.setattr(computador, "salvar_como", lambda nome: tmp_path / nome)
    r = cliente.post("/api/computador/salvar", files={"arquivo": ("livro é.epub", b"PK")})
    assert r.json() == {"caminho": str(tmp_path / "livro é.epub")} and (tmp_path / "livro é.epub").read_bytes() == b"PK"
    abertas = []
    monkeypatch.setattr(computador, "abrir_pasta", abertas.append)
    cliente.post("/api/computador/pasta/salvo")
    monkeypatch.setattr(computador, "salvar_como", lambda nome: None)
    assert cliente.post("/api/computador/salvar", files={"arquivo": ("x", b"PK")}).json() == {"caminho": None}
    assert abertas == [tmp_path]


def test_links_so_da_internet(monkeypatch):
    abertos = []
    monkeypatch.setattr(computador, "abrir_link", abertos.append)
    for url in ("file:///etc/passwd", "javascript:alert(1)", "C:\\Windows\\System32\\calc.exe", "ms-settings:"):
        assert cliente.post("/api/computador/link", json={"url": url}).status_code == 422
    assert cliente.post("/api/computador/link", json={"url": "https://exemplo.com/a"}).status_code == 200 and abertos == ["https://exemplo.com/a"]


def test_arquivo_pedido_vale_uma_vez(tmp_path, monkeypatch):
    monkeypatch.setattr(computador, "pedido", None)
    monkeypatch.setattr(computador, "mostrar", lambda: None)
    (tmp_path / "conto é.txt").write_bytes(b"oi")
    cliente.post("/api/computador/chamar", json={"arquivo": str(tmp_path / "nada.txt")})
    assert cliente.get("/api/computador/pedido").status_code == 204
    cliente.post("/api/computador/chamar", json={"arquivo": str(tmp_path / "conto é.txt")})
    r = cliente.get("/api/computador/pedido")
    assert r.content == b"oi" and r.headers["x-releia-nome"] == "conto%20%C3%A9.txt" and cliente.get("/api/computador/pedido").status_code == 204


class Evento(list):
    def __iadd__(self, f):
        self.append(f)
        return self


def test_fechar_espera_a_tela_guardar(monkeypatch):
    for nome in ("salvar_como", "fechar", "mostrar", "mudar_titulo"):
        monkeypatch.setattr(computador, nome, None)
    fechadas = []
    w = types.SimpleNamespace(events=types.SimpleNamespace(closing=Evento(), resized=Evento(), minimized=Evento(), maximized=Evento(), restored=Evento()),
                              destroy=lambda: fechadas.append(1), set_title=None)
    j = janela.Janela(types.SimpleNamespace(create_window=lambda *a, **k: w), "chave")
    monkeypatch.setattr(janela.faulthandler, "dump_traceback_later", lambda *a, **k: vigia.append(k["exit"]))
    vigia, avisos = [], []
    monkeypatch.setattr(computador, "avisar", lambda x: avisos.append(x) or True)
    assert j.ao_fechar() is False and avisos == ["fechar"]
    computador.fechar(False)
    assert not fechadas and j.ao_fechar() is False
    computador.fechar(True)
    assert fechadas and not vigia and j.ao_fechar() is True and vigia == [True]
    # Tela travada: o segundo clique, depois de um tempo, fecha.
    j.pode_fechar, j.esperando_desde = False, janela.time.time() - 5
    assert j.ao_fechar() is True
    # Sem tela para ouvir, fecha na hora.
    j.esperando_desde = None
    monkeypatch.setattr(computador, "avisar", lambda x: False)
    assert j.ao_fechar() is True


@pytest.mark.parametrize("sistema", ["win32", "linux"])
def test_salvar_como_nunca_passa_por_cima_sem_perguntar(tmp_path, monkeypatch, sistema):
    monkeypatch.setattr(janela.sys, "platform", sistema)
    escolhido = [str(tmp_path / "livro")]
    falsa = types.SimpleNamespace(w=types.SimpleNamespace(create_file_dialog=lambda *a, **k: tuple(escolhido) or None),
                                  webview=types.SimpleNamespace(FileDialog=types.SimpleNamespace(SAVE=30)),
                                  salvar_como_windows=lambda *a: escolhido[0] if escolhido else None)
    assert janela.Janela.salvar_como(falsa, "x.epub") == tmp_path / "livro.epub"
    (tmp_path / "livro.epub").write_bytes(b"meu")
    assert janela.Janela.salvar_como(falsa, "x.epub") == tmp_path / "livro (2).epub"
    escolhido[0] = str(tmp_path / "livro.EPUB")
    assert janela.Janela.salvar_como(falsa, "x.epub") == tmp_path / "livro.EPUB"
    escolhido.clear()
    assert janela.Janela.salvar_como(falsa, "x.epub") is None


def test_um_programa_por_vez():
    t = janela.pegar_trava()
    assert t and janela.pegar_trava() is None
    t.close()
    outra = janela.pegar_trava()
    assert outra
    outra.close()


def test_recado_velho_nao_impede_de_abrir():
    assert janela.chamar_o_que_ja_esta_aberto(None) is False
    dados.gravar(janela.ABERTO, {"porta": 9, "chave": "x"})
    assert janela.chamar_o_que_ja_esta_aberto(None) is False
