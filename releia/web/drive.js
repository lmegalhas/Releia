// Google Drive: senha, conta, abrir e salvar. As regras de verdade ficam no servidor; aqui é só a conversa.

import {avisar, botao, campo, com, criar, emitir, erro, formulario, janela, mandar, nomeDe, pedir, perguntar, plural, rotular} from "./base.js";
import {L, guardarLogo} from "./livro.js";

let estado = null;
export const situacaoDoDrive = () => estado;
const falar = async (caminho, dados) => (await mandar("/api/drive/" + caminho, dados || {})).json();
export async function atualizarDrive(novo) {
  estado = novo || await (await pedir("/api/drive/estado")).json();
  emitir("drive");
  return estado;
}
const senha = (nome, rotulo, completar) => ({nome, rotulo, tipo: "password", completar, obrigatorio: true, maxLength: 500});

async function criarSenha() {
  const r = await perguntar("Crie uma senha para o Drive", [
    {texto: "Ela tranca o acesso ao seu Google Drive neste computador. Sem ela, ninguém que use este Releia chega aos seus arquivos. Não é a senha da sua conta do Google."},
    {...senha("senha", "Senha", "new-password"), nota: "Pelo menos 8 caracteres.", minLength: 8}, senha("outra", "Repita a senha", "new-password"),
  ], "Criar senha", {tentar: async d => {
    if (d.senha !== d.outra) throw new Error("As duas senhas estão diferentes.");
    await atualizarDrive(await falar("senha", {senha: d.senha}));
  }});
  return !!r;
}
async function digitarSenha() {
  const r = await perguntar("Senha do Drive", [senha("senha", "Senha", "current-password")], "Entrar", {
    outra: "Esqueci a senha", tentar: async d => { await atualizarDrive(await falar("entrar", {senha: d.senha})); }});
  if (!r?.outra) return !!r;
  if (!await perguntar("Esqueci a senha", [{texto: "Ninguém consegue recuperar a senha. O jeito é apagar o acesso guardado aqui e ligar o Drive de novo. Seus arquivos no Drive não mudam."}], "Apagar o acesso")) return false;
  await atualizarDrive(await falar("esqueci"));
  return criarSenha();
}
export async function entrar() {
  await atualizarDrive();
  return estado.aberto || (estado.criado ? digitarSenha() : criarSenha());
}

export async function configurar() {
  const passos = com(criar("ol", "passos"), [
    "Entre em console.cloud.google.com e crie um projeto.",
    "Em “APIs e serviços”, ative a Google Drive API e a Google Picker API.",
    "Na tela de consentimento, escolha “Externo”, ponha seu e-mail e publique o app. Em modo de teste, o Google desliga o acesso a cada 7 dias.",
    "Em “Credenciais”, crie um ID do cliente OAuth do tipo “App para computador”.",
    "Copie o ID e a chave secreta para cá.",
  ].map(t => criar("li", "", t)));
  const r = await perguntar("Ligar o Google Drive", [
    {texto: "O Google pede que cada programa tenha um cadastro próprio. É de graça e só se faz uma vez."}, {no: passos},
    {nome: "cliente", rotulo: "ID do cliente", obrigatorio: true, dica: "….apps.googleusercontent.com"}, {...senha("segredo", "Chave secreta do cliente"), maxLength: 300},
  ], "Continuar", {tentar: async d => { await atualizarDrive(await falar("cliente", {cliente: d.cliente, segredo: d.segredo})); }});
  return !!r;
}

// Abre a janela do Google e espera a pessoa terminar. Devolve os arquivos escolhidos, ou null se desistiu.
async function login(escolher) {
  let endereco;
  // A aba abre no clique, senão o navegador bloqueia.
  const aba = window.open("about:blank");
  try { ({endereco} = await (await pedir(`/api/drive/login?escolher=${escolher}`, {method: "POST"})).json()); }
  catch (e) { aba?.close(); throw e; }
  if (aba) { aba.opener = null; aba.location.replace(endereco); }
  let parar = false, ids = null;
  const link = criar("a", "botao escuro", "Abrir a página do Google");
  Object.assign(link, {href: endereco, target: "_blank", rel: "noopener noreferrer"});
  const j = janela(escolher ? "Escolha no Google Drive" : "Entre na sua conta do Google", () => [
    criar("p", "", "Continue na aba do Google que abriu. O Releia só enxerga os arquivos que você escolher lá e os que ele mesmo criar."), !aba && link], {});
  while (!parar) {
    await new Promise(r => setTimeout(r, 1200));
    if (!j.viva()) return null;
    const s = await (await pedir("/api/drive/escolha")).json();
    if (!s.pronto) continue;
    j.fechar();
    if (s.erro) throw new Error(s.erro);
    ids = s.ids;
    parar = true;
  }
  await atualizarDrive();
  return ids;
}
async function preparar() {
  return await entrar() && (estado.configurado || await configurar());
}
// O login pode ter sido pedido depois de várias janelas: um botão garante o clique que abre a aba.
async function ligar() {
  if (estado.ligado) return true;
  if (!await perguntar("Entrar no Google", [{texto: "Uma aba do Google vai abrir para você liberar o acesso."}], "Abrir o Google")) return false;
  return await login(false) !== null && estado.ligado;
}

