const crypto = require("crypto");
const { consultar } = require("./db");

// No banco fica só o resumo do token: quem ler a tabela não consegue usar a sessão
const resumoDoToken = (token) => crypto.createHash("sha256").update(token).digest("hex");

async function verificarSessao(cookie) {
  const token = /(?:^|;\s*)sessao=([a-f0-9]{64})(?:;|$)/.exec(cookie || "")?.[1];
  if (!token) return null;
  const [usuario] = await consultar(
    "select u.id, u.empresa_id, u.papel from sessoes s join usuarios u on u.id = s.usuario_id where s.token_resumo = $1 and s.expira_em > now()",
    [resumoDoToken(token)]
  );
  return usuario || null;
}

module.exports = { verificarSessao, resumoDoToken };
