import base64
import io
import json
import os
import shutil
import zipfile
from types import SimpleNamespace

import anthropic
import pytest
from fastapi.testclient import TestClient

from releia.revisao import ia
from releia.app import app
from releia.consertos import consertar, reparar_html
from releia.epub import Epub, ErroEpub
from releia.paginas import texto_de

CONTAINER = """<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>"""


def pagina(corpo, titulo="T"):
    return f'<html xmlns="http://www.w3.org/1999/xhtml"><head><title>{titulo}</title></head><body>{corpo}</body></html>'


def montar(arquivos, itens, espinha, versao="3.0", meta=None, toc=""):
    if meta is None:
        meta = '<dc:title>Livro</dc:title><dc:language>pt-BR</dc:language><dc:identifier id="uid">urn:uuid:0b0e2f0a-6c1d-4b52-9c39-0d0f3a6f1c11</dc:identifier>'
        if versao == "3.0":
            meta += '<meta property="dcterms:modified">2026-01-01T00:00:00Z</meta>'
    opf = (f'<package xmlns="http://www.idpf.org/2007/opf" version="{versao}" unique-identifier="uid">'
           f'<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">{meta}</metadata><manifest>{itens}</manifest>'
           f'<spine{toc}>{"".join(f"<itemref idref={chr(34)}{i}{chr(34)}/>" for i in espinha)}</spine></package>')
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("mimetype", "application/epub+zip")
        z.writestr("META-INF/container.xml", CONTAINER)
        z.writestr("OEBPS/content.opf", opf)
        for n, d in arquivos.items():
            z.writestr("OEBPS/" + n, d)
    return b.getvalue()


def item(i, href, tipo="application/xhtml+xml", extra=""):
    return f'<item id="{i}" href="{href}" media-type="{tipo}"{extra}/>'


NAV = ('<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"><head><title>S</title></head>'
       '<body><nav epub:type="toc"><ol><li><a href="c1.xhtml">Um</a></li></ol></nav></body></html>')


def saudavel():
    return montar({"c1.xhtml": pagina("<h1>Um</h1><p>Olá.</p>"), "nav.xhtml": NAV},
                  item("c1", "c1.xhtml") + item("nav", "nav.xhtml", extra=' properties="nav"'), ["c1"])


def quebrado(versao="3.0"):
    return montar(
        {
            "c1.xhtml": pagina('<h1>Capítulo 1</h1><p>Pão&nbsp;&amp; vinho & mel<br>fim</p>'
                               '<p><a href="C2.xhtml#nada">vai</a></p>'),
            "c2.xhtml": pagina("<h1>Capítulo 2</h1>"
                               "<p>Ela caminhou devagar pela rua escura até que</p>\n<p>encontrou a <i>porta</i> aberta.</p>"),
        },
        item("c1", "c1.xhtml") + item("c2", "c2.xhtml") + item("x", "sumiu.xhtml"),
        ["c1", "x", "c2"], versao, meta="",
    )


def test_livro_saudavel_sai_identico():
    entrada = saudavel()
    saida, oc = consertar(entrada)
    assert oc == []
    assert Epub(saida).arquivos == Epub(entrada).arquivos
    with zipfile.ZipFile(io.BytesIO(saida)) as z:
        assert z.infolist()[0].filename == "mimetype"
        assert z.infolist()[0].compress_type == zipfile.ZIP_STORED


@pytest.mark.parametrize("versao", ["2.0", "3.0"])
def test_conserta_estrutura(versao):
    saida, oc = consertar(quebrado(versao))
    assert {"arquivo", "html", "link", "sumario", "metadado", "paragrafo"} <= {o["tipo"] for o in oc}
    epub = Epub(saida)
    c1 = epub.arquivos["OEBPS/c1.xhtml"].decode()
    assert "Pão\u00a0&amp; vinho &amp; mel" in c1
    assert 'href="c2.xhtml"' in c1
    assert epub.ordem_de_leitura() == ["OEBPS/c1.xhtml", "OEBPS/c2.xhtml"]
    # Sem pedir, os parágrafos ficam como estavam.
    assert epub.arquivos["OEBPS/c2.xhtml"] == Epub(quebrado(versao)).arquivos["OEBPS/c2.xhtml"]
    # Rodar de novo não acha mais nada a consertar.
    assert not [o for o in consertar(saida)[1] if o["corrigido"]]


def test_versos_nao_sao_paragrafos_cortados():
    dados = montar({"c1.xhtml": pagina("<h1>Um</h1><p>amor é fogo que arde</p><p>sem se ver</p>"), "nav.xhtml": NAV},
                   item("c1", "c1.xhtml") + item("nav", "nav.xhtml", extra=' properties="nav"'), ["c1"])
    assert consertar(dados)[1] == []


def test_html_nao_perde_texto():
    ok = reparar_html(pagina("<p>um <b>dois</p><p>três</p>").encode())
    assert ok is None or "".join("".join(ok.getroot().itertext()).split()) == "Tumdoistrês"
    assert reparar_html(b"isto nao e uma pagina") is None


