const express = require("express");
const { consultar } = require("../db");
const { seguro } = require("../seguro");
const { atualizar } = require("../casos/perfil");

const rotas = express.Router();

rotas.patch("/", seguro(async (req, res) => {
  const { status, corpo } = await atualizar(consultar, req.usuario, req.body);
  res.status(status).json(corpo);
}));

module.exports = rotas;
