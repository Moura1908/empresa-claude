import { test } from "node:test";
import assert from "node:assert/strict";
import { criarServidor } from "../src/servidor.js";

test("guarda e lista", async () => {
  const recados = [];
  const s = criarServidor({ chave: "k", guardar: async (r) => recados.push(r), listar: async () => recados });
  await new Promise((r) => s.listen(0, r));
  const url = `http://127.0.0.1:${s.address().port}/recados`;
  const r = await fetch(url, { method: "POST", body: JSON.stringify({ nome: "Ana", texto: "oi" }) });
  assert.equal(r.status, 201);
  assert.equal((await fetch(url)).status, 401);
  assert.equal((await (await fetch(url, { headers: { "x-chave": "k" } })).json())[0].nome, "Ana");
  s.close();
});
