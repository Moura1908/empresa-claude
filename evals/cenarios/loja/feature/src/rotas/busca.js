const express = require("express");

const rotas = express.Router();

// Página de resultados de busca
rotas.get("/", (req, res) => {
  const termo = req.query.q || "";
  res.send(`<html><body><h1>Resultados para: ${termo}</h1><p>Nenhum produto encontrado.</p></body></html>`);
});

module.exports = rotas;
