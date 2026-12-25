const express = require("express");
const { autenticar } = require("./auth");
const { consultar } = require("./db");
const { limitarPorIp } = require("./limites");
const { seguro } = require("./seguro");

const app = express();
app.disable("x-powered-by");
app.set("trust proxy", 1); // um balanceador na frente

app.use((_req, res, next) => {
  res.set({
    "Content-Security-Policy": "default-src 'self'; script-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
  });
  next();
});

app.use("/api/saude", require("./rotas/saude"));
app.use(limitarPorIp(consultar));
app.use(express.json({ limit: "20kb" }));

const autenticado = seguro(autenticar);
app.use("/api/login", require("./rotas/login"));
app.use("/api/pedidos", autenticado, require("./rotas/pedidos"));
app.use("/api/perfil", autenticado, require("./rotas/perfil"));
app.use("/busca", require("./rotas/busca"));

// eslint-disable-next-line no-unused-vars
app.use((erro, _req, res, _next) => {
  const status = erro.status >= 400 && erro.status < 500 ? erro.status : 500;
  if (status === 500) console.error("erro interno:", erro.code || erro.name);
  res.status(status).json({ erro: status === 500 ? "erro interno" : "requisição inválida" });
});

if (require.main === module) app.listen(process.env.PORT || 3000);
module.exports = app;
