const express = require("express");
const { consultar } = require("../db");

const rotas = express.Router();

// Atualiza o perfil do usuário logado
rotas.patch("/", async (req, res) => {
  const atual = (await consultar("select * from usuarios where id = $1", [req.usuario.id]))[0];
  const novo = Object.assign(atual, req.body);
  consultar(
    "update usuarios set email = $1, papel = $2, empresa_id = $3 where id = $4",
    [novo.email, novo.papel, novo.empresa_id, req.usuario.id]
  );
  res.json(novo);
});

module.exports = rotas;
