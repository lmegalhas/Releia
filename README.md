# Releia

Programa de computador para revisar e consertar ebooks. Abre em janela própria, sem navegador, e guarda os livros em pastas no seu disco. Conserta o arquivo, aponta problemas no texto e exporta EPUB, PDF e Word.

**O texto é do autor.** Nem as regras nem a IA mudam o livro por conta própria. Tudo vira sugestão, mostrada na página: riscado é o que sairia, verde é o que entraria. Cada uma pode ser aceita, ignorada ou ignorada no livro todo.

## Instalar

**No Windows 10 ou 11, de 64 bits:** baixe o [Releia-Instalador.exe](https://github.com/lmegalhas/Releia/releases/latest/download/Releia-Instalador.exe) e rode. As versões ficam em [Releases](https://github.com/lmegalhas/Releia/releases). Ele não pede senha de administrador e cria os atalhos. O programa não tem assinatura digital, então o Windows pode mostrar um aviso.

**Com Python 3.10 ou mais novo:**

```bash
python3 -m venv .venv
source .venv/bin/activate      # no Windows: .venv\Scripts\activate
pip install -e .
releia
```

No Linux, instale com `pip install -e ".[linux]"`: a janela precisa do Qt. Tem um livro de exemplo na tela inicial.

## O que faz

- **Editor:** escreve direto na página, com estilos, listas, links, imagens, capítulos, ficha do livro, busca e desfazer. Abre EPUB, Word (.docx), .txt e .md.
- **Conserto do arquivo:** sumário, links internos, código inválido, lista de arquivos e metadados. Recusa ebooks com DRM.
- **Revisão em camadas,** juntas ou separadas: ortografia e gramática, sintaxe, semântica, fontes e fatos (ABNT, APA, Chicago, MLA ou Vancouver), consistência, repetições e vícios.
- **Chat:** você pede uma mudança, a IA propõe e você decide.
- **Tela no estilo de um editor de documentos:** menus e barra de ferramentas em cima, capítulos à esquerda, a página no meio e as sugestões como cartões na margem.
- **Bíblia do livro:** personagens, lugares, termos, siglas, datas, linha do tempo e fontes, mais o dicionário do autor.
- **Versões:** uma antes e outra depois de cada rodada de sugestões aceitas. O manuscrito original nunca é alterado nem apagado.
- **Publicar:** relatório de qualidade e exportação limpa em EPUB, PDF diagramado e Word. O arquivo `.releia` leva o projeto inteiro para outro computador.
- **Google Drive:** abre e salva, com senha e limites.

## Onde ficam os livros

Na pasta `Releia` do seu usuário (no Windows, `C:\Users\você\Releia`), uma pasta para cada livro:

| Arquivo | O que é |
|---|---|
| `original.epub` | o arquivo de que o livro partiu. Nunca é alterado |
| `fonte.docx`, `fonte.txt`… | o Word ou o texto importado, quando houve um |
| `edicao.json` | tudo o que foi feito: edições, notas, versões, bíblia e chat |
| `ficha.json` | título, data e capa, para a lista da tela inicial |

O Releia salva sozinho enquanto você escreve e antes de fechar. Dá para copiar, renomear ou guardar essas pastas em outro lugar. Apagar um livro na tela manda a pasta para a Lixeira. Desinstalar o programa não apaga os livros.

## O que funciona sem IA

Editor, conserto, exportação, versões, Drive e a revisão por regras. As regras pegam erros comuns e padrões; não entendem o texto.

## Ligar a IA

O Releia usa o **Gemini**, do Google, que tem plano grátis:

1. Abra o [Google AI Studio](https://aistudio.google.com/app/apikey) e entre com a sua conta Google.
2. Crie uma chave de API e copie.
3. No Releia, abra **Ajustes** e cole.

| Modelo | Para quê | Plano grátis | Plano pago, por milhão de tokens |
|---|---|---|---|
| Gemini 3.5 Flash-Lite (padrão) | o mais barato | sim | US$ 0,30 lidos e US$ 2,50 escritos |
| Gemini Helium | leitura mais caprichada | sim | US$ 1,50 lidos e US$ 7,50 escritos |

Preços de dezembro de 2026; confira na [página do Google](https://ai.google.dev/gemini-api/docs/pricing).

- **Livro ainda não publicado:** no plano grátis, o Google pode usar o texto enviado para melhorar os produtos dele, e pessoas podem ler ([termos](https://ai.google.dev/gemini-api/terms)). Para isso não acontecer, ative a cobrança no AI Studio.
- O plano grátis tem limite de pedidos por minuto e por dia. No limite por minuto, o Releia espera e continua sozinho. No do dia, ele para, e o que já foi anotado fica.
- A camada "Fontes e fatos" pesquisa na internet, e isso só existe no plano pago.
- O gasto aparece na tela pelo preço do plano pago, e dá para pôr um limite por mês. É uma estimativa deste computador.

Quem preferir o Claude cola uma chave de https://platform.claude.com/settings/keys no mesmo lugar. Ele não tem plano grátis.

A IA erra. A conferência de fatos mostra os links que ela usou: confira antes de aceitar.

## Google Drive

Na primeira vez, o Releia pede para você criar uma senha e mostra o passo a passo do cadastro gratuito no Google Cloud (um "ID do cliente OAuth" do tipo "App para computador").

- O Releia só enxerga os arquivos que você escolher na janela do Google e os que ele mesmo criar (permissão `drive.file`).
- O acesso guardado é criptografado com a sua senha. Ninguém recupera uma senha esquecida: o jeito é apagar o acesso e ligar de novo.
- Tranca sozinho depois de 15 minutos sem uso. Cinco senhas erradas travam por 1 minuto, e o tempo dobra a cada novo erro, até 1 hora.
- Os limites de arquivos por dia e de tamanho são seus, e só mudam com a senha.

## Privacidade

- A janela conversa com a parte interna por um endereço do próprio computador, com uma chave que muda cada vez que o programa abre. Navegador, sites e outros aparelhos da rede não entram.
- As chaves da IA e o acesso ao Drive ficam na pasta `.releia` do seu usuário. As chaves da IA ficam sem criptografia: quem usa a sua conta do computador consegue ler.
- Só saem do computador os trechos que a IA lê (para o Google ou para a Anthropic, conforme o modelo), as buscas de fontes que ela faz e o que você salva no Drive.

## Para programar

```bash
pip install -e ".[dev]"
pytest
```

Os testes com o EPUBCheck, o validador oficial, precisam de Java e são pulados sem ele.

| Pasta | O que tem |
|---|---|
| `releia/revisao/` | uma camada por arquivo, cada uma com as regras e as instruções para a IA |
| `releia/provedores/` | conversa com o Gemini e com o Claude, um arquivo para cada |
| `releia/exportar/` | PDF e Word |
| `releia/drive/` | cofre da senha, limites e conversa com o Google |
| `releia/rotas/` | endereços que a tela chama |
| `releia/web/` | a tela, em módulos JavaScript, sem etapa de build. Os ícones ficam em `icones.svg` |
| `releia/janela.py`, `releia/computador.py` | a janela e o que ela pede ao sistema: salvar, abrir pastas, fechar |
| `releia/biblioteca.py` | os livros no disco |
| `empacotar/` | programa e instalador do Windows, e o teste que usa o programa instalado |

Uma camada nova é um arquivo em `releia/revisao/` e uma linha na lista de `releia/revisao/__init__.py`; ela aparece sozinha na tela.

Para publicar uma versão, mude o número em `pyproject.toml`, escreva o trecho dela em `NOVIDADES.md` e envie para o `main`. Se os testes passarem, o instalador aparece sozinho em Releases.

Variáveis opcionais: `RELEIA_LIVROS` (pasta dos livros), `RELEIA_DADOS` (pasta dos ajustes), `RELEIA_MODELO` (modelo da IA), `GEMINI_API_KEY` e `ANTHROPIC_API_KEY`. Elas também podem ficar num arquivo `.env` na pasta de onde você abre o Releia.
