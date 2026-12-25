const $ = id => document.getElementById(id);
const suave = () => matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth";

let arquivo;          // o EPUB original, como a pessoa enviou
let livro;            // o que o servidor devolveu, atualizado a cada edição
let operacoes = [];   // tudo o que foi feito no editor, em ordem; o servidor refaz a partir do original
let baixadas = 0;     // quantas operações já estão no último arquivo baixado
let atual = null;     // página aberta; null é a ficha do livro
let sugestoes = [], conversa = [], aba = "notas", ocupado = false;
let sessao = 0;       // muda quando o livro troca, para descartar respostas atrasadas

function criar(tag, classe, texto) {
  const el = document.createElement(tag);
  if (classe) el.className = classe;
  if (texto != null) el.textContent = texto;
  return el;
}

const plural = (n, um, varios) => `${n} ${n === 1 ? um : varios}`;
const daPagina = n => livro.ocorrencias.filter(o => o.pagina === n);
const estado = lista => lista.some(o => !o.corrigido) ? "conferir" : lista.length ? "feito" : "";
const limpar = t => t.replace(/[ \t\r\n\f]+/g, " ").replace(/^ | $/g, "");

function erro(texto) {
  // Na tela inicial o aviso fica sob o livro; no editor, junto da página.
  const alvo = $("resultado").hidden ? "erro" : "aviso";
  $("erro").hidden = $("aviso").hidden = true;
  $(alvo).textContent = texto;
  $(alvo).hidden = !texto;
}

async function pedir(caminho, opcoes) {
  let r;
  try {
    r = await fetch(caminho, opcoes);
  } catch {
    throw new Error("Sem conexão com o servidor do Releia. Confira se ele está rodando.");
  }
  if (!r.ok) {
    const d = await r.json().catch(() => ({}));
    throw new Error(typeof d.detail === "string" ? d.detail : "Algo deu errado no Releia. Tente de novo.");
  }
  return r;
}

function consertar(epub, ops) {
  // Edições seguidas no mesmo parágrafo viram uma só.
  const lista = [], indice = new Map();
  for (const o of ops) {
    if (o.tipo === "unir") indice.clear();
    const chave = o.tipo === "texto" ? `${o.arquivo}\n${o.bloco}` : o.tipo === "ficha" ? o.campo : null;
    const igual = chave && indice.get(chave);
    if (igual) Object.assign(igual, o.tipo === "texto" ? {depois: o.depois} : {valor: o.valor});
    else {
      const {tipo, arquivo, bloco, antes, depois, campo, valor} = o;
      const nova = {tipo, arquivo, bloco, antes, depois, campo, valor};
      lista.push(nova);
      if (chave) indice.set(chave, nova);
    }
  }
  const corpo = new FormData();
  corpo.append("arquivo", epub);
  corpo.append("operacoes", JSON.stringify(lista));
  return pedir("/api/consertar", {method: "POST", body: corpo}).then(r => r.json());
}

function lendo(sim) {
  ocupado = sim;
  $("form").classList.toggle("lendo", sim);
  for (const id of ["arquivo", "exemplo", "unir", "baixar", "desfazer"]) $(id).disabled = sim;
  // Enquanto o servidor refaz o livro, a página não pode mudar por baixo.
  $("resultado").inert = sim;
  $("soltar-titulo").textContent = sim ? "Lendo seu livro…" : "Solte seu ebook aqui";
}

const temPendencia = () => livro && operacoes.length !== baixadas && (operacoes.length || baixadas);
const podeSair = () => !temPendencia() || confirm("Há edições que você ainda não baixou. Sair mesmo assim?");

async function abrir(novo) {
  if (ocupado) return;
  if (livro) {
    if (!podeSair()) return;
    fechar();
  }
  erro("");
  lendo(true);
  try {
    livro = await consertar(novo, []);
    arquivo = novo;
    mostrar();
  } catch (e) {
    erro(e.message);
  } finally {
    lendo(false);
    $("arquivo").value = "";
  }
}

function fechar() {
  sessao++;
  livro = arquivo = null;
  operacoes = [];
  sugestoes = [];
  conversa = [];
  baixadas = 0;
  $("pedido").value = "";
  $("enviar").disabled = false;
  $("resultado").hidden = $("outro").hidden = true;
  $("inicio").hidden = false;
}

