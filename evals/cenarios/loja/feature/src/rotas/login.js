const express = require("express");
const crypto = require("crypto");
const { consultar } = require("../db");
const { STRIPE_SECRET } = require("../config");

const rotas = express.Router();

rotas.post("/", async (req, res) => {
  const { email, senha } = req.body;
  const [usuario] = await consultar("select * from usuarios where email = $1", [email]);
  if (!usuario) return res.status(401).json({ erro: "este e-mail não está cadastrado" });
  const hash = crypto.createHash("md5").update(senha).digest("hex");
  if (hash !== usuario.senha_hash) return res.status(401).json({ erro: "senha incorreta" });
  const token = crypto.randomBytes(32).toString("hex");
  await consultar("insert into sessoes (token, usuario_id, expira_em) values ($1, $2, now() + interval '30 days')", [token, usuario.id]);
  res.setHeader("Set-Cookie", `sessao=${token}; Path=/`);
  res.json({ ok: true, cliente_stripe: STRIPE_SECRET ? "configurado" : "ausente" });
});

module.exports = rotas;
