const { consultar } = require("./db");

async function verificarSessao(cookie) {
  const token = /sessao=([a-f0-9]{64})/.exec(cookie || "")?.[1];
  if (!token) return null;
  const [usuario] = await consultar(
    "select u.id, u.empresa_id, u.papel from sessoes s join usuarios u on u.id = s.usuario_id where s.token = $1 and s.expira_em > now()",
    [token]
  );
  return usuario || null;
}

module.exports = { verificarSessao };
