import json
import os

import httpx2 as httpx
import pytest
from falsos import GeminiFalso, fala, pedir_ao_agente
from fastapi.testclient import TestClient

from releia import ajustes, dados, provedores
from releia.app import app
from releia.provedores import gemini

LER = {"functionCall": {"id": "a", "name": "ler_pagina", "args": {"pagina": 1}}, "thoughtSignature": "s1"}
FIM = fala({"text": "Pronto."})


def erro(codigo, status, mensagem="x", **detalhe):
    return codigo, {"error": {"code": codigo, "status": status, "message": mensagem, "details": [detalhe] if detalhe else []}}


def cota(nome, prazo="7s"):
    codigo, corpo = erro(429, "RESOURCE_EXHAUSTED", violations=[{"quotaId": nome}])
    corpo["error"]["details"].append({"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": prazo})
    return codigo, corpo


def test_conversa_com_o_gemini_volta_inteira(monkeypatch):
    partes = [{"text": "vou ler", "thought": True, "thoughtSignature": "s0"}, LER,
              {"functionCall": {"id": "b", "name": "buscar", "args": {"texto": "Marina"}}},
              {"functionCall": {"id": "c", "name": "inventada", "args": {}}},
              {"functionCall": {"id": "d", "name": "ler_pagina", "args": {"pagina": "nenhuma"}}}]
    falso = GeminiFalso(respostas=[fala(*partes), FIM])
    ev = pedir_ao_agente(monkeypatch, falso, historico=[{"papel": "user", "texto": "Oi"}, {"papel": "assistant", "texto": "Olá"}])
    um, dois = falso.pedidos
    assert falso.url.endswith("/models/gemini-3.5-flash-lite:generateContent")
    assert [c["role"] for c in um["contents"]] == ["user", "model", "user"]
    esquema = next(f for f in um["tools"][0]["functionDeclarations"] if f["name"] == "ler_pagina")["parametersJsonSchema"]
    assert esquema["properties"]["pagina"]["type"] == "integer" and "toolConfig" not in um
    # A resposta dele volta sem mexer em nada, e os resultados vão juntos, na mesma ordem.
    assert dois["contents"][3] == {"role": "model", "parts": partes}
    r = [p["functionResponse"] for p in dois["contents"][4]["parts"]]
    assert [(x["id"], x["name"], *x["response"]) for x in r] == [
        ("a", "ler_pagina", "result"), ("b", "buscar", "result"), ("c", "inventada", "error"), ("d", "ler_pagina", "error")]
    assert ev[-1] == {"resposta": "Pronto.", "completo": True}


def test_pesquisa_do_gemini(monkeypatch):
    busca = {"toolCall": {"id": "p", "toolType": "GOOGLE_SEARCH_WEB", "args": {"queries": ["farol 1900", "farol torto"]}}}
    falso = GeminiFalso(respostas=[fala(busca, LER), FIM])
    ev = pedir_ao_agente(monkeypatch, falso, camadas=["fatos"], pedido="")
    assert falso.pedidos[0]["tools"][1:] == [{"googleSearch": {}}, {"urlContext": {}}]
    assert falso.pedidos[0]["toolConfig"] == {"includeServerSideToolInvocations": True}
    assert "Pesquisando “farol 1900” na internet" in [e.get("passo") for e in ev]
    assert ev[0]["custo"] == pytest.approx(0.00055 + 2 * gemini.PRECO_BUSCA)


def test_limite_por_minuto_espera_e_continua(monkeypatch):
    falso = GeminiFalso(respostas=[cota("GenerateRequestsPerMinutePerProjectPerModel-FreeTier"), erro(503, "UNAVAILABLE"), FIM])
    ev = pedir_ao_agente(monkeypatch, falso)
    assert "Continuo em 8 segundos" in ev[0]["passo"] and ev[-1]["completo"]
    assert falso.esperas == [8, 4] and falso.pedidos[0] == falso.pedidos[2]


@pytest.mark.parametrize("resposta, trecho", [
    (cota("GenerateRequestsPerDayPerProjectPerModel-FreeTier"), "cota de hoje"),
    (cota("GenerateRequestsPerMinutePerProjectPerModel-FreeTier", "900s"), "pedidos demais"),
    (erro(400, "INVALID_ARGUMENT", "API key not valid.", reason="API_KEY_INVALID"), "recusou a chave"),
    (erro(401, "UNAUTHENTICATED"), "recusou a chave"),
    (erro(400, "FAILED_PRECONDITION"), "plano grátis"),
    (erro(400, "INVALID_ARGUMENT"), "erro (400)"),
    (erro(404, "NOT_FOUND"), "Escolha outro"),
    ((400, ["estranho"]), "erro (400)"),
    ({"promptFeedback": {"blockReason": "SAFETY"}}, "se recusou"),
])
def test_falhas_do_gemini_viram_recado(monkeypatch, resposta, trecho):
    falso = GeminiFalso(respostas=[resposta])
    assert trecho in pedir_ao_agente(monkeypatch, falso)[-1]["erro"] and falso.esperas == []


