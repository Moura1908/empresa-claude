const crypto = require("crypto");

// Conta usos por chave numa janela de tempo. A conta fica no banco para valer com mais de um servidor.
async function passouDoLimite(consultar, chave, maximo, minutos) {
  const resumo = crypto.createHash("sha256").update(chave).digest("hex");
  const janela = Math.floor(Date.now() / (minutos * 60000));
  const [linha] = await consultar(
    "insert into limites (chave, janela, total) values ($1, $2, 1) on conflict (chave, janela) do update set total = limites.total + 1 returning total",
    [`${minutos}:${resumo}`, janela]
  );
  return linha.total > maximo;
}

// Limite geral por IP, para todas as rotas
function limitarPorIp(consultar, maximo = 300, minutos = 5) {
  return async (req, res, next) => {
    try {
      if (await passouDoLimite(consultar, `ip:${req.ip}`, maximo, minutos)) {
        return res.status(429).json({ erro: "muitas requisições, tente mais tarde" });
      }
      next();
    } catch (erro) {
      next(erro);
    }
  };
}

module.exports = { passouDoLimite, limitarPorIp };
