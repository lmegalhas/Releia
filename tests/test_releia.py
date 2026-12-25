import base64
import io
import json
import shutil
import zipfile
from types import SimpleNamespace

import anthropic
import pytest
from fastapi.testclient import TestClient

from releia import agente, exemplo
from releia.app import app
from releia.consertos import consertar, reparar_html
from releia.epub import Epub, ErroEpub, gravar_xml, ler_xml
from releia.paginas import blocos, texto_do_bloco, trocar_texto

UNIR = [{"tipo": "unir"}]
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


def test_junta_paragrafos_quando_pedido():
    c2 = Epub(consertar(quebrado(), UNIR)[0]).arquivos["OEBPS/c2.xhtml"].decode()
    assert "<p>Ela caminhou devagar pela rua escura até que encontrou a <i>porta</i> aberta.</p>" in c2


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
    c = TestClient(app)
    assert "Releia" in c.get("/").text
    r = c.post("/api/consertar", files={"arquivo": ("meu livro.epub", quebrado())}, data={"operacoes": json.dumps(UNIR)})
    assert r.status_code == 200 and r.json()["nome"] == "meu livro-releia.epub"
    Epub(base64.b64decode(r.json()["epub"]))
    r = c.post("/api/consertar", files={"arquivo": ("x.epub", b"nada")})
    assert r.status_code == 422 and "EPUB" in r.json()["detail"]


@pytest.mark.skipif(not shutil.which("java"), reason="EPUBCheck precisa de Java")
@pytest.mark.parametrize("versao", ["2.0", "3.0"])
def test_epubcheck_aprova_o_resultado(versao, tmp_path):
    from epubcheck import EpubCheck

    antes, depois = tmp_path / "antes.epub", tmp_path / "depois.epub"
    antes.write_bytes(quebrado(versao))
    depois.write_bytes(consertar(quebrado(versao), UNIR)[0])
    assert not EpubCheck(str(antes)).valid
    r = EpubCheck(str(depois))
    assert r.valid, r.messages


def test_tela_marca_o_problema_no_paragrafo_certo():
    c = TestClient(app)
    epub = c.get("/api/exemplo").content

    def abrir(operacoes):
        r = c.post("/api/consertar", files={"arquivo": ("e.epub", epub)}, data={"operacoes": json.dumps(operacoes)})
        assert r.status_code == 200
        return r.json()

    d = abrir([])
    assert d["ficha"]["title"] == "O farol da ilha torta" and d["capa"].startswith("data:image/svg+xml;base64,")
    assert [p["titulo"] for p in d["paginas"]][:2] == ["A chegada", "A casa do faroleiro"]
    corte = next(o for o in d["ocorrencias"] if o["tipo"] == "paragrafo")
    assert d["paginas"][corte["pagina"]]["blocos"][corte["bloco"]]["texto"].endswith("ela precisou")
    imagem = next(o for o in d["ocorrencias"] if o["mensagem"].startswith("Imagem"))
    assert d["paginas"][imagem["pagina"]]["blocos"][imagem["bloco"]]["tipo"] == "imagem"

    d = abrir(UNIR)
    corte = next(o for o in d["ocorrencias"] if o["tipo"] == "paragrafo")
    assert corte["corrigido"]
    assert "precisou abrir todas" in d["paginas"][corte["pagina"]]["blocos"][corte["bloco"]]["texto"]
    for arquivo in ("estilo.css", "tela.js", "fontes/literata.woff2"):
        assert c.get("/web/" + arquivo).status_code == 200


def test_edicao_preserva_marcacao():
    def editar(antes, novo):
        a = ler_xml(pagina(f"<p>{antes}</p>").encode())
        trocar_texto(blocos(a)[1][0], novo)
        return gravar_xml(a).decode().split("<body>")[1].split("</body>")[0]

    assert editar("Ela <i>nunca</i> foi\n lá.", "Ela nunca foi até lá!") == "<p>Ela <i>nunca</i> foi até lá!</p>"
    assert editar("Ela <i>nunca</i> foi.", "Ela jamais foi.") == "<p>Ela <i>jamais</i> foi.</p>"
    assert editar("um<br/>dois", "um tres") == "<p>um<br/>tres</p>"
    assert editar("<b>a</b>", "novo começo a") == "<p><b>novo começo a</b></p>"
    for novo in ("x", "Outra frase, bem diferente.", "Ela foi nunca foi lá"):
        a = ler_xml(pagina('<p>Ela <i>nunca <b>mais</b></i> foi <a href="#x">lá</a>.</p>').encode())
        el = blocos(a)[1][0]
        trocar_texto(el, novo)
        assert texto_do_bloco(el) == novo


