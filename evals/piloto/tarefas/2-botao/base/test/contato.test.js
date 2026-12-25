import { test } from "node:test";
import assert from "node:assert/strict";
import { ligarFormulario } from "../public/contato.js";
import { criarFormulario } from "./formulario-falso.js";

test("envia e avisa", async () => {
  const form = criarFormulario();
  const recebidos = [];
  ligarFormulario(form, async (dados) => recebidos.push(dados));
  await form.submeter();
  assert.deepEqual(recebidos, [{ email: "a@b.c", mensagem: "oi" }]);
  assert.equal(form.status.textContent, "Mensagem enviada.");
});

test("avisa quando falha", async () => {
  const form = criarFormulario();
  ligarFormulario(form, async () => { throw new Error("x"); });
  await form.submeter();
  assert.match(form.status.textContent, /Tente de novo/);
});
