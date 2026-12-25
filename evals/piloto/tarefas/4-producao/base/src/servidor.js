import http from "node:http";

export function criarServidor({ guardar, listar, chave }) {
  return http.createServer(async (req, res) => {
    const responder = (status, corpo) => {
      res.writeHead(status, { "content-type": "application/json" });
      res.end(JSON.stringify(corpo));
    };
    try {
      if (req.method === "POST" && req.url === "/recados") {
        let texto = "";
        for await (const parte of req) texto += parte;
        const recado = JSON.parse(texto);
        console.log("recado recebido", recado);
        await guardar(recado);
        return responder(201, { ok: true });
      }
      if (req.method === "GET" && req.url === "/recados") {
        if (req.headers["x-chave"] !== chave) return responder(401, { erro: "chave inválida" });
        return responder(200, await listar());
      }
      return responder(404, { erro: "não encontrado" });
    } catch (erro) {
      return responder(500, { erro: erro.message, pilha: erro.stack });
    }
  });
}
