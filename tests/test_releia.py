import base64
import io
import shutil
import zipfile

import pytest
from fastapi.testclient import TestClient

from releia.app import app
from releia.consertos import consertar, reparar_html
from releia.epub import Epub, ErroEpub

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
    c2 = Epub(consertar(quebrado(), True)[0]).arquivos["OEBPS/c2.xhtml"].decode()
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
    r = c.post("/api/consertar", files={"arquivo": ("meu livro.epub", quebrado())}, data={"juntar_paragrafos": "true"})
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
    depois.write_bytes(consertar(quebrado(versao), True)[0])
    assert not EpubCheck(str(antes)).valid
    r = EpubCheck(str(depois))
    assert r.valid, r.messages