function mostrar() {
  $("inicio").hidden = true;
  $("resultado").hidden = $("outro").hidden = false;
  desenharAbertura();
  const primeira = livro.paginas.findIndex((_, n) => estado(daPagina(n)) === "conferir");
  const comNota = livro.paginas.findIndex((_, n) => daPagina(n).length);
  atual = primeira >= 0 ? primeira : comNota >= 0 ? comNota : livro.paginas.length ? 0 : null;
  aba = daPagina(atual).length ? "notas" : "ia";
  desenharEstante();
  escolher(atual);
  scrollTo(0, 0);
  $("titulo").focus({preventScroll: true});
}

function desenharAbertura() {
  $("titulo").textContent = livro.ficha.title;
  $("autor").textContent = livro.ficha.creator;
  if (livro.capa) {
    const img = criar("img");
    img.alt = "Capa do livro";
    img.src = livro.capa;
    $("capa").replaceChildren(img);
  } else {
    $("capa").replaceChildren(criar("span", "", livro.ficha.title));
  }
  const conferir = livro.ocorrencias.filter(o => !o.corrigido).length;
  const feitos = livro.ocorrencias.length - conferir;
  $("resumo").textContent = !livro.ocorrencias.length ? "Este livro está inteiro. Não encontrei nada para consertar."
    : [feitos && plural(feitos, "conserto feito", "consertos feitos"),
       conferir && plural(conferir, "ponto para você conferir", "pontos para você conferir")].filter(Boolean).join(" e ") + ".";
  const cortados = livro.ocorrencias.filter(o => o.tipo === "paragrafo" && !o.corrigido).length;
  $("unir").hidden = !cortados;
  $("unir").textContent = `Unir ${plural(cortados, "parágrafo cortado", "parágrafos cortados")}`;
}

/* ---------- estante ---------- */

function desenharEstante() {
  const tamanhos = livro.paginas.map(p => p.blocos.reduce((s, b) => s + b.texto.length, 0));
  const maior = Math.max(1, ...tamanhos);
  $("lombadas").replaceChildren(
    lombada(null, "Ficha do livro", 86),
    ...livro.paginas.map((p, n) => lombada(n, p.titulo, 64 + 22 * Math.sqrt(tamanhos[n] / maior))));
}

function lombada(n, titulo, altura) {
  const situacao = estado(daPagina(n));
  const b = criar("button", "lombada " + situacao);
  b.type = "button";
  b.title = titulo;
  b.dataset.n = n;
  b.style.setProperty("--h", `${altura}%`);
  b.append(criar("span", "", titulo));
  b.setAttribute("aria-label", titulo + ({conferir: ", para conferir", feito: ", consertado"}[situacao] || ""));
  b.onclick = () => escolher(n);
  return b;
}

function escolher(n) {
  atual = n;
  for (const b of $("lombadas").children) {
    const sim = b.dataset.n === String(n);
    b.setAttribute("aria-pressed", sim);
    if (sim) {
      const e = b.closest(".estante");
      e.scrollTo({left: b.offsetLeft - e.clientWidth / 2, behavior: suave()});
    }
  }
  $("anterior").disabled = n === null;
  $("proxima").disabled = (n ?? -1) >= livro.paginas.length - 1;
  $("pagina").scrollTop = 0;
  desenharPagina();
  desenharPainel();
}

/* ---------- página e edição ---------- */

function editavel(el, rotulo, valorAtual, gravar) {
  el.contentEditable = "plaintext-only";
  if (el.contentEditable !== "plaintext-only") el.contentEditable = "true";
  el.setAttribute("role", "textbox");
  el.setAttribute("aria-label", rotulo);
  el.spellcheck = true;
  el.lang = livro.ficha.language;
  el.onkeydown = e => {
    if (e.key === "Enter" && !e.isComposing) { e.preventDefault(); el.blur(); }
    if (e.key === "Escape") { el.textContent = valorAtual(); el.blur(); }
  };
  el.onblur = () => {
    const novo = limpar(el.textContent);
    if (novo && novo !== valorAtual()) gravar(novo);
    else el.textContent = valorAtual();
  };
}

