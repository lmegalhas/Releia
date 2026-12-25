import io
import json
from urllib.parse import unquote

import pytest
from docx import Document
from fastapi.testclient import TestClient
from pypdf import PdfReader

from releia import criar, exemplo
from releia.app import app

c = TestClient(app, base_url="http://127.0.0.1")


def exportar(dados, tipo, ops=(), **opcoes):
    r = c.post("/api/exportar", files={"arquivo": ("l.epub", dados), "operacoes": ("o", json.dumps(list(ops)))},
               data={"formato": tipo, "opcoes": json.dumps(opcoes)})
    assert r.status_code == 200, r.text
    return r.content, unquote(r.headers["X-Releia-Nome"]), json.loads(unquote(r.headers["X-Releia-Avisos"]))


CORPO = ('<h1>Um</h1><p>Texto <b>forte</b> &amp; <i>leve</i> com <a href="https://a.com">link</a> 🙂.</p><hr/>'
         "<ol><li>primeiro</li><li>segundo</li></ol><blockquote><p>citado</p></blockquote>"
         '<ol><li>de novo</li></ol><p style="text-align: center">no meio</p><p></p><p><a href="cap2.xhtml">adiante</a></p>')


def test_pdf():
    dados, nome, avisos = exportar(criar.montar_epub("Meu: livro", "Eu", [("Um", CORPO), ("Dois", "<h1>Dois</h1><p>Fim.</p>")]), "pdf")
    pdf = PdfReader(io.BytesIO(dados))
    texto = [p.extract_text() for p in pdf.pages]
    assert nome == "Meu livro.pdf" and pdf.metadata.title == "Meu: livro" and pdf.metadata.author == "Eu"
    assert [x.title for x in pdf.outline] == ["Um", "Dois"]
    um, dois = (next(n for n, t in enumerate(texto) if marca in t) for marca in ("primeiro", "Fim."))
    assert um % 2 == dois % 2 == 0  # índice par = página ímpar, à direita
    sumario = next(t for t in texto if "Sumário" in t)
    assert str(um + 1) in sumario and str(dois + 1) in sumario
    assert "1.\nprimeiro" in texto[um].replace(" \n", "\n") or "1. primeiro" in texto[um]
    assert len(avisos) == 1 and "🙂" in avisos[0]


@pytest.mark.parametrize("formato", ["a5", "14x21", "16x23", "a4"])
def test_pdf_opcoes(formato):
    dados, _, avisos = exportar(exemplo.criar(), "pdf", pagina=formato, corpo=12, com_capa=False, abrir_na_direita=False)
    pdf = PdfReader(io.BytesIO(dados))
    assert len(pdf.pages) <= 12 and "O barco encostou" in "".join(p.extract_text() for p in pdf.pages)
    assert avisos == ["A imagem mapa.png não está no livro."]


def test_word_ida_e_volta():
    dados, nome, _ = exportar(criar.montar_epub("Meu livro", "Eu", [("Um", CORPO), ("Dois", "<h1>Dois</h1><p>Fim.</p>")]), "docx")
    doc = Document(io.BytesIO(dados))
    assert nome == "Meu livro.docx" and doc.core_properties.author == "Eu"
    estilos = [(p.style.name, p.text) for p in doc.paragraphs]
    for x in (("Title", "Meu livro"), ("Heading 1", "Um"), ("List Number", "segundo"), ("Quote", "citado"), ("Heading 1", "Dois")):
        assert x in estilos
    numeros = [p._p.pPr.numPr.numId.val for p in doc.paragraphs if p.style.name == "List Number"]
    assert numeros[0] == numeros[1] != numeros[2]  # a segunda lista recomeça do 1
    de_volta = c.post("/api/importar", files={"arquivo": ("x.docx", dados)}).content
    v = c.post("/api/consertar", files={"arquivo": ("x.epub", de_volta)}).json()
    assert v["ficha"]["title"] == "Meu livro" and [p["titulo"] for p in v["paginas"]][-2:] == ["Um", "Dois"]


def test_edicoes_aceitas_entram_e_epub_sai_limpo():
    ops = [{"tipo": "ficha", "campo": "title", "valor": "Outro"}]
    dados, nome, _ = exportar(exemplo.criar(), "epub", ops)
    assert nome == "Outro.epub" and dados[:2] == b"PK"
    assert c.post("/api/exportar", files={"arquivo": ("l.epub", dados)}, data={"formato": "pdf", "opcoes": '{"corpo": 99}'}).status_code == 422
