// Ajustes: chave e limite de gasto da IA, Google Drive e alertas dispensados.

import {$, atualizarServidor, avisar, botao, campo, com, criar, dolares, erro, janela, mandar, servidor} from "./base.js";
import {L, mudou} from "./livro.js";
import {atualizarDrive, painelDoDrive} from "./drive.js";
import {nomeDaCamada} from "./notas.js";

function ia(j) {
  const f = criar("form"), {total, limite} = servidor.gasto;
  const mandarE = (caminho, dados, texto) => async () => {
    try { await atualizarServidor(await (await mandar("/api/ajustes/" + caminho, dados())).json()); avisar(texto); j.redesenhar(); }
    catch (e) { erro(e.message); }
  };
  const ajuda = criar("a", "", "platform.claude.com");
  Object.assign(ajuda, {href: "https://platform.claude.com/settings/keys", target: "_blank", rel: "noopener noreferrer"});
  if (servidor.ia) f.append(criar("p", "", "A IA está ligada."), botao("Tirar a chave deste computador", mandarE("chave", () => ({chave: ""}), "A chave foi tirada.")));
  else {
    f.append(com(criar("p"), "Crie uma chave em ", ajuda, " e cole aqui. Ela fica só neste computador, e cada uso é cobrado na sua conta da API. A revisão sem IA é de graça."),
      campo({nome: "chave", rotulo: "Chave da API do Claude", tipo: "password", dica: "sk-ant-…", obrigatorio: true, maxLength: 400}), criar("button", "botao escuro", "Ligar a IA"));
    f.onsubmit = e => { e.preventDefault(); mandarE("chave", () => ({chave: f.chave.value}), "IA ligada.")(); };
  }
  const g = criar("form", "linha"), valor = campo({nome: "limite", rotulo: "Limite por mês, em dólares", tipo: "number", min: 0, max: 10000, step: "0.5", valor: limite ?? "", dica: "sem limite"});
  g.append(valor, criar("button", "botao claro", "Salvar"));
  g.onsubmit = e => { e.preventDefault(); mandarE("gasto", () => ({limite: g.limite.value === "" ? null : Number(g.limite.value)}), "Limite salvo.")(); };
  return [f, criar("p", "motivo", `Gasto deste mês neste computador: cerca de ${dolares(total)}.`), g];
}
function dispensados(j) {
  if (!L.livro) return [];
  const lista = [...L.ignoradas].reverse();
  return [criar("h3", "", "Alertas que você dispensou neste livro"), lista.length
    ? com(criar("ul", "dispensados"), lista.slice(0, 200).map(i => com(criar("li"), criar("span", "", `${i.modulo === "conserto" ? "Arquivo" : nomeDaCamada(i.modulo)}. ${i.texto}${i.tudo ? " (livro todo)" : ""}`),
      botao("Voltar a mostrar", () => { L.ignoradas = L.ignoradas.filter(x => x !== i); mudou(); j.redesenhar(); }))))
    : criar("p", "motivo", "Nenhum.")];
}
export async function abrirAjustes() {
  const j = janela("Ajustes", k => [criar("h3", "", "Inteligência artificial"), ...ia(k), criar("h3", "", "Google Drive"), ...painelDoDrive(k), ...dispensados(k)]);
  try { await Promise.all([atualizarDrive(), atualizarServidor()]); j.redesenhar(); } catch (e) { erro(e.message); }
}
for (const b of document.querySelectorAll("[data-ajustes]")) b.onclick = abrirAjustes;