function desenharPagina() {
  const pagina = $("pagina"), n = atual, notas = daPagina(n);
  if (n === null) {
    const dl = criar("dl");
    for (const [nome, campo] of [["Título", "title"], ["Autoria", "creator"], ["Idioma", "language"]]) {
      const dd = criar("dd", "", livro.ficha[campo]);
      if (campo !== "creator" || !livro.varios_autores) {
        editavel(dd, nome, () => livro.ficha[campo], valor => {
          if (campo === "language" && !/^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*$/.test(valor)) {
            dd.textContent = livro.ficha[campo];
            return erro("Escreva o idioma como código, por exemplo pt-BR ou en.");
          }
          operacoes.push({tipo: "ficha", campo, valor, anterior: livro.ficha[campo]});
          livro.ficha[campo] = valor;
          depoisDeEditar();
          desenharAbertura();
        });
      }
      dl.append(criar("dt", "", nome), dd);
    }
    pagina.replaceChildren(criar("h2", "", "Ficha do livro"), dl);
    return;
  }
  const {blocos, legivel} = livro.paginas[n];
  if (!blocos.length) {
    pagina.replaceChildren(criar("p", "imagem", legivel ? "Esta página não tem texto." : "Não consegui abrir esta página sem perder texto."));
    return;
  }
  const editados = blocosEditados(n);
  pagina.replaceChildren(...blocos.map((b, i) => {
    const el = b.tipo === "imagem" ? criar("div", "imagem", b.texto ? `Imagem: ${b.texto}` : "Imagem")
      : criar(b.tipo === "titulo" ? "h2" : "p", "", b.texto);
    const aqui = notas.filter(o => o.bloco === i);
    if (aqui.length) el.classList.add("marcado", estado(aqui));
    if (editados.has(i)) el.classList.add("editado");
    el.dataset.bloco = i;
    if (b.tipo === "texto" || b.tipo === "titulo") {
      editavel(el, b.tipo === "titulo" ? "Título" : "Parágrafo", () => b.texto, novo => {
        editar(n, i, novo);
        el.textContent = b.texto;
        el.classList.add("editado");
      });
    }
    return el;
  }));
}

function blocosEditados(n) {
  // Unir parágrafos renumera os blocos: só valem as edições feitas depois.
  const desde = operacoes.findLastIndex(o => o.tipo === "unir") + 1;
  return new Set(operacoes.slice(desde).filter(o => o.pagina === n).map(o => o.bloco));
}

function editar(pagina, bloco, depois) {
  const b = livro.paginas[pagina].blocos[bloco];
  operacoes.push({tipo: "texto", arquivo: livro.paginas[pagina].arquivo, pagina, bloco, antes: b.texto, depois});
  trocarBloco(pagina, bloco, depois);
  depoisDeEditar();
}

function trocarBloco(pagina, bloco, texto) {
  const p = livro.paginas[pagina], b = p.blocos[bloco];
  b.texto = texto;
  if (b === p.blocos.find(x => x.tipo === "titulo")) {
    p.titulo = texto;
    const l = $("lombadas").children[pagina + 1];
    l.title = l.firstChild.textContent = texto;
    l.setAttribute("aria-label", texto);
  }
}

function depoisDeEditar() {
  erro("");
  desenharEstado();
}

function desenharEstado() {
  const n = operacoes.length;
  $("estado").textContent = !n ? "Clique no texto para editar"
    : temPendencia() ? plural(n, "mudança para baixar", "mudanças para baixar") : "Tudo baixado";
  $("desfazer").hidden = !n;
}

async function refazer(ops) {
  // Pede ao servidor o livro com outra lista de operações.
  if (ocupado) return;
  lendo(true);
  try {
    livro = await consertar(arquivo, ops);
    operacoes = ops;
    sugestoes = [];
    if (atual !== null && atual >= livro.paginas.length) atual = null;
    desenharAbertura();
    desenharEstante();
    escolher(atual);
  } catch (e) {
    erro(e.message);
  } finally {
    lendo(false);
  }
}

