const express = require("express");
const { pagina } = require("../casos/busca");

const rotas = express.Router();

// Página de resultados de busca
rotas.get("/", (req, res) => res.type("html").send(pagina(req.query.q)));

module.exports = rotas;
