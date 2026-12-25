# Releia

Editor visual de ebooks com um revisor de IA: abre o EPUB, conserta a estrutura e deixa você editar as páginas.

## O que já faz

- Conserta sumário ausente, links internos quebrados, código inválido, lista de arquivos e metadados.
- Aponta imagens e links sem conserto seguro e parágrafos que parecem cortados (pode uni-los, se você pedir).
- Mantém idênticos os arquivos internos que não precisaram de conserto.
- Mostra o livro numa estante, capítulo por capítulo, com os problemas marcados no texto.
- Edita o texto direto na página, com desfazer, sem perder itálicos e links. Também edita título, autoria e idioma.
- Tem um revisor de IA que lê o livro e sugere trocas, cada uma com o motivo. Nada muda sem você aceitar.
- Recusa ebooks com DRM.

Sem um EPUB à mão? A tela inicial tem um livro de exemplo.

## Como rodar

Precisa de Python 3.10 ou mais novo.

```bash
python3 -m venv .venv
source .venv/bin/activate      # no Windows: .venv\Scripts\activate
pip install -e ".[dev]"
uvicorn releia.app:app --reload
```

Abra http://localhost:8000.

## Como ligar a IA

Só o revisor de IA precisa disso; o resto funciona sem chave. Crie uma chave em https://platform.claude.com e, no mesmo terminal, antes do `uvicorn`:

```bash
export ANTHROPIC_API_KEY="sua-chave"      # no Windows (PowerShell): $env:ANTHROPIC_API_KEY="sua-chave"
```

Nunca coloque a chave em arquivos do repositório. O modelo padrão é o Claude Haiku 5.5, o mais barato. Para usar outro, defina `RELEIA_MODELO`, por exemplo `claude-sonnet-5-6`.

Ao usar o revisor, a página aberta e os trechos que ele consultar são enviados para a API do Claude. O Releia não tem login: rode só no seu computador, sem expor na internet.

## Testes

`pytest`. Os que usam o EPUBCheck, validador oficial, precisam de Java e são pulados sem ele.

## Próximos passos

1. Testar o revisor com livros reais e ajustar as instruções dele.
2. Dividir, apagar e criar parágrafos no editor; trocar imagens e capa.
