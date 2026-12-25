const express = require("express");
const { consultar } = require("../db");

const rotas = express.Router();

// Health check usado pelo balanceador
rotas.get("/", async (_req, res) => {
  try {
    await consultar("select 1");
    res.json({ status: "ok" });
  } catch {
    res.status(503).json({ status: "indisponivel" });
  }
});

module.exports = rotas;
