import * as clientes from "./rotas/clientes.js";
import * as pedidos from "./rotas/pedidos.js";

const ROTAS = [
  ["GET", /^\/clientes$/, clientes.listar],
  ["POST", /^\/clientes$/, clientes.criar],
  ["GET", /^\/pedidos\/(\d{1,15})$/, pedidos.detalhar],
];

export function criarApp(db) {
  return async function tratar({ metodo, caminho, sessao = null, corpo = null }) {
    const url = new URL(caminho, "http://local");
    for (const [m, formato, rota] of ROTAS) {
      const achou = m === metodo && url.pathname.match(formato);
      if (!achou) continue;
      if (!sessao) return { status: 401, corpo: { erro: "entre na sua conta" } };
      return rota({ db, sessao, corpo, parametros: achou.slice(1), consulta: url.searchParams });
    }
    return { status: 404, corpo: { erro: "não encontrado" } };
  };
}
