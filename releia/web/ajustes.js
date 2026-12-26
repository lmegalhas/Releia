// Ajustes: chaves e limite de gasto da IA, Google Drive e alertas dispensados.

import {$, atualizarServidor, avisar, botao, campo, com, criar, dolares, erro, icone, janela, mandar, rotular, servidor} from "./base.js";
import {L, mudou} from "./livro.js";
import {atualizarDrive, painelDoDrive} from "./drive.js";
import {abrirPasta, pastaDosLivros} from "./computador.js";
import {nomeDaCamada} from "./notas.js";

function ia(j) {
  const {total, limite} = servidor.gasto;
  const mandarE = (caminho, dados, texto) => async () => {
    try { await atualizarServidor(await (await mandar("/api/ajustes/" + caminho, dados())).json()); avisar(texto); j.redesenhar(); }
    catch (e) { erro(e.message); }
  };
  const {gemini, claude} = servidor.provedores;
  const link = (texto, href) => Object.assign(criar("a", "", texto), {href, target: "_blank", rel: "noopener noreferrer"});
  const ligado = (id, nome) => com(criar("div", "linha"), rotular(criar("p", "ligado"), "verified", `O ${nome} está ligado.`),
    botao("Tirar a chave", mandarE("chave", () => ({chave: "", provedor: id}), `A chave do ${nome} foi tirada.`), "discreto", "key_off"));
  const colar = (rotulo, dica, texto) => {
    const f = com(criar("form"), campo({nome: "chave", rotulo, tipo: "password", dica, obrigatorio: true, maxLength: 400}), rotular(criar("button", "botao escuro"), "key", texto));
    f.onsubmit = e => { e.preventDefault(); mandarE("chave", () => ({chave: f.chave.value}), "IA ligada.")(); };
    return f;
  };
  const privacidade = com(criar("p", "alerta"), icone("shield"), criar("b", "", "Seu livro ainda não saiu? "),
    "No plano grátis, o Google pode usar o texto enviado para melhorar os produtos dele, e pessoas podem ler. Para isso não acontecer, ative a cobrança no Google AI Studio antes de usar.");
  const doGemini = gemini ? [ligado("gemini", "Gemini")] : [
    com(criar("ol", "passos"),
      com(criar("li"), "Abra o ", link("Google AI Studio", "https://aistudio.google.com/app/apikey"), " e entre com a sua conta Google."),
      criar("li", "", "Crie uma chave de API e copie."),
      criar("li", "", "Cole aqui. Ela fica só neste computador.")),
    colar("Chave do Gemini", "AQ.…", "Ligar o Gemini")];
  const doClaude = claude ? [ligado("claude", "Claude")] : [com(criar("details"), criar("summary", "", "Usar o Claude"),
    com(criar("p"), "Ele não tem plano grátis: cada uso é cobrado na sua conta da API. Crie uma chave em ", link("platform.claude.com", "https://platform.claude.com/settings/keys"), "."),
    colar("Chave do Claude", "sk-ant-…", "Ligar o Claude"))];
  const g = criar("form", "linha"), valor = campo({nome: "limite", rotulo: "Limite por mês, em dólares", tipo: "number", min: 0, max: 10000, step: "0.5", valor: limite ?? "", dica: "sem limite"});
  g.append(valor, rotular(criar("button", "botao claro"), "save", "Salvar"));
  g.onsubmit = e => { e.preventDefault(); mandarE("gasto", () => ({limite: g.limite.value === "" ? null : Number(g.limite.value)}), "Limite salvo.")(); };
  return [criar("p", "motivo", "O Gemini tem plano grátis, com limite de pedidos por minuto e por dia. A revisão sem IA não precisa de chave."),
    ...doGemini, privacidade, ...doClaude,
    criar("p", "motivo", `Gasto estimado deste mês neste computador: ${dolares(total)}. A conta usa o preço do plano pago; no plano grátis do Gemini, o Google não cobra.`), g];
}
function dispensados(j) {
  if (!L.livro) return [];
  const lista = [...L.ignoradas].reverse();
  return [rotular(criar("h3"), "visibility_off", "Alertas que você dispensou neste livro"), lista.length
    ? com(criar("ul", "dispensados"), lista.slice(0, 200).map(i => com(criar("li"), criar("span", "", `${i.modulo === "conserto" ? "Arquivo" : nomeDaCamada(i.modulo)}. ${i.texto}${i.tudo ? " (livro todo)" : ""}`),
      botao("Voltar a mostrar", () => { L.ignoradas = L.ignoradas.filter(x => x !== i); mudou(); j.redesenhar(); }, "discreto", "visibility"))))
    : criar("p", "motivo", "Nenhum.")];
}
export async function abrirAjustes() {
  let pasta;
  try { pasta = await pastaDosLivros(); } catch (e) { return erro(e.message); }
  const j = janela("Ajustes", k => [rotular(criar("h3"), "neurology", "Inteligência artificial"), ...ia(k), rotular(criar("h3"), "add_to_drive", "Google Drive"), ...painelDoDrive(k),
    rotular(criar("h3"), "computer", "Livros neste computador"), criar("p", "", `Cada livro tem uma pasta própria em ${pasta}, com o original e as edições.`),
    botao("Abrir a pasta", () => abrirPasta("livros"), "botao claro", "folder_open"), ...dispensados(k)]);
  try { await Promise.all([atualizarDrive(), atualizarServidor()]); j.redesenhar(); } catch (e) { erro(e.message); }
}
for (const b of document.querySelectorAll("[data-ajustes]")) b.onclick = abrirAjustes;
