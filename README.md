# Releia

Revisor de ebooks: conserta a estrutura do EPUB e, em breve, revisa o texto com IA.

## O que já faz

- Conserta sumário ausente, links internos quebrados, código inválido, lista de arquivos e metadados.
- Aponta imagens e links sem conserto seguro e parágrafos que parecem cortados (pode uni-los, se você pedir).
- Mantém idênticos os arquivos internos que não precisaram de conserto.
- Recusa ebooks com DRM.

## Como rodar

Precisa de Python 3.10 ou mais novo.

```bash
python3 -m venv .venv
source .venv/bin/activate      # no Windows: .venv\Scripts\activate
pip install -e ".[dev]"
uvicorn releia.app:app --reload
```

Abra http://localhost:8000.

Testes: `pytest`. Os que usam o EPUBCheck, validador oficial, precisam de Java e são pulados sem ele.

## Próximos passos

1. Revisão do texto com IA, capítulo por capítulo, com o motivo de cada sugestão.
2. Tela para comparar, aceitar ou rejeitar cada sugestão.
