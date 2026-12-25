"""Arquivos finais: EPUB, PDF e Word. Só sai o que está no livro; nota e sugestão ficam na tela."""

from . import pdf, word
from .comum import Original

TIPOS = {
    "epub": "application/epub+zip",
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def exportar(consertador, formato, **opcoes):
    """Devolve (bytes, avisos). As opções só valem para o PDF."""
    if formato == "epub":
        return consertador.epub.salvar(), []
    livro = Original(consertador)
    dados = pdf.gerar(livro, **opcoes) if formato == "pdf" else word.gerar(livro)
    return dados, list(livro.avisos)