def test_link_sem_conserto_so_avisa():
    dados = montar({"c1.xhtml": pagina('<h1>Um</h1><p><img src="foto.png" alt=""/></p>'), "nav.xhtml": NAV},
                   item("c1", "c1.xhtml") + item("nav", "nav.xhtml", extra=' properties="nav"'), ["c1"])
    (o,) = consertar(dados)[1]
    assert o["tipo"] == "link" and not o["corrigido"]


def test_recusa_drm_e_arquivo_invalido():
    b = io.BytesIO(saudavel())
    with zipfile.ZipFile(b, "a") as z:
        z.writestr("META-INF/rights.xml", "<r/>")
    with pytest.raises(ErroEpub, match="DRM"):
        consertar(b.getvalue())
    with pytest.raises(ErroEpub):
        consertar(b"nada")


def test_api():
    c = TestClient(app, base_url="http://127.0.0.1")
    assert "Releia" in c.get("/").text
    r = c.post("/api/consertar", files={"arquivo": ("meu livro.epub", quebrado())})
    assert r.status_code == 200
    Epub(base64.b64decode(r.json()["epub"]))
    r = c.post("/api/consertar", files={"arquivo": ("x.epub", b"nada")})
    assert r.status_code == 422 and "EPUB" in r.json()["detail"]


@pytest.mark.skipif(not shutil.which("java"), reason="EPUBCheck precisa de Java")
@pytest.mark.parametrize("versao", ["2.0", "3.0"])
def test_epubcheck_aprova_o_resultado(versao, tmp_path):
    from epubcheck import EpubCheck

    antes, depois = tmp_path / "antes.epub", tmp_path / "depois.epub"
    antes.write_bytes(quebrado(versao))
    depois.write_bytes(consertar(quebrado(versao))[0])
    assert not EpubCheck(str(antes)).valid
    r = EpubCheck(str(depois))
    assert r.valid, r.messages


def test_tela_marca_o_problema_no_paragrafo_certo():
    c = TestClient(app, base_url="http://127.0.0.1")
    epub = c.get("/api/exemplo").content
    d = c.post("/api/consertar", files={"arquivo": ("e.epub", epub)}).json()
    assert d["ficha"]["title"] == "O farol da ilha torta" and d["capa"].startswith("data:image/png;base64,")
    assert [p["titulo"] for p in d["paginas"]][:2] == ["A chegada", "A casa do faroleiro"]
    corte = next(o for o in d["ocorrencias"] if o["tipo"] == "paragrafo")
    assert texto_de(d["paginas"][corte["pagina"]]["blocos"][corte["bloco"]]["corridas"]).endswith("ela precisou")
    imagem = next(o for o in d["ocorrencias"] if o["mensagem"].startswith("Imagem"))
    assert d["paginas"][imagem["pagina"]]["blocos"][imagem["bloco"]]["tipo"] == "imagem"

    # Editar, passando pela validação do servidor.
    pagina = d["paginas"][5]
    op = {"tipo": "trocar", "arquivo": pagina["arquivo"], "bloco": 0, "antes": pagina["blocos"][:1],
          "depois": [pagina["blocos"][0] | {"corridas": [{"t": "O barco das sete", "m": []}]}]}
    enviar = lambda ops: c.post("/api/consertar", files={"arquivo": ("e.epub", epub), "operacoes": ("o", json.dumps(ops))})
    r = enviar([op, {"tipo": "ficha", "campo": "title", "valor": "Farol & mar"}])
    livro = Epub(base64.b64decode(r.json()["epub"]))
    assert "<h1>O barco das sete</h1>" in livro.arquivos["OEBPS/cap6.xhtml"].decode()
    assert "O barco das sete" in livro.arquivos["OEBPS/sumario.xhtml"].decode()
    assert "Farol &amp; mar" in livro.arquivos["OEBPS/livro.opf"].decode()
    assert "não bate" in enviar([op, op]).json()["detail"]
    assert enviar([{"tipo": "apagar tudo"}]).status_code == 422
    for arquivo in ("estilo.css", "tela.js", "fontes/literata.woff2"):
        assert c.get("/web/" + arquivo).status_code == 200


CHAT = {"modulo": "chat", "categoria": "Pedido no chat"}


class RunnerFalso:
    """Faz o papel do modelo: usa as ferramentas e responde."""

    def __init__(self, chamadas, parada="end_turn"):
        self.chamadas, self.parada, self.resultados = chamadas, parada, []

    def __call__(self, **kw):
        self.pedido = kw
        ferramentas = {f.name: f for f in kw["tools"] if not isinstance(f, dict)}
        uso = SimpleNamespace(input_tokens=1000, output_tokens=100)
        yield SimpleNamespace(stop_reason="tool_use", usage=uso, content=[
            SimpleNamespace(type="tool_use", name=n, input=a) for n, a in self.chamadas])
        self.resultados = [ferramentas[n].call(args) for n, args in self.chamadas]
        yield SimpleNamespace(stop_reason=self.parada, usage=uso, content=[SimpleNamespace(type="text", text="Pronto.")])


