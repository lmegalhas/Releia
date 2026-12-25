import os
import re
from datetime import date

import pytest
from fastapi.testclient import TestClient
from test_releia import RunnerFalso, pedir_ao_agente

from releia import ajustes, dados
from releia.app import app
from releia.revisao import CAMADAS, consistencia, revisar
from releia.revisao.base import Livro, reescreve


def livro(*paginas, **k):
    return Livro([{"titulo": "T", "blocos": [{"tipo": "texto", "texto": t} for t in p]} for p in paginas], **k)


def notas(camada, *textos, **k):
    achadas = revisar(livro(textos, **k), [camada])["notas"]
    for n in achadas:
        assert n["modulo"] == camada and n["motivo"]
        for x in [n, *n["outros"]]:
            assert textos[x["bloco"]][x["inicio"]:x["inicio"] + len(x["trecho"])] == x["trecho"]
    return achadas


def aceitar(texto, camadas=("ortografia", "semantica"), **k):
    achadas = [n for c in camadas for n in notas(c, texto, **k) if n["novo"] is not None]
    for x in sorted(achadas, key=lambda x: -x["inicio"]):
        texto = texto[:x["inicio"]] + x["novo"] + texto[x["inicio"] + len(x["trecho"]):]
    return texto


@pytest.mark.parametrize("errado,certo", [
    ("Ela foi de de carro .", "Ela foi de carro."),
    ("Derrepente choveu,mas passou.", "De repente choveu, mas passou."),
    ("- Oi, disse.", "— Oi, disse."),
    ("- Tem alguém? - perguntou ela - Oi!", "— Tem alguém? — perguntou ela — Oi!"),
    ("— Fui - disse.", "— Fui — disse."),
    ("A linha norte - sul parou.", "A linha norte - sul parou."),
    ("Há dez anos atrás, a idéia tranqüila.", "Há dez anos, a ideia tranquila."),
    ("Fazem dois anos que saí..", "Faz dois anos que saí."),
    ("A excessão,, enfim.", "A exceção, enfim."),
    ("Começou à falar de segunda à sexta.", "Começou a falar de segunda a sexta."),
    ("Trouxe isso para mim ler, mais não quis.", "Trouxe isso para eu ler, mas não quis."),
    ("Porque você veio? E ficou porque?", "Por que você veio? E ficou por quê?"),
    ("Houveram festas a medida que chovia.", "Houve festas à medida que chovia."),
    ("Houve mandato de prisão e subiu para cima.", "Houve mandado de prisão e subiu."),
])
def test_regras_sem_ia(errado, certo):
    assert aceitar(errado) == certo


@pytest.mark.parametrize("texto", [
    "Ela disse: “há anos”... e saiu — sem pressa.", "O preço é 1,50 e o site é www.a.com.br.", "Vai-se indo, pouco a pouco.",
    "Bem-vindo. O Sr. Silva às vezes ri; Ana e a avó também!", "Ficou atrás da porta há dias.", "Foi à mulher e à uma hora saiu.",
    "Não saí porque chovia. Por que não? Eis o porquê.", "Houveram de voltar. Era sessão de cinema e seção eleitoral.",
])
def test_regras_nao_inventam(texto):
    assert aceitar(texto) == texto
    assert not [n for c in ("sintaxe", "consistencia", "fatos", "repeticoes") for n in notas(c, texto)]


def test_outro_idioma_nao_usa_regras_do_portugues():
    assert aceitar("The o o idéia", idioma="en") == "The o o idéia"


def test_sintaxe_e_repeticoes_so_apontam():
    longo = "Ela andou " + "e olhou a rua " * 20 + "até cansar."
    n = notas("sintaxe", longo, "Um (parêntese aberto.")
    assert [x["categoria"] for x in n] == ["Período longo", "Sinal sem par"] and all(x["novo"] is None for x in n)
    n = notas("repeticoes", "A janela abriu. Pela janela entrou vento.", "Falou lentamente, calmamente, tristemente.",
              "Na verdade sim. Na verdade não. É, na verdade, talvez.", "A construção da fundação andava.")
    assert {x["categoria"] for x in n} == {"Palavra repetida", "Advérbios em -mente", "Muleta", "Eco"}
    assert all(x["novo"] is None for x in n)
    assert CAMADAS["repeticoes"].limite == 0


