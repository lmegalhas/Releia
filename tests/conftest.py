import pytest

from releia.drive import rotas


@pytest.fixture(autouse=True)
def pasta_de_dados(tmp_path, monkeypatch):
    """Nenhum teste encosta na pasta de dados de verdade."""
    monkeypatch.setenv("RELEIA_DADOS", str(tmp_path / "dados"))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    rotas.cofre.fechar()
    rotas.drive.pedido, rotas.drive.acesso = None, ("", 0.0)