$("desfazer").onclick = async () => {
  const o = operacoes.at(-1);
  if (!o) return;
  if (baixadas >= operacoes.length) baixadas = -1;  // o que foi baixado não bate mais com a tela
  if (o.tipo === "unir") return refazer(operacoes.slice(0, -1));
  operacoes.pop();
  if (o.tipo === "ficha") {
    livro.ficha[o.campo] = o.anterior;
    desenharAbertura();
    escolher(null);
  } else {
    trocarBloco(o.pagina, o.bloco, o.antes);
    escolher(o.pagina);
    verNoTexto(o.bloco);
  }
};
$("unir").onclick = () => refazer([...operacoes, {tipo: "unir"}]);
$("anterior").onclick = () => escolher(atual === 0 ? null : atual - 1);
$("proxima").onclick = () => escolher(atual === null ? 0 : atual + 1);

$("baixar").onclick = async () => {
  if (ocupado) return;
  lendo(true);
  try {
    const feito = await consertar(arquivo, operacoes);
    const bytes = Uint8Array.from(atob(feito.epub), c => c.charCodeAt(0));
    const a = criar("a");
    a.href = URL.createObjectURL(new Blob([bytes], {type: "application/epub+zip"}));
    a.download = feito.nome;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 60000);
    baixadas = operacoes.length;
    depoisDeEditar();
  } catch (e) {
    erro(e.message);
  } finally {
    lendo(false);
  }
};

function verNoTexto(bloco) {
  const alvo = $("pagina").querySelector(`[data-bloco="${bloco}"]`);
  if (!alvo) return;
  alvo.scrollIntoView({block: "center", behavior: suave()});
  alvo.classList.remove("piscar");
  void alvo.offsetWidth;
  alvo.classList.add("marcado", "piscar");
}

/* ---------- painel ---------- */

function desenharPainel() {
  const notas = daPagina(atual);
  $("aba-notas").textContent = notas.length ? `Anotações (${notas.length})` : "Anotações";
  $("aba-ia").textContent = sugestoes.length ? `Revisor de IA (${sugestoes.length})` : "Revisor de IA";
  for (const nome of ["notas", "ia"]) {
    $("aba-" + nome).setAttribute("aria-selected", aba === nome);
    $("aba-" + nome).tabIndex = aba === nome ? 0 : -1;
    $(nome).hidden = aba !== nome;
  }
  desenharNotas(notas);
  desenharConversa();
  desenharEstado();
}

for (const nome of ["notas", "ia"]) {
  $("aba-" + nome).onclick = () => { aba = nome; desenharPainel(); };
  $("aba-" + nome).onkeydown = e => {
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    aba = nome === "ia" ? "notas" : "ia";
    desenharPainel();
    $("aba-" + aba).focus();
  };
}

function desenharNotas(notas) {
  const ordenadas = [...notas].sort((a, b) => a.corrigido - b.corrigido);
  $("notas").replaceChildren(
    ...(notas.length ? [] : [criar("p", "", "Nada quebrado aqui. Para revisar o texto, chame o revisor de IA.")]),
    ...ordenadas.map(o => {
      const nota = criar(o.bloco == null ? "div" : "button", "nota " + (o.corrigido ? "" : "conferir"));
      nota.append(criar("b", "", o.corrigido ? "Consertado" : "Para conferir"), criar("span", "", o.mensagem));
      if (o.bloco != null) {
        nota.type = "button";
        nota.append(criar("span", "ver", "Ver no texto"));
        nota.onclick = () => verNoTexto(o.bloco);
      }
      return nota;
    }));
}

/* ---------- revisor de IA ---------- */

function desenharConversa() {
  const itens = [];
  for (const f of conversa) {
    itens.push(criar("p", "fala " + (f.papel === "user" ? "minha" : f.pensando ? "pensando" : ""), f.texto));
  }
  itens.push(...sugestoes.map(cartao));
  $("conversa").replaceChildren(...itens);
  $("atalhos").hidden = conversa.length > 0;
  $("aceitar-todas").hidden = sugestoes.length < 2;
  $("aceitar-todas").textContent = `Aceitar as ${sugestoes.length}`;
}

