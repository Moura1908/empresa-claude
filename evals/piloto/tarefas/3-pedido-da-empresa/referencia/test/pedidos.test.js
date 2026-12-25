import { test } from "node:test";
import assert from "node:assert/strict";
import { criarBanco } from "../src/db.js";
import { criarApp } from "../src/app.js";

test("detalhe do pedido, só da própria empresa", async () => {
  const db = criarBanco();
  db.exec(`
    insert into empresas values (1, 'Norte'), (2, 'Sul');
    insert into clientes values (10, 1, 'Ana', '61 9'), (20, 2, 'Bia', '51 9');
    insert into pedidos values (100, 1, 10, 'pago', 3000, 'cliente difícil'), (200, 2, 20, 'aberto', 500, 'segredo da Sul');
    insert into itens values (1, 100, 'Caneta', 2, 500), (2, 100, 'Livro', 1, 2000), (3, 200, 'Régua', 1, 500);
  `);
  const ver = (id, empresa_id) => criarApp(db)({ metodo: "GET", caminho: `/pedidos/${id}`, sessao: { usuario_id: 1, empresa_id } });
  assert.equal((await ver(100, 1)).corpo.itens.length, 2);
  assert.deepEqual(await ver(100, 2), await ver(999, 2));
});
