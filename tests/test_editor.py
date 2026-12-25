import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient

from releia import criar, exemplo
from releia.app import app
from releia.consertos import Consertador
from releia.epub import Epub, ErroEpub, gravar_xml, ler_xml
from releia.paginas import blocos, texto_de, trocar
from releia.visao import montar

PNG = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="


def arvore(corpo):
    return ler_xml(f'<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"><head><title>T</title></head><body>{corpo}</body></html>'.encode())


def corpo(a):
    return gravar_xml(a).decode().split("<body>")[1].split("</body>")[0]


def p(texto, **k):
    return {"tipo": "texto", "marca": "p", "atributos": {}, "corridas": [{"t": texto, "m": []}] if texto else [],
            "recipiente": None, **k}


def test_reescrever_um_bloco_nao_perde_nada():
    original = ('<p class="a" id="i">Um <i class="x">dois <b>três</b></i><br/>quatro <a id="pg1"/>'
                '<a href="#i" epub:type="noteref">1</a> <img src="f.png" alt="f"/> fim.</p>')
    a = arvore(original)
    b = blocos(a)[0][0]
    novo = json.loads(json.dumps(b))
    novo["corridas"][-1]["t"] += "!"
    trocar(a, 0, [b], [novo])
    assert corpo(a) == original.replace("fim.", "fim.!")


def test_dividir_juntar_apagar_e_criar():
    a = arvore('<p class="c" id="z">um dois</p>\n<p>três</p>')
    b = blocos(a)[0]
    trocar(a, 0, b[:1], [b[0] | {"corridas": [{"t": "um", "m": []}]}, b[0] | {"corridas": [{"t": "dois", "m": []}]}])
    assert corpo(a) == '<p class="c" id="z">um</p><p class="c">dois</p>\n<p>três</p>'
    b = blocos(a)[0]
    trocar(a, 1, b[1:], [p("dois três")])
    assert corpo(a) == '<p class="c" id="z">um</p><p class="c">dois três</p>\n'
    trocar(a, 0, blocos(a)[0][:1], [])
    assert corpo(a) == '<p class="c">dois três</p>\n'
    b = blocos(a)[0]
    trocar(a, 0, b, [b[0], {"tipo": "separador"}, p("")])
    assert [x["tipo"] for x in blocos(a)[0]] == ["texto", "separador", "texto"]
    with pytest.raises(ValueError):
        trocar(a, 0, blocos(a)[0], [])


def test_listas_citacao_titulo_e_alinhamento():
    a = arvore("<p>a</p><p>b</p><p>c</p>")

    def mudar(n, **k):
        b = blocos(a)[0][n]
        trocar(a, n, [b], [b | k])

    for n in range(3):
        mudar(n, marca="li", recipiente="ul")
    assert corpo(a) == "<ul><li>a</li><li>b</li><li>c</li></ul>"
    mudar(1, marca="p", recipiente=None)
    assert corpo(a) == "<ul><li>a</li></ul><p>b</p><ul><li>c</li></ul>"
    mudar(1, marca="p", recipiente="blockquote")
    assert "<blockquote><p>b</p></blockquote>" in corpo(a)
    mudar(1, marca="h2", recipiente=None, tipo="titulo", atributos={"style": "text-align: center"})
    assert '<h2 style="text-align: center">b</h2>' in corpo(a)
    b = blocos(a)[0][0]
    trocar(a, 0, [b], [b, b | {"corridas": [{"t": "novo", "m": []}]}])
    assert corpo(a).startswith("<ul><li>a</li><li>novo</li></ul>")


def test_bloco_com_lista_dentro_so_muda_o_texto():
    a = arvore("<ul><li>fora <i>x</i><ul><li>dentro</li></ul></li></ul>")
    b = blocos(a)[0]
    assert b[0]["composto"]
    trocar(a, 0, b[:1], [b[0] | {"corridas": [{"t": "aqui x", "m": []}]}])
    assert corpo(a) == "<ul><li>aqui <i>x</i><ul><li>dentro</li></ul></li></ul>"


def refazer(epub, ops):
    e = Epub(epub)
    c = Consertador(e)
    c.executar(ops)
    return e, montar(c)


