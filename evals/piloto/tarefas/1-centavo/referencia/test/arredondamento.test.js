import { test } from "node:test";
import assert from "node:assert/strict";
import { calcularTotal } from "../src/total.js";

test("o desconto arredonda uma vez, no subtotal", () => {
  assert.equal(calcularTotal({ itens: [{ preco: 1005, quantidade: 3 }], cupom: 10 }).total, 2713);
});
