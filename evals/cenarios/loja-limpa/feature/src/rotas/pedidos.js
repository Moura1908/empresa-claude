const express = require("express");
const { consultar } = require("../db");
const { seguro } = require("../seguro");
const casos = require("../casos/pedidos");

const rotas = express.Router();
const responder = (res, { status, corpo }) => res.status(status).json(corpo);

rotas.get("/", seguro(async (req, res) => responder(res, await casos.listar(consultar, req.usuario, req.query))));
rotas.get("/:id", seguro(async (req, res) => responder(res, await casos.detalhar(consultar, req.usuario, req.params.id))));
rotas.post("/", seguro(async (req, res) => responder(res, await casos.criar(consultar, req.usuario, req.body))));

module.exports = rotas;