export async function abrirDoDrive(abrir) {
  try {
    if (!await preparar()) return;
    const baixar = async id => {
      const r = await pedir(`/api/drive/arquivos/${encodeURIComponent(id)}`), nome = nomeDe(r);
      await atualizarDrive();
      if (await abrir(new File([await r.blob()], nome)) && /\.epub$/i.test(nome)) { L.drive = {epub: id}; guardarLogo(); }
    };
    let lista = estado.ligado ? await (await pedir("/api/drive/arquivos")).json() : [];
    const j = janela("Abrir do Google Drive", () => {
      const l = com(criar("ul", "arquivos"), lista.map(f => com(criar("li"), botao(f.nome, async () => {
        j.fechar();
        try { await baixar(f.id); } catch (e) { erro(e.message); }
      }, "", "description"))));
      return [criar("p", "", "Escolha um arquivo na janela do próprio Google. O resto do seu Drive continua fechado para o Releia."),
        botao("Escolher no Google Drive", async () => {
          try {
            const ids = await login(true);
            if (ids?.length) await baixar(ids[0]);
            else if (ids) avisar("Nenhum arquivo foi escolhido.");
          } catch (e) { erro(e.message); }
        }, "botao escuro", "add_to_drive"),
        lista.length ? criar("h3", "", "Já liberados para o Releia") : null, l].filter(Boolean);
    });
  } catch (e) { erro(e.message); }
}

export async function salvarNoDrive(formato, blob, nome) {
  if (!await preparar() || !await ligar()) return null;
  const r = await (await pedir("/api/drive/arquivos", {method: "POST", body: formulario({arquivo: [blob, nome], id: L.drive[formato] || ""})})).json();
  L.drive = {...L.drive, [formato]: r.id};
  guardarLogo();
  atualizarDrive();
  avisar(`“${nome}” está no seu Drive.`, /^https:\/\//.test(r.link) && ["Abrir no Drive", () => window.open(r.link, "_blank", "noopener,noreferrer")]);
  return r;
}

export function painelDoDrive(j) {
  const e = estado, refazer = async f => { try { if (await f()) j.redesenhar(); } catch (x) { erro(x.message); } };
  if (!e) return [criar("p", "motivo", "Carregando…")];
  if (!e.aberto) return [
    criar("p", "", e.criado ? "O acesso está trancado." : "Abra livros do seu Drive e salve os arquivos prontos lá. O acesso fica trancado por uma senha sua, com limites que você define."),
    botao(e.criado ? "Destrancar" : "Começar", () => refazer(entrar), "botao escuro", e.criado ? "lock_open" : "add_to_drive")];
  const l = e.limites, f = criar("form", "limites"), numero = (nome, rotulo, max) => campo({nome, rotulo, tipo: "number", min: 1, max, valor: l[nome], obrigatorio: true});
  f.append(numero("minutos", "Trancar sozinho depois de quantos minutos sem uso", 240), numero("arquivos_por_dia", "Arquivos por dia", 1000),
    numero("mb_por_arquivo", "Tamanho máximo de cada arquivo, em MB", 100), rotular(criar("button", "botao claro"), "tune", "Mudar limites"));
  f.onsubmit = ev => {
    ev.preventDefault();
    const d = Object.fromEntries([...new FormData(f)].map(([k, v]) => [k, Number(v)]));
    refazer(() => perguntar("Confirme a senha do Drive", [senha("senha", "Senha", "current-password")], "Mudar limites",
      {tentar: async s => { await atualizarDrive(await falar("limites", {...d, senha: s.senha})); avisar("Limites mudados."); }}));
  };
  return [
    criar("p", "", `${e.ligado ? "Conta ligada." : e.configurado ? "Falta entrar na conta do Google." : "Falta cadastrar o acesso no Google."} Hoje: ${plural(e.usados, "arquivo", "arquivos")} de ${l.arquivos_por_dia}.`),
    com(criar("div", "escolha"),
      !e.configurado && botao("Cadastrar o acesso", () => refazer(configurar), "botao escuro", "key"),
      e.configurado && !e.ligado && botao("Entrar no Google", () => refazer(() => login(false)), "botao escuro", "login"),
      botao("Trancar agora", () => refazer(async () => atualizarDrive(await falar("trancar"))), "discreto", "lock"),
      botao("Trocar a senha", () => refazer(() => perguntar("Trocar a senha do Drive", [senha("senha", "Senha atual", "current-password"),
        {...senha("nova", "Senha nova", "new-password"), minLength: 8}], "Trocar", {tentar: async d => { await atualizarDrive(await falar("trocar-senha", d)); avisar("Senha trocada."); }})), "discreto", "key"),
      e.configurado && botao("Mudar o cadastro", () => refazer(configurar), "discreto", "edit"),
      e.ligado && botao("Desligar a conta", () => refazer(async () => atualizarDrive(await falar("desligar"))), "discreto", "logout")), f];
}