def test_consistencia():
    n = notas("consistencia", "Era Flávia. Viu Flávia com Flávia e Flavia.", "O e-mail chegou. Outro e-mail, um email.",
              "“Oi.” “Não.” \"Sim.\"", "A Organização das Nações (ONU) e a Ordem Nova Unida (ONU).",
              "Foi na segunda-feira, 12 de março de 2019. Voltou em 31 de abril de 2020.")
    por = {x["categoria"]: x for x in n}
    assert (por["Nome com duas grafias"]["trecho"], por["Nome com duas grafias"]["novo"]) == ("Flavia", "Flávia")
    assert por["Palavra com duas grafias"]["trecho"] == "email" and "e-mail" in por["Palavra com duas grafias"]["motivo"]
    assert "aspas retas" in por["Padronização"]["motivo"] and len(por["Padronização"]["outros"]) == 1
    assert "Organização das Nações" in por["Sigla com dois significados"]["motivo"]
    assert "terça-feira" in por["Dia da semana"]["motivo"] and date(2019, 3, 12).weekday() == 1
    # Só um nome bem mais usado denuncia erro de uma letra. Plural e gênero não contam.
    assert [x["trecho"] for x in notas("consistencia", "e Marina viu Marina com Marina e Marina, mas Marima não.")] == ["Marima"]
    assert not notas("consistencia", "e Marina viu Marina com Marina e Marina, as Marinas e Marino.")


def test_fontes():
    paginas = [["Segundo pesquisas, 40% dormem mal.", "Silva (2010) discorda.", "Já (SOUZA, 2015, p. 3) confirma em https://a.com/x."]]
    l = livro(*paginas)
    l.paginas.append({"titulo": "R", "blocos": [{"tipo": "titulo", "texto": "Referências"}, {"tipo": "texto", "texto": "SILVA, João. Livro. 2010."},
                                               {"tipo": "texto", "texto": "MELO, Ana. Outro livro."}]})
    r = revisar(l, ["fatos"])
    assert [(n["categoria"], n["trecho"][:12]) for n in r["notas"]] == [
        ("Falta a fonte", "Segundo pesq"), ("Falta a fonte", "40%"), ("Citação sem referência", "(SOUZA, 2015"),
        ("Referência não citada", "MELO"), ("Referência incompleta", "MELO, Ana. O")]
    assert {f["especie"] for f in r["fontes"]} == {"dado", "citacao", "link"} and all(f["situacao"] == "sem_verificacao" for f in r["fontes"])


def test_dicionario_do_autor_cala_o_revisor():
    texto = "A idéia do Zé. A janela, a janela e a janela."
    assert notas("ortografia", texto) and notas("repeticoes", texto)
    assert not notas("ortografia", texto, dicionario=["Idéia"]) and not notas("repeticoes", texto, dicionario=["janela"])


def test_biblia_sem_ia():
    b = consistencia.biblia(livro(["Foi com Ana Lima. Viu Ana Lima em 1889."], ["Ana Lima riu da OMS, a Organização Mundial da Saúde (OMS)."]))
    assert [(x["categoria"], x["nome"], x["vezes"], x["paginas"]) for x in b] == [
        ("nome", "Ana Lima", 3, [0, 1]), ("sigla", "OMS", 2, [1]), ("data", "1889", 1, [0])]


def test_trava_do_texto_autoral():
    l = livro(["x"], dicionario=["oxente"])
    pode = lambda c, a, b: reescreve(CAMADAS[c], l, a, b) is None
    assert pode("ortografia", "eles foi", "eles foram") and pode("sintaxe", "na rua ela andava só", "ela andava só na rua")
    assert not pode("ortografia", "Era uma noite fria.", "A noite caía gelada sobre os telhados mudos da velha cidade.")
    assert not pode("repeticoes", "a janela", "o vidro") and not pode("ortografia", "oxente, vem", "nossa, vem")


BASE = {"camada": "ortografia", "categoria": "Concordância", "bloco": 1, "trecho": "A gente fomos", "comentario": "Verbo no singular."}