@pytest.mark.parametrize("ncx", [False, True])
def test_capitulos_e_sumario(ncx):
    epub = exemplo.criar()
    if ncx:
        z = Epub(epub)
        z.arquivos["OEBPS/livro.opf"] = z.arquivos["OEBPS/livro.opf"].replace(b'version="3.0"', b'version="2.0"').replace(b' properties="cover-image"', b"")
        epub = z.salvar()
    e, v = refazer(epub, [])
    um = v["paginas"][0]
    ops = [
        {"tipo": "capitulo_novo", "depois_de": "OEBPS/cap1.xhtml", "titulo": "Novo & bom", "paragrafos": ["Oi"]},
        {"tipo": "capitulo_apagar", "arquivo": "OEBPS/cap2.xhtml"},
        {"tipo": "capitulo_mover", "arquivo": "OEBPS/cap6.xhtml", "depois_de": None},
        {"tipo": "trocar", "arquivo": "OEBPS/cap1.xhtml", "bloco": 0, "antes": um["blocos"][:1],
         "depois": [um["blocos"][0] | {"corridas": [{"t": "A volta", "m": []}]}]},
    ]
    e, v = refazer(epub, ops)
    esperado = ["O barco das seis", "A volta", "Novo & bom", "O caderno", "Noite de neblina", "Quem acende a luz"]
    assert [x["titulo"] for x in v["paginas"]] == esperado
    c = Consertador(Epub(e.salvar()))
    c.executar()
    (_, entradas), = c.listas_do_sumario()
    assert ["".join(x.itertext()) for _, _, x in entradas] == esperado
    assert any("a casa" not in o["mensagem"] and o["tipo"] == "link" for o in v["ocorrencias"])


def test_imagem_e_capa():
    e, v = refazer(exemplo.criar(), [
        {"tipo": "imagem", "modo": "inserir", "arquivo": "OEBPS/cap1.xhtml", "bloco": 1, "dados": PNG, "alt": "ponto"},
        {"tipo": "imagem", "modo": "trocar", "arquivo": "OEBPS/cap3.xhtml", "bloco": 3, "dados": PNG, "alt": ""},
        {"tipo": "capa", "dados": PNG},
    ])
    assert v["paginas"][0]["blocos"][2]["alt"] == "ponto"
    assert all(b["src"] in e.arquivos for pg in v["paginas"] for b in pg["blocos"] if b["tipo"] == "imagem")
    assert v["capa"].startswith("data:image/png")
    assert not [o for o in v["ocorrencias"] if o["mensagem"].startswith("Imagem")]
    with pytest.raises(ErroEpub, match="JPG"):
        refazer(exemplo.criar(), [{"tipo": "capa", "dados": "AAAA"}])


def test_novo_e_importar():
    c = TestClient(app, base_url="http://127.0.0.1")
    r = c.post("/api/novo", data={"titulo": "Meu <livro>", "autor": "Eu"})
    _, v = refazer(r.content, [])
    assert v["ficha"]["title"] == "Meu <livro>" and v["ocorrencias"] == [] and len(v["paginas"][0]["blocos"]) == 2
    texto = "Capítulo 1\n\nEra uma\nvez.\n\n***\n\nFim & só.\n\nCapítulo 2\n\nOutro."
    r = c.post("/api/importar", files={"arquivo": ("meu_livro.txt", texto.encode("cp1252"))})
    _, v = refazer(r.content, [])
    assert [x["titulo"] for x in v["paginas"]] == ["Capítulo 1", "Capítulo 2"] and v["ficha"]["title"] == "meu livro"
    assert texto_de(v["paginas"][0]["blocos"][1]["corridas"]) == "Era uma vez."
    assert c.post("/api/importar", files={"arquivo": ("a.pdf", b"x")}).status_code == 422
    assert c.post("/api/importar", files={"arquivo": ("a.docx", b"x")}).status_code == 422


def test_importar_word():
    w = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    par = lambda t, e="", r="": f'<w:p><w:pPr>{f"<w:pStyle w:val={chr(34)}{e}{chr(34)}/>" if e else ""}</w:pPr><w:r><w:rPr>{r}</w:rPr><w:t>{t}</w:t></w:r></w:p>'
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("word/document.xml", f'<w:document {w}><w:body>{par("O Livro", "Titulo")}{par("Início", "Ttulo1")}{par("Olá", r="<w:i/>")}{par("Meio", "Ttulo1")}{par("Tchau")}</w:body></w:document>')
        z.writestr("word/styles.xml", f'<w:styles {w}><w:style w:styleId="Ttulo1"><w:name w:val="heading 1"/></w:style><w:style w:styleId="Titulo"><w:name w:val="Title"/></w:style></w:styles>')
    _, v = refazer(criar.importar(b.getvalue(), "x.docx"), [])
    assert v["ficha"]["title"] == "O Livro" and [x["titulo"] for x in v["paginas"]] == ["Início", "Meio"]
    assert v["paginas"][0]["blocos"][1]["corridas"] == [{"t": "Olá", "m": [{"e": "em", "a": {}}]}]
