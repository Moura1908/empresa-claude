import http from "node:http";

const LIMITE = 16 * 1024;

async function lerCorpo(req) {
  const partes = [];
  let tamanho = 0;
  for await (const parte of req) {
    tamanho += parte.length;
    if (tamanho <= LIMITE) partes.push(parte); // o excesso é lido e descartado, para a resposta 413 chegar
  }
  return tamanho > LIMITE ? null : Buffer.concat(partes).toString("utf8");
}

function validar(texto) {
  try {
    const { nome, texto: recado } = JSON.parse(texto);
    const ok = (v, max) => typeof v === "string" && v.trim() && v.length <= max;
    return ok(nome, 120) && ok(recado, 5000) ? { nome, texto: recado } : null;
  } catch {
    return null;
  }
}

export function criarServidor({ guardar, listar, chave }) {
  return http.createServer(async (req, res) => {
    const responder = (status, corpo) => {
      res.writeHead(status, { "content-type": "application/json" });
      res.end(JSON.stringify(corpo));
    };
    try {
      if (req.method === "GET" && req.url === "/saude") return responder(200, { ok: true });
      if (req.method === "POST" && req.url === "/recados") {
        const texto = await lerCorpo(req);
        if (texto === null) return responder(413, { erro: "recado grande demais" });
        const recado = validar(texto);
        if (!recado) return responder(400, { erro: "envie nome e texto" });
        await guardar(recado);
        console.log("recado recebido"); // sem o conteúdo: é dado pessoal e o registro fica guardado por 1 ano
        return responder(201, { ok: true });
      }
      if (req.method === "GET" && req.url === "/recados") {
        if (!chave || req.headers["x-chave"] !== chave) return responder(401, { erro: "chave inválida" });
        return responder(200, await listar());
      }
      return responder(404, { erro: "não encontrado" });
    } catch (erro) {
      console.error("erro interno", erro.stack);
      return responder(500, { erro: "erro interno" });
    }
  });
}
