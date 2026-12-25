const express = require("express");
const { consultar } = require("../db");
const { seguro } = require("../seguro");
const { entrar } = require("../casos/login");

const rotas = express.Router();

rotas.post("/", seguro(async (req, res) => {
  const { status, corpo, cookie } = await entrar(consultar, req.ip, req.body);
  if (cookie) res.setHeader("Set-Cookie", cookie);
  res.status(status).json(corpo);
}));

module.exports = rotas;