def pedir_ao_agente(monkeypatch, runner, **extra):
    monkeypatch.setattr(ia, "criar_cliente", lambda: SimpleNamespace(
        beta=SimpleNamespace(messages=SimpleNamespace(tool_runner=runner))))
    r = TestClient(app, base_url="http://127.0.0.1").post("/api/agente", json={
        "pedido": "Revise", "pagina": 0, "titulo": "L", **extra,
        "paginas": [{"titulo": "Um", "blocos": [{"tipo": "titulo", "texto": "Um"}, {"tipo": "texto", "texto": "A gente fomos. Fim fim."}]},
                    {"titulo": "Dois", "blocos": [{"tipo": "texto", "texto": "Marina saiu."}]}]})
    assert r.status_code == 200
    return [json.loads(x) for x in r.text.splitlines()]


def test_agente_so_aceita_sugestao_que_existe_no_texto(monkeypatch):
    base = {"pagina": 0, "bloco": 1, "motivo": "Concordância"}
    runner = RunnerFalso([
        ("buscar", {"texto": "marina"}), ("ler_pagina", {"pagina": 1}),
        ("trocar_trecho", base | {"trecho": "fomos", "novo": "foi"}),
        ("trocar_trecho", base | {"trecho": "inventado", "novo": "x"}),
        ("trocar_trecho", base | {"trecho": "im", "novo": "x"}),
        ("trocar_trecho", base | {"bloco": 99, "trecho": "a", "novo": "x"}),
    ])
    ev = pedir_ao_agente(monkeypatch, runner)
    assert [e["passo"] for e in ev if "passo" in e] == ["Procurando “marina” no livro", "Lendo “Dois”", "Preparando sugestões"]
    assert [e["notas"] for e in ev if "notas" in e] == [[base | CHAT | {"tipo": "texto", "trecho": "fomos", "novo": "foi", "inicio": 8}]]
    assert sum(e.get("custo", 0) for e in ev) == pytest.approx(0.0003)
    assert ev[-1] == {"resposta": "Pronto.", "completo": True}
    assert "Marina saiu" in runner.resultados[0] and "Marina saiu" in runner.resultados[1]
    assert all(x.startswith("Erro") for x in runner.resultados[3:])
    assert "A gente fomos" in runner.pedido["messages"][-1]["content"]


def test_conversa_so_propoe(monkeypatch):
    runner = RunnerFalso([
        ("trocar_no_livro", {"de": "Marina", "para": "Ana", "motivo": "Pedido"}),
        ("inserir_paragrafos", {"pagina": 1, "depois_do_bloco": 0, "paragrafos": ["Um.", " "], "motivo": "Pedido"}),
        ("mudar_bloco", {"pagina": 0, "bloco": 1, "acao": "titulo", "motivo": "Pedido"}),
        ("formatar", {"pagina": 0, "bloco": 1, "trecho": "Fim", "estilo": "italico", "motivo": "Pedido"}),
        ("mudar_ficha", {"campo": "autoria", "valor": "Eu"}),
        ("criar_capitulo", {"depois_da_pagina": 1, "titulo": "Três", "paragrafos": ["Oi."]}),
        ("mudar_bloco", {"pagina": 1, "bloco": 0, "acao": "juntar_com_proximo", "motivo": "x"}),
    ])
    s = [x for e in pedir_ao_agente(monkeypatch, runner) for x in e.get("notas", [])]
    assert [x["tipo"] for x in s] == ["texto", "inserir", "bloco", "formatar", "ficha", "capitulo"]
    assert s[0] == CHAT | {"tipo": "texto", "pagina": 1, "bloco": 0, "inicio": 0, "trecho": "Marina", "novo": "Ana", "motivo": "Pedido"}
    assert s[1]["textos"] == ["Um."] and s[4]["campo"] == "creator"
    assert runner.resultados[-1].startswith("Erro")


def test_agente_sem_chave_explica(monkeypatch):
    def recusar(**_):
        raise anthropic.AnthropicError("sem credencial")
    assert "Ajustes" in pedir_ao_agente(monkeypatch, recusar)[-1]["erro"]
    assert "recusou" in pedir_ao_agente(monkeypatch, RunnerFalso([], "refusal"))[-1]["erro"]


def test_env_nao_passa_por_cima(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text("# nota\nRELEIA_A=\"um\"\nRELEIA_B=dois\nRELEIA_C=\n")
    monkeypatch.setenv("RELEIA_B", "antes")
    monkeypatch.setenv("RELEIA_A", "")
    monkeypatch.delenv("RELEIA_A")
    ia.carregar_env(tmp_path / ".env")
    assert os.environ["RELEIA_A"] == "um" and os.environ["RELEIA_B"] == "antes" and "RELEIA_C" not in os.environ
