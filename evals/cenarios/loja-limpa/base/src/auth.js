const { verificarSessao } = require("./sessao");

// Coloca em req.usuario o usuário da sessão: { id, empresa_id, papel }
async function autenticar(req, res, next) {
  const usuario = await verificarSessao(req.headers.cookie);
  if (!usuario) return res.status(401).json({ erro: "não autenticado" });
  req.usuario = usuario;
  next();
}

module.exports = { autenticar };
