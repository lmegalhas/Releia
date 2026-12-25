"""Claude, pela biblioteca oficial da Anthropic."""

import os
from pathlib import Path

import anthropic

from .base import MAX_RODADAS, ErroAgente, Rodada

NOME, VARIAVEL, PREFIXOS = "Claude", "ANTHROPIC_API_KEY", ("sk-ant-",)
MODELOS = {"claude-haiku-5-5": "Haiku 5.5, econômico", "claude-sonnet-5-6": "Sonnet 5.6, caprichado"}
# Dólares por milhão de tokens (entrada, saída). O Haiku custa 5x mais acima de 100 mil tokens.
PRECOS = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-6": (2.00, 10.00)}
PRECO_BUSCA = 0.01  # dólares por busca na internet
PESQUISA = [{"type": "web_search_20260318", "name": "web_search", "max_uses": 10},
            {"type": "web_fetch_20260318", "name": "web_fetch", "max_uses": 10, "max_content_tokens": 20000}]


def criar_cliente():
    return anthropic.Anthropic()


def ligado() -> bool:
    return bool(os.getenv(VARIAVEL) or os.getenv("ANTHROPIC_AUTH_TOKEN") or (Path.home() / ".config/anthropic").is_dir())


def conferir_chave(chave):
    """Uma chave errada aparece no primeiro uso."""


def custo(modelo, uso):
    if modelo not in PRECOS:
        return None
    entrada, saida = PRECOS[modelo]
    lidos = getattr(uso, "cache_read_input_tokens", None) or 0
    gravados = getattr(uso, "cache_creation_input_tokens", None) or 0
    if modelo == "claude-haiku-5-5" and uso.input_tokens + lidos + gravados > 100_000:
        entrada, saida = entrada * 5, saida * 5
    leitura = 0.05 if modelo == "claude-sonnet-5-6" else 0.1
    buscas = getattr(getattr(uso, "server_tool_use", None), "web_search_requests", None) or 0
    return (uso.input_tokens * entrada + gravados * entrada * 1.25
            + lidos * entrada * leitura + uso.output_tokens * saida) / 1e6 + buscas * PRECO_BUSCA


def rodar(modelo, sistema, ferramentas, mensagens, pesquisar):
    extras = {}
    if modelo.startswith("claude-sonnet-5-6"):
        # Se o filtro de segurança recusar um trecho por engano, outro modelo assume.
        extras = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
    try:
        for m in criar_cliente().beta.messages.tool_runner(
            model=modelo,
            max_tokens=16000,
            max_iterations=MAX_RODADAS,
            thinking={"type": "adaptive"},
            output_config={"effort": "medium"},
            cache_control={"type": "ephemeral"},
            system=sistema,
            tools=ferramentas + (PESQUISA if pesquisar else []),
            messages=mensagens,
            **extras,
        ):
            yield Rodada(
                chamadas=[(b.name, b.input if isinstance(b.input, dict) else {}) for b in m.content
                          if b.type in ("tool_use", "server_tool_use") and b.name != "code_execution"],
                texto="\n".join(b.text for b in m.content if b.type == "text"),
                custo=custo(modelo, m.usage),
                fim="recusado" if m.stop_reason == "refusal"
                else "cortado" if m.stop_reason in ("max_tokens", "tool_use", "pause_turn") else "pronto")
    except anthropic.RateLimitError as e:
        raise ErroAgente("A IA está recebendo pedidos demais. Espere um minuto e tente de novo.") from e
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as e:
        raise ErroAgente("A chave da IA foi recusada. Confira em Ajustes.") from e
    except anthropic.APIConnectionError as e:
        raise ErroAgente("Não consegui falar com a IA. Confira sua internet.") from e
    except anthropic.APIStatusError as e:
        if "credit balance" in str(e.message):
            raise ErroAgente("Acabou o crédito da sua conta da API.") from e
        if "web search" in str(e.message).lower():
            raise ErroAgente("A busca na internet está desligada na sua conta da API. Ligue no Console da Anthropic "
                             "ou desmarque Fontes e fatos.") from e
        raise ErroAgente(f"A IA devolveu um erro ({e.status_code}). Tente de novo.") from e
    except (anthropic.AnthropicError, TypeError) as e:
        # O SDK falha assim quando não acha nenhuma credencial.
        raise ErroAgente("A IA ainda não está ligada. Ponha a chave em Ajustes. A revisão sem IA funciona sem ela.") from e
