"""Gemini, direto pela API REST do Google (generateContent)."""

import os
import re
import time

import httpx2 as httpx

from .base import MAX_RODADAS, ErroAgente, Rodada

NOME, VARIAVEL, PREFIXOS = "Gemini", "GEMINI_API_KEY", ("AQ.", "AIza")
MODELOS = {"gemini-3.5-flash-lite": "3.5 Flash-Lite, econômico", "gemini-helium": "Helium, caprichado"}
# Dólares por milhão de tokens (entrada, entrada em cache, saída com o raciocínio), no plano pago.
PRECOS = {"gemini-3.5-flash-lite": (0.30, 0.03, 2.50), "gemini-helium": (1.50, 0.075, 7.50)}
PRECO_BUSCA = 0.014  # dólares por busca; o Google dá 5 mil por mês, que não são descontadas aqui
API = "https://generativelanguage.googleapis.com/v1beta"
MAX_ESPERA = 65  # segundos; acima disso não é o limite por minuto

RECUSAS = {"SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "RECITATION", "LANGUAGE"}
TROPECOS = {"MALFORMED_FUNCTION_CALL", "UNEXPECTED_TOOL_CALL", "MALFORMED_RESPONSE"}  # vale pedir de novo
CHAVE_RECUSADA = "O Google recusou a chave do Gemini. Confira em Ajustes se ela foi copiada inteira."
esperar = time.sleep


def ligado() -> bool:
    return bool(os.getenv(VARIAVEL))


def conferir_chave(chave):
    """Pergunta ao Google. Sem internet, ou se ele estiver fora do ar, a chave passa."""
    try:
        r = httpx.get(f"{API}/models/{next(iter(MODELOS))}", headers={"x-goog-api-key": chave}, timeout=15)
    except httpx.HTTPError:
        return
    if r.status_code in (400, 401, 402, 403):
        raise ErroAgente(_falha(r, False)[1])


def custo(modelo, uso, buscas=0):
    if modelo not in PRECOS:
        return None
    entrada, cache, saida = PRECOS[modelo]
    n = lambda nome: uso.get(nome) or 0
    lidos = n("cachedContentTokenCount")
    return ((n("promptTokenCount") - lidos + n("toolUsePromptTokenCount")) * entrada + lidos * cache
            + (n("candidatesTokenCount") + n("thoughtsTokenCount")) * saida) / 1e6 + buscas * PRECO_BUSCA


def _falha(r, pesquisar):
    """(segundos para tentar de novo ou None, mensagem para a pessoa)."""
    try:
        e = r.json()["error"]
        e = e if isinstance(e, dict) else {}
    except (ValueError, KeyError, TypeError):
        e = {}
    detalhes = [d for d in e.get("details") or [] if isinstance(d, dict)]
    mensagem = str(e.get("message") or "")
    if r.status_code == 429:
        cotas = " ".join(str(v.get("quotaId")) for d in detalhes for v in d.get("violations") or [] if isinstance(v, dict))
        if "PerDay" in cotas:
            if pesquisar:
                return None, ("Acabou a cota de hoje do Gemini, ou o seu plano não inclui busca na internet. "
                              "Desmarque Fontes e fatos ou tente amanhã.")
            return None, "Acabou a cota de hoje do Gemini para este modelo. Ela volta amanhã. Você também pode trocar de modelo no chat."
        prazo = next((m for d in detalhes if (m := re.fullmatch(r"([\d.]+)s", str(d.get("retryDelay") or "")))), None)
        return (float(prazo[1]) + 1 if prazo else 20), "O Gemini está recebendo pedidos demais. Espere um pouco e tente de novo."
    if r.status_code >= 500:
        return 4, "O Gemini está sobrecarregado agora. Tente de novo daqui a pouco."
    if r.status_code in (401, 403) or "API_KEY_INVALID" in str(detalhes) or "api key" in mensagem.lower():
        return None, CHAVE_RECUSADA
    if r.status_code == 402:
        return None, "Acabou o crédito da sua conta do Gemini."
    if e.get("status") == "FAILED_PRECONDITION":
        return None, "O plano grátis do Gemini não está disponível para esta conta ou país. Ative a cobrança no Google AI Studio."
    if r.status_code == 404:
        return None, "Este modelo do Gemini não está mais disponível. Escolha outro no chat."
    if pesquisar:
        return None, ("O Gemini não aceitou o pedido com busca na internet, que só existe no plano pago. "
                      "Confira o plano em Ajustes ou desmarque Fontes e fatos.")
    return None, f"O Gemini devolveu um erro ({r.status_code}). Tente de novo."


def _pedir(modelo, corpo, pesquisar):
    """Gerador: entrega recados de espera e devolve o JSON da resposta."""
    for tentativa in range(5):
        try:
            r = httpx.post(f"{API}/models/{modelo}:generateContent", json=corpo, headers={"x-goog-api-key": os.getenv(VARIAVEL, "")}, timeout=300)
        except httpx.HTTPError as e:
            raise ErroAgente("Não consegui falar com o Gemini. Confira sua internet.") from e
        if r.status_code == 200:
            return r.json()
        prazo, mensagem = _falha(r, pesquisar)
        if prazo is None or prazo > MAX_ESPERA or tentativa == 4 or (r.status_code >= 500 and tentativa == 2):
            raise ErroAgente(mensagem)
        if r.status_code == 429:
            yield Rodada(recado=f"Limite por minuto do Gemini. Continuo em {round(prazo)} segundos")
        esperar(prazo)


def _pesquisas(partes, candidato):
    """O que ele procurou na internet. A lista vem nas partes ou, conforme o modelo, só no resumo das fontes."""
    nas_partes = [q for p in partes if (c := p.get("toolCall")) and c.get("toolType") == "GOOGLE_SEARCH_WEB"
                  for q in (c.get("args") or {}).get("queries") or []]
    return nas_partes or (candidato.get("groundingMetadata") or {}).get("webSearchQueries") or []


def _executar(ferramentas, chamada):
    nome, dados = chamada.get("name"), chamada.get("args") or {}
    if nome not in ferramentas:
        saida = "Erro: essa ferramenta não existe."
    else:
        try:
            saida = ferramentas[nome].call(dados)
        except ValueError as e:
            saida = f"Erro: {e}"
    resposta = {"name": nome, "response": {"error" if saida.startswith("Erro") else "result": saida}}
    return {"functionResponse": resposta | ({"id": chamada["id"]} if chamada.get("id") else {})}


def rodar(modelo, sistema, ferramentas, mensagens, pesquisar):
    por_nome = {f.name: f for f in ferramentas}
    declaracoes = [{"name": d["name"], "description": d["description"], "parametersJsonSchema": d["input_schema"]}
                   for d in (f.to_dict() for f in ferramentas)]
    conversa = [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]} for m in mensagens]
    corpo = {
        "systemInstruction": {"parts": [{"text": sistema}]}, "contents": conversa, "tools": [{"functionDeclarations": declaracoes}],
        # O limite conta também o raciocínio, por isso a folga.
        "generationConfig": {"maxOutputTokens": 32000, "thinkingConfig": {"thinkingLevel": "MEDIUM"}},
    }
    if pesquisar:
        corpo["tools"] += [{"googleSearch": {}}, {"urlContext": {}}]
        corpo["toolConfig"] = {"includeServerSideToolInvocations": True}
    tropecos = 0
    for _ in range(MAX_RODADAS):
        r = yield from _pedir(modelo, corpo, pesquisar)
        candidato = (r.get("candidates") or [{}])[0]
        conteudo, motivo = candidato.get("content") or {}, candidato.get("finishReason") or ""
        partes = conteudo.get("parts") or []
        pesquisas = _pesquisas(partes, candidato)
        chamadas = [p["functionCall"] for p in partes if p.get("functionCall")]
        gasto = custo(modelo, r.get("usageMetadata") or {}, len(pesquisas))
        if motivo in TROPECOS and tropecos < 2:
            tropecos += 1
            yield Rodada(custo=gasto)
            continue
        recusado = motivo in RECUSAS or not r.get("candidates")
        yield Rodada(
            chamadas=[("web_search", {"query": q}) for q in pesquisas] + [(c.get("name"), c.get("args") or {}) for c in chamadas],
            texto="".join(p["text"] for p in partes if p.get("text") and not p.get("thought")), custo=gasto,
            fim="recusado" if recusado else "" if chamadas and motivo in ("STOP", "") else "pronto" if motivo == "STOP" else "cortado")
        if recusado or not chamadas or motivo not in ("STOP", ""):
            return
        # A resposta volta inteira, na mesma ordem: o Gemini recusa a conversa se faltar uma assinatura do raciocínio.
        conversa += [conteudo, {"role": "user", "parts": [_executar(por_nome, c) for c in chamadas]}]
    yield Rodada(fim="cortado")