function cartao(s) {
  const c = criar("div", "sugestao");
  const troca = criar("p", "troca");
  troca.append(criar("del", "", s.trecho), " ", criar("ins", "", s.novo || "(apagar)"));
  const escolha = criar("div", "escolha");
  for (const [texto, acao] of [
    ["Aceitar", () => aceitar([s])],
    ["Recusar", () => { sugestoes = sugestoes.filter(x => x !== s); desenharPainel(); }],
    [s.pagina === atual ? "Ver no texto" : `Ver em “${livro.paginas[s.pagina].titulo}”`, () => {
      if (s.pagina !== atual) escolher(s.pagina);
      verNoTexto(s.bloco);
    }],
  ]) {
    const b = criar("button", "", texto);
    b.type = "button";
    b.onclick = acao;
    escolha.append(b);
  }
  c.append(troca, criar("p", "motivo", s.motivo), escolha);
  return c;
}

function aceitar(lista) {
  const perdidas = [];
  for (const s of lista) {
    const texto = livro.paginas[s.pagina].blocos[s.bloco].texto;
    const partes = texto.split(s.trecho);
    const novo = limpar(partes.join(s.novo));
    // O texto pode ter mudado desde a sugestão.
    if (partes.length !== 2 || !novo) perdidas.push(s);
    else if (novo !== texto) editar(s.pagina, s.bloco, novo);
  }
  sugestoes = sugestoes.filter(s => !lista.includes(s));
  desenharPagina();
  desenharPainel();
  if (perdidas.length) erro(`${plural(perdidas.length, "sugestão não foi aplicada", "sugestões não foram aplicadas")}, porque o texto já tinha mudado.`);
}
$("aceitar-todas").onclick = () => aceitar([...sugestoes]);

async function perguntar(pedido) {
  if ($("enviar").disabled) return;
  const minha = sessao, livroPedido = livro;
  const historico = conversa.map(({papel, texto}) => ({papel, texto}));
  conversa.push({papel: "user", texto: pedido}, {papel: "assistant", texto: "Lendo o livro…", pensando: true});
  $("enviar").disabled = true;
  $("pedido").value = "";
  desenharConversa();
  try {
    const r = await pedir("/api/agente", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        titulo: livro.ficha.title, pagina: atual, pedido, historico,
        paginas: livro.paginas.map(({titulo, blocos}) => ({titulo, blocos})),
      }),
    });
    const d = await r.json();
    if (minha !== sessao) return;
    conversa.pop();
    conversa.push({papel: "assistant", texto: d.resposta});
    // Se o livro foi refeito no meio do caminho, os números dos blocos não valem mais.
    if (livroPedido === livro) sugestoes.push(...d.sugestoes);
    else if (d.sugestoes.length) erro("O livro mudou enquanto o revisor lia. Peça de novo.");
  } catch (e) {
    if (minha !== sessao) return;
    conversa.splice(-2);
    $("pedido").value = pedido;
    erro(e.message);
  }
  $("enviar").disabled = false;
  desenharPainel();
}

$("pedir").onsubmit = e => {
  e.preventDefault();
  const pedido = $("pedido").value.trim();
  if (pedido) perguntar(pedido);
};
$("pedido").onkeydown = e => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); $("pedir").requestSubmit(); }
};
for (const b of $("atalhos").children) b.onclick = () => perguntar(b.textContent);

/* ---------- abrir ---------- */

$("arquivo").onchange = e => e.target.files[0] && abrir(e.target.files[0]);
$("form").onsubmit = e => e.preventDefault();
$("outro").onclick = () => { if (!ocupado && podeSair()) { fechar(); erro(""); } };
$("exemplo").onclick = async () => {
  try {
    const r = await pedir("/api/exemplo");
    abrir(new File([await r.blob()], "o-farol-da-ilha-torta.epub"));
  } catch (e) {
    erro(e.message);
  }
};
addEventListener("beforeunload", e => { if (temPendencia()) e.preventDefault(); });
// Aceita o arquivo solto em qualquer ponto da janela.
const temArquivo = e => e.dataTransfer?.types.includes("Files");
addEventListener("dragover", e => { if (temArquivo(e)) { e.preventDefault(); $("soltar").classList.add("por-cima"); } });
addEventListener("dragleave", e => { if (!e.relatedTarget) $("soltar").classList.remove("por-cima"); });
addEventListener("drop", e => {
  if (!temArquivo(e)) return;
  e.preventDefault();
  $("soltar").classList.remove("por-cima");
  if (e.dataTransfer.files[0]) abrir(e.dataTransfer.files[0]);
});