def test_ia_em_revisao_so_anota(monkeypatch):
    runner = RunnerFalso([
        ("anotar", BASE | {"sugestao": "A gente foi"}),
        ("anotar", BASE | {"sugestao": "Nós todos partimos juntos naquela manhã clara de domingo, felizes"}),
        ("anotar", BASE | {"camada": "repeticoes"}),
        ("anotar", BASE | {"trecho": "não existe"}),
        ("anotar", BASE | {"camada": "semantica", "categoria": "Contradição", "trecho": "Fim", "outra_pagina": 1, "outro_bloco": 0}),
        ("registrar_na_biblia", {"categoria": "personagem", "nome": "Marina", "fatos": ["saiu"], "bloco": 1, "outras_grafias": []}),
        ("registrar_evento", {"quando": "de manhã", "evento": "Partida", "bloco": 1}),
        ("registrar_fonte", {"bloco": 1, "trecho": "Fim", "situacao": "confirmada", "explicacao": "x", "links": []}),
        ("registrar_fonte", {"bloco": 1, "trecho": "Fim", "situacao": "confirmada", "explicacao": "x", "links": ["https://a.com", "javascript:x"]}),
    ])
    ev = pedir_ao_agente(monkeypatch, runner, camadas=["ortografia", "semantica", "fatos", "repeticoes"], pedido="")
    r = runner.resultados
    assert r[0] == "Anotado." and "reescreve" in r[1] and "camadas" in r[2] and r[3].startswith("Erro") and "link" in r[7]
    n = [x for e in ev for x in e.get("notas", [])]
    assert [(x["tipo"], x["trecho"], x["novo"]) for x in n] == [("texto", "A gente fomos", "A gente foi"), ("nota", "Fim", None)]
    assert n[1]["outros"] == [{"pagina": 1, "bloco": 0, "inicio": 0, "trecho": "Marina saiu."}]
    assert [x["categoria"] for e in ev for x in e.get("biblia", [])] == ["personagem", "evento"]
    assert [x["links"] for e in ev for x in e.get("fontes", [])] == [["https://a.com"]]
    # Em revisão, a IA nem recebe ferramenta de escrever.
    nomes = {t["name"] if isinstance(t, dict) else t.name for t in runner.pedido["tools"]}
    assert nomes == {"ler_pagina", "buscar", "anotar", "registrar_na_biblia", "registrar_evento", "registrar_fonte", "web_search", "web_fetch"}
    assert "repeticoes" not in runner.pedido["system"]


def test_revisao_por_partes_e_contexto(monkeypatch):
    runner = RunnerFalso([])
    pedir_ao_agente(monkeypatch, runner, camadas=["consistencia"], de=1, ate=2, biblia="Marina: 34 anos", ignoradas=["muleta"],
                    dicionario=["oxente"], norma="apa")
    texto = runner.pedido["messages"][-1]["content"]
    assert "[1] (texto) A gente" in texto and "[0] (titulo)" not in texto
    assert all(x in texto for x in ("Marina: 34 anos", "muleta", "oxente"))
    assert not any(isinstance(t, dict) for t in runner.pedido["tools"])


def test_limite_de_gasto_e_chave(monkeypatch):
    c = TestClient(app, base_url="http://127.0.0.1")
    assert c.get("/api/estado").json()["gasto"]["total"] == 0
    c.post("/api/ajustes/gasto", json={"limite": 0.0001})
    runner = RunnerFalso([("buscar", {"texto": "a"})])
    assert "limite de gasto" in pedir_ao_agente(monkeypatch, runner)[-1]["erro"]
    assert runner.resultados == []  # parou antes de continuar gastando
    monkeypatch.setattr("releia.revisao.ia.criar_cliente", None)
    assert ajustes.gasto()["total"] == pytest.approx(0.00015)

    assert c.post("/api/ajustes/chave", json={"chave": "errada"}).status_code == 422
    r = c.post("/api/ajustes/chave", json={"chave": " sk-ant-abc "})
    assert r.json()["ia"] is True and "sk-ant" not in r.text
    if os.name == "posix":
        assert (dados.pasta() / "ia.json").stat().st_mode & 0o077 == 0
    c.post("/api/ajustes/chave", json={"chave": ""})
    assert not (dados.pasta() / "ia.json").exists()


def test_toda_camada_tem_o_necessario():
    for c in CAMADAS.values():
        assert re.fullmatch("[a-z]+", c.id) and c.nome and c.descricao and (c.regras or c.ia)