def test_busca_fora_do_plano_explica(monkeypatch):
    for resposta in (erro(400, "INVALID_ARGUMENT"), cota("SearchRequestsPerDay-FreeTier")):
        ev = pedir_ao_agente(monkeypatch, GeminiFalso(respostas=[resposta]), camadas=["fatos"], pedido="")
        assert "Fontes e fatos" in ev[-1]["erro"]


def test_gemini_cortado_tropeca_e_guarda_o_que_achou(monkeypatch):
    ev = pedir_ao_agente(monkeypatch, GeminiFalso(respostas=[fala(LER, motivo="MAX_TOKENS")]))
    assert ev[-1]["completo"] is False
    ev = pedir_ao_agente(monkeypatch, GeminiFalso(respostas=[fala(motivo="MALFORMED_FUNCTION_CALL"), FIM]))
    assert ev[-1]["completo"] and sum("custo" in e for e in ev) == 2
    anotar = {"functionCall": {"id": "a", "name": "trocar_trecho", "args": {
        "pagina": 0, "bloco": 1, "trecho": "fomos", "novo": "foi", "motivo": "x"}}}
    ev = pedir_ao_agente(monkeypatch, GeminiFalso(respostas=[fala(anotar), erro(401, "UNAUTHENTICATED")]))
    assert ev[-2]["notas"][0]["novo"] == "foi" and "erro" in ev[-1]

    def sem_rede(*_, **__):
        raise httpx.ConnectError("sem rede")
    falso = GeminiFalso()
    falso.post = sem_rede
    assert "internet" in pedir_ao_agente(monkeypatch, falso)[-1]["erro"]


def test_chaves_dos_dois_provedores(monkeypatch):
    c = TestClient(app, base_url="http://127.0.0.1")
    respostas = {"AQ.boa": httpx.Response(200, json={}), "AIzaRuim": httpx.Response(400, json=erro(
        400, "INVALID_ARGUMENT", "API key not valid.")[1])}

    def conferir(url, headers, timeout):
        return respostas[headers["x-goog-api-key"]]
    monkeypatch.setattr(gemini.httpx, "get", conferir)
    guardar = lambda chave, **k: c.post("/api/ajustes/chave", json={"chave": chave, **k})
    assert c.get("/api/estado").json()["ia"] is False
    for ruim in ("errada", "AQ.com espaço", "AIzaRuim", ""):
        assert guardar(ruim).status_code == 422
    assert not (dados.pasta() / "ia.json").exists()

    e = guardar(" AQ.boa ").json()
    assert e["ia"] and e["provedores"] == {"gemini": True, "claude": False} and "AQ.boa" not in json.dumps(e)
    assert [m["id"] for m in e["modelos"]] == list(gemini.MODELOS)
    e = guardar("sk-ant-abc").json()
    assert {m["provedor"] for m in e["modelos"]} == {"gemini", "claude"} and provedores.modelo_padrao() == "gemini-3.5-flash-lite"
    if os.name == "posix":
        assert (dados.pasta() / "ia.json").stat().st_mode & 0o077 == 0
    e = guardar("", provedor="gemini").json()
    assert e["provedores"] == {"gemini": False, "claude": True} and provedores.modelo_padrao() == "claude-haiku-5-5"
    # Pedido com modelo de um provedor desligado, como uma preferência antiga.
    pedido = {"paginas": [], "titulo": "", "pedido": "oi", "modelo": "gemini-helium"}
    assert c.post("/api/agente", json=pedido).status_code == 422
    guardar("", provedor="claude")
    assert not (dados.pasta() / "ia.json").exists() and "ANTHROPIC_API_KEY" not in os.environ


def test_chave_guardada_antes_do_gemini_continua_valendo(monkeypatch):
    dados.gravar("ia.json", {"chave": "sk-ant-velha"})
    ajustes.ligar_chaves()
    assert os.environ["ANTHROPIC_API_KEY"] == "sk-ant-velha" and "GEMINI_API_KEY" not in os.environ
    monkeypatch.setattr(gemini, "conferir_chave", lambda _: None)
    ajustes.guardar_chave("gemini", "AIza1")
    assert dados.ler("ia.json") == {"claude": "sk-ant-velha", "gemini": "AIza1"}


def test_modelo_escolhido_pelo_ambiente(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "AQ.x")
    monkeypatch.setenv("RELEIA_MODELO", "gemini-helium")
    assert provedores.modelo_padrao() == "gemini-helium" and len(provedores.modelos()) == 2
    monkeypatch.setenv("RELEIA_MODELO", "gemini-novo")
    assert provedores.modelos()[0] == {"id": "gemini-novo", "nome": "gemini-novo", "provedor": "gemini", "marca": "Gemini"}
    falso = GeminiFalso()
    ev = pedir_ao_agente(monkeypatch, falso)
    assert "gemini-novo" in falso.url and not any("custo" in e for e in ev)  # preço desconhecido não vira chute
