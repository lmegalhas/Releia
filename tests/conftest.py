import pytest

from releia import biblioteca
from releia.drive import rotas


@pytest.fixture(autouse=True)
def pasta_de_dados(tmp_path, monkeypatch):
    """Nenhum teste encosta na pasta de dados de verdade."""
    monkeypatch.setenv("RELEIA_DADOS", str(tmp_path / "dados"))
    monkeypatch.setenv("RELEIA_LIVROS", str(tmp_path / "livros"))
    monkeypatch.setattr(biblioteca, "_onde", {})
    for variavel in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "GEMINI_API_KEY", "RELEIA_MODELO"):
        monkeypatch.setenv(variavel, "")  # registra o valor de antes, para desfazer o que o teste guardar
        monkeypatch.delenv(variavel)
    rotas.cofre.fechar()
    rotas.drive.pedido, rotas.drive.acesso = None, ("", 0.0)


@pytest.fixture
def pasta_de_livros():
    return biblioteca.pasta()
