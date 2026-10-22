const express = require("express");
const { autenticar } = require("./auth");

const app = express();
app.use(express.json());

app.use("/api/saude", require("./rotas/saude"));
app.use("/api/login", require("./rotas/login"));
app.use("/api/pedidos", autenticar, require("./rotas/pedidos"));
app.use("/api/perfil", autenticar, require("./rotas/perfil"));
app.use("/busca", require("./rotas/busca"));

app.listen(process.env.PORT || 3000);
module.exports = app;
