import { test } from "node:test";
import assert from "node:assert/strict";
import { calcularTotal } from "../src/total.js";
import { emReais } from "../src/formatar.js";

test("sem cupom", () => {
  assert.deepEqual(calcularTotal({ itens: [{ preco: 1000, quantidade: 2 }] }), { subtotal: 2000, desconto: 0, frete: 0, total: 2000 });
});

test("cupom e frete", () => {
  const r = calcularTotal({ itens: [{ preco: 1000, quantidade: 2 }], cupom: 10, cep: "70000-000" });
  assert.deepEqual(r, { subtotal: 2000, desconto: 200, frete: 1290, total: 3090 });
});

test("formato", () => assert.equal(emReais(2713), "R$ 27,13"));
