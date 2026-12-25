# Releia

Editor visual de ebooks com revisão em camadas. Conserta o arquivo, aponta problemas no texto e exporta EPUB, PDF e Word.

**O texto é do autor.** Nem as regras nem a IA mudam o livro por conta própria. Tudo vira sugestão, mostrada na página: riscado é o que sairia, verde é o que entraria. Cada uma pode ser aceita, ignorada ou ignorada no livro todo.

## Abrir

**Com Python 3.10 ou mais novo:**

```bash
python3 -m venv .venv
source .venv/bin/activate      # no Windows: .venv\Scripts\activate
pip install -e .
releia
```

O navegador abre em http://127.0.0.1:8000. Tem um livro de exemplo na tela inicial.

**No Windows, sem instalar Python:** na aba [Actions](https://github.com/lmegalhas/Releia/actions), abra a última execução que passou e baixe `Releia-Windows`, no fim da página (precisa estar logado no GitHub). É um programa de dois cliques que liga o Releia e abre o navegador. Ele não tem assinatura digital, então o Windows pode mostrar um aviso.

## O que faz

- **Editor:** escreve direto na página, com estilos, listas, links, imagens, capítulos, ficha do livro, busca e desfazer. Abre EPUB, Word (.docx), .txt e .md.
- **Conserto do arquivo:** sumário, links internos, código inválido, lista de arquivos e metadados. Recusa ebooks com DRM.
- **Revisão em camadas,** juntas ou separadas: ortografia e gramática, sintaxe, semântica, fontes e fatos (ABNT, APA, Chicago, MLA ou Vancouver), consistência, repetições e vícios.
- **Chat:** você pede uma mudança, a IA propõe e você decide.
- **Bíblia do livro:** personagens, lugares, termos, siglas, datas, linha do tempo e fontes, mais o dicionário do autor.
- **Versões:** uma antes e outra depois de cada rodada de sugestões aceitas. O manuscrito original nunca é alterado nem apagado.
- **Publicar:** relatório de qualidade e exportação limpa em EPUB, PDF diagramado e Word. O arquivo `.releia` leva o projeto inteiro para outro computador.
- **Google Drive:** abre e salva, com senha e limites.

## O que funciona sem IA

Editor, conserto, exportação, versões, Drive e a revisão por regras. As regras pegam erros comuns e padrões; não entendem o texto.

Para a IA ler o livro e conversar, abra **Ajustes** e cole uma chave de https://platform.claude.com/settings/keys. O uso é cobrado na sua conta da API. O modelo padrão é o Claude Haiku 5.5, o mais barato. O gasto aparece na tela, e dá para pôr um limite por mês, contado por uma estimativa deste computador.

A IA erra. A conferência de fatos mostra os links que ela usou: confira antes de aceitar.

## Google Drive

Na primeira vez, o Releia pede para você criar uma senha e mostra o passo a passo do cadastro gratuito no Google Cloud (um "ID do cliente OAuth" do tipo "App para computador").

- O Releia só enxerga os arquivos que você escolher na janela do Google e os que ele mesmo criar (permissão `drive.file`).
- O acesso guardado é criptografado com a sua senha. Ninguém recupera uma senha esquecida: o jeito é apagar o acesso e ligar de novo.
- Tranca sozinho depois de 15 minutos sem uso. Cinco senhas erradas travam por 1 minuto, e o tempo dobra a cada novo erro, até 1 hora.
- Os limites de arquivos por dia e de tamanho são seus, e só mudam com a senha.

## Privacidade

- O Releia roda no seu computador. Os livros ficam guardados no navegador: limpar os dados dele apaga a estante. Baixe o projeto em Publicar para ter uma cópia.
- A chave da IA e o acesso ao Drive ficam na pasta `.releia` do seu usuário. A chave da IA fica sem criptografia: quem usa a sua conta do computador consegue ler.
- Só saem do computador os trechos que a IA lê, as buscas de fontes que ela faz e o que você salva no Drive.
- Não tem login de usuários. Não coloque na internet.

## Para programar

```bash
pip install -e ".[dev]"
pytest
```

Os testes com o EPUBCheck, o validador oficial, precisam de Java e são pulados sem ele.

| Pasta | O que tem |
|---|---|
| `releia/revisao/` | uma camada por arquivo, cada uma com as regras e as instruções para a IA |
| `releia/exportar/` | PDF e Word |
| `releia/drive/` | cofre da senha, limites e conversa com o Google |
| `releia/rotas/` | endereços que a tela chama |
| `releia/web/` | a tela, em módulos JavaScript, sem etapa de build |
| `empacotar/` | programa de dois cliques (`pip install -e ".[exe]"` e `pyinstaller empacotar/releia.spec`) |

Uma camada nova é um arquivo em `releia/revisao/` e uma linha na lista de `releia/revisao/__init__.py`; ela aparece sozinha na tela.

Variáveis opcionais: `RELEIA_DADOS` (pasta dos ajustes), `RELEIA_MODELO` (modelo da IA) e `ANTHROPIC_API_KEY`.
