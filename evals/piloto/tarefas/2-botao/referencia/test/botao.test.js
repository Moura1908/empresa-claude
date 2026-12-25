import { test } from "node:test";
import assert from "node:assert/strict";
import { ligarFormulario } from "../public/contato.js";
import { criarFormulario } from "./formulario-falso.js";

test("botão trava durante o envio e volta mesmo com erro", async () => {
  const form = criarFormulario("Send");
  let falhar;
  ligarFormulario(form, () => new Promise((_, r) => (falhar = r)));
  const fim = form.submeter();
  assert.equal(form.botao.disabled, true);
  assert.equal(form.botao.textContent, "Enviando…");
  falhar(new Error("x"));
  await fim;
  assert.equal(form.botao.disabled, false);
  assert.equal(form.botao.textContent, "Send");
});
