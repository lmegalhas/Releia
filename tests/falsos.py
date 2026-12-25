"""Fazem o papel da IA nos testes: pedem as ferramentas combinadas e respondem."""

import json
from types import SimpleNamespace

import httpx2 as httpx
from fastapi.testclient import TestClient

from releia.app import app
from releia.provedores import claude, gemini


class ClaudeFalso:
    rodada = 0.00015  # custo de cada resposta

    def __init__(self, chamadas, recusa=False):
        self.chamadas, self.recusa, self.resultados = chamadas, recusa, []

    def ligar(self, monkeypatch):
        monkeypatch.setenv("ANTHROPIC_API_KEY", "teste")
        monkeypatch.setattr(claude, "criar_cliente", lambda: SimpleNamespace(
            beta=SimpleNamespace(messages=SimpleNamespace(tool_runner=self.rodar))))

    def rodar(self, **kw):
        self.sistema, self.texto = kw["system"], kw["messages"][-1]["content"]
        self.pesquisa = any(isinstance(t, dict) for t in kw["tools"])
        ferramentas = {f.name: f for f in kw["tools"] if not isinstance(f, dict)}
        self.nomes = set(ferramentas)
        uso = SimpleNamespace(input_tokens=1000, output_tokens=100)
        yield SimpleNamespace(stop_reason="tool_use", usage=uso, content=[
            SimpleNamespace(type="tool_use", name=n, input=a) for n, a in self.chamadas])
        self.resultados = [ferramentas[n].call(args) for n, args in self.chamadas]
        yield SimpleNamespace(stop_reason="refusal" if self.recusa else "end_turn", usage=uso,
                              content=[SimpleNamespace(type="text", text="Pronto.")])


USO = {"promptTokenCount": 1000, "candidatesTokenCount": 60, "thoughtsTokenCount": 40}


def fala(*partes, motivo="STOP", **resto):
    return {"candidates": [{"content": {"role": "model", "parts": list(partes)}, "finishReason": motivo, **resto}], "usageMetadata": USO}


class GeminiFalso:
    """Responde no lugar do Google. `respostas` são JSONs, ou (código, JSON) para erros, na ordem."""

    rodada = 0.00055

    def __init__(self, chamadas=(), recusa=False, respostas=None):
        partes = [{"functionCall": {"id": f"c{i}", "name": n, "args": a}} for i, (n, a) in enumerate(chamadas)]
        if partes:
            partes[0]["thoughtSignature"] = "assinado"  # só a primeira chamada vem assinada
        fim = fala({"text": "pensei", "thought": True}, {"text": "Pronto."}, motivo="SAFETY" if recusa else "STOP")
        self.respostas = respostas or ([fala(*partes)] if partes else []) + [fim]
        self.pedidos, self.esperas = [], []

    def ligar(self, monkeypatch):
        monkeypatch.setenv("GEMINI_API_KEY", "AQ.teste")
        monkeypatch.setattr(gemini.httpx, "post", self.post)
        monkeypatch.setattr(gemini, "esperar", self.esperas.append)

    def post(self, url, json, headers, timeout):
        assert headers["x-goog-api-key"] == "AQ.teste" and "AQ.teste" not in url
        self.url = url
        self.pedidos.append(copiar(json))
        r = self.respostas[len(self.pedidos) - 1]
        codigo, corpo = r if isinstance(r, tuple) else (200, r)
        return httpx.Response(codigo, json=corpo)

    sistema = property(lambda self: self.pedidos[0]["systemInstruction"]["parts"][0]["text"])
    texto = property(lambda self: self.pedidos[0]["contents"][-1]["parts"][0]["text"])
    nomes = property(lambda self: {f["name"] for f in self.pedidos[0]["tools"][0]["functionDeclarations"]})
    pesquisa = property(lambda self: len(self.pedidos[0]["tools"]) > 1)

    @property
    def resultados(self):
        if len(self.pedidos) < 2:
            return []
        return [next(iter(p["functionResponse"]["response"].values())) for p in self.pedidos[1]["contents"][-1]["parts"]]


def copiar(x):
    return json.loads(json.dumps(x))


def pedir_ao_agente(monkeypatch, falso, **extra):
    falso.ligar(monkeypatch)
    r = TestClient(app, base_url="http://127.0.0.1").post("/api/agente", json={
        "pedido": "Revise", "pagina": 0, "titulo": "L", **extra,
        "paginas": [{"titulo": "Um", "blocos": [{"tipo": "titulo", "texto": "Um"}, {"tipo": "texto", "texto": "A gente fomos. Fim fim."}]},
                    {"titulo": "Dois", "blocos": [{"tipo": "texto", "texto": "Marina saiu."}]}]})
    assert r.status_code == 200
    return [json.loads(x) for x in r.text.splitlines()]
