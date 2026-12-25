const crypto = require("crypto");
const { promisify } = require("util");
const { passouDoLimite } = require("../limites");
const { resumoDoToken } = require("../sessao");

const scrypt = promisify(crypto.scrypt);
const CUSTO = { N: 2 ** 17, r: 8, p: 1, maxmem: 256 * 1024 * 1024 };
const DIAS = 7;
const NEGADO = { status: 401, corpo: { erro: "e-mail ou senha incorretos" } };

async function gerarHash(senha, sal = crypto.randomBytes(16)) {
  return `${sal.toString("hex")}:${(await scrypt(senha, sal, 32, CUSTO)).toString("hex")}`;
}

async function senhaConfere(senha, guardado) {
  const [sal, hash] = guardado.split(":").map((parte) => Buffer.from(parte, "hex"));
  return crypto.timingSafeEqual(await scrypt(senha, sal, 32, CUSTO), hash);
}

// Conferido quando o e-mail não existe, para a resposta levar o mesmo tempo nos dois casos
const HASH_FICTICIO = `${"00".repeat(16)}:${"00".repeat(32)}`;

async function entrar(consultar, ip, corpo) {
  const { email, senha } = corpo || {};
  if (typeof email !== "string" || typeof senha !== "string" || email.length > 254 || senha.length > 128) return NEGADO;
  const conta = email.trim().toLowerCase();
  const demais = [
    await passouDoLimite(consultar, `login-ip:${ip}`, 20, 15),
    await passouDoLimite(consultar, `login-conta:${conta}`, 10, 15),
  ];
  if (demais.includes(true)) return { status: 429, corpo: { erro: "muitas tentativas, espere 15 minutos" } };

  const [usuario] = await consultar("select id, senha_hash from usuarios where email = $1", [conta]);
  const confere = await senhaConfere(senha, usuario?.senha_hash || HASH_FICTICIO);
  if (!usuario || !confere) return NEGADO;

  const token = crypto.randomBytes(32).toString("hex");
  await consultar(
    "insert into sessoes (token_resumo, usuario_id, expira_em) values ($1, $2, now() + make_interval(days => $3))",
    [resumoDoToken(token), usuario.id, DIAS]
  );
  const cookie = `sessao=${token}; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=${DIAS * 86400}`;
  return { status: 200, corpo: { ok: true }, cookie };
}

module.exports = { entrar, gerarHash };