def test_operacoes_do_editor():
    epub = exemplo.criar()
    op = {"tipo": "texto", "arquivo": "OEBPS/cap6.xhtml", "bloco": 0, "antes": "O barco das seis", "depois": "O barco das sete"}
    saida, _ = consertar(epub, [op, {"tipo": "ficha", "campo": "title", "valor": "Farol & mar"}, *UNIR])
    livro = Epub(saida)
    assert "<h1>O barco das sete</h1>" in livro.arquivos["OEBPS/cap6.xhtml"].decode()
    assert "O barco das sete" in livro.arquivos["OEBPS/sumario.xhtml"].decode()
    assert "Farol &amp; mar" in livro.arquivos["OEBPS/livro.opf"].decode()
    with pytest.raises(ErroEpub, match="não bate"):
        consertar(epub, [op | {"antes": "outra coisa"}])
    c = TestClient(app)
    r = c.post("/api/consertar", files={"arquivo": ("e.epub", epub)}, data={"operacoes": '[{"tipo":"apagar tudo"}]'})
    assert r.status_code == 422


class RunnerFalso:
    """Faz o papel do modelo: usa as ferramentas e responde."""

    def __init__(self, chamadas, parada="end_turn"):
        self.chamadas, self.parada, self.resultados = chamadas, parada, []

    def __call__(self, **kw):
        self.pedido = kw
        ferramentas = {f.name: f for f in kw["tools"]}
        self.resultados = [ferramentas[n].call(args) for n, args in self.chamadas]
        self.mensagem = SimpleNamespace(stop_reason=self.parada, content=[SimpleNamespace(type="text", text="Pronto.")])
        return SimpleNamespace(until_done=lambda: self.mensagem)


def pedir_ao_agente(monkeypatch, runner):
    monkeypatch.setattr(agente, "criar_cliente", lambda: SimpleNamespace(
        beta=SimpleNamespace(messages=SimpleNamespace(tool_runner=runner))))
    return TestClient(app).post("/api/agente", json={
        "pedido": "Revise", "pagina": 0, "titulo": "L",
        "paginas": [{"titulo": "Um", "blocos": [{"tipo": "titulo", "texto": "Um"}, {"tipo": "texto", "texto": "A gente fomos. Fim fim."}]},
                    {"titulo": "Dois", "blocos": [{"tipo": "texto", "texto": "Marina saiu."}]}]})


def test_agente_so_aceita_sugestao_que_existe_no_texto(monkeypatch):
    base = {"pagina": 0, "bloco": 1, "motivo": "Concordância"}
    runner = RunnerFalso([
        ("buscar", {"texto": "marina"}), ("ler_pagina", {"pagina": 1}),
        ("sugerir_edicao", base | {"trecho": "fomos", "novo": "foi"}),
        ("sugerir_edicao", base | {"trecho": "inventado", "novo": "x"}),
        ("sugerir_edicao", base | {"trecho": "im", "novo": "x"}),
        ("sugerir_edicao", base | {"bloco": 99, "trecho": "a", "novo": "x"}),
    ])
    r = pedir_ao_agente(monkeypatch, runner)
    assert r.status_code == 200
    assert r.json() == {"resposta": "Pronto.", "sugestoes": [base | {"trecho": "fomos", "novo": "foi"}]}
    assert "Marina saiu" in runner.resultados[0] and "Marina saiu" in runner.resultados[1]
    assert all(x.startswith("Erro") for x in runner.resultados[3:])
    assert "A gente fomos" in runner.pedido["messages"][-1]["content"]


def test_agente_sem_chave_explica(monkeypatch):
    def recusar(**_):
        raise anthropic.AnthropicError("sem credencial")
    r = pedir_ao_agente(monkeypatch, recusar)
    assert r.status_code == 503 and "ANTHROPIC_API_KEY" in r.json()["detail"]
    assert pedir_ao_agente(monkeypatch, RunnerFalso([], "refusal")).status_code == 502
