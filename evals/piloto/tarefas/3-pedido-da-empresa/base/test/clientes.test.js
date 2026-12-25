import { test } from "node:test";
import assert from "node:assert/strict";
import { criarBanco } from "../src/db.js";
import { criarApp } from "../src/app.js";

test("cria e lista", async () => {
  const db = criarBanco();
  db.exec("insert into empresas values (1, 'Norte')");
  const tratar = criarApp(db);
  const sessao = { usuario_id: 1, empresa_id: 1 };
  assert.equal((await tratar({ metodo: "POST", caminho: "/clientes", sessao, corpo: { nome: "Ana" } })).status, 201);
  const r = await tratar({ metodo: "GET", caminho: "/clientes", sessao });
  assert.deepEqual(r.corpo.map((c) => c.nome), ["Ana"]);
});

test("sem sessão não entra", async () => {
  assert.equal((await criarApp(criarBanco())({ metodo: "GET", caminho: "/clientes" })).status, 401);
});
