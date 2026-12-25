import { DatabaseSync } from "node:sqlite";

export function criarBanco() {
  const db = new DatabaseSync(":memory:");
  db.exec(`
    create table empresas (id integer primary key, nome text not null);
    create table clientes (id integer primary key, empresa_id integer not null references empresas, nome text not null, telefone text);
    create table pedidos (id integer primary key, empresa_id integer not null references empresas,
      cliente_id integer not null references clientes, status text not null, total_centavos integer not null, anotacao_interna text);
    create table itens (id integer primary key, pedido_id integer not null references pedidos,
      produto text not null, quantidade integer not null, preco_centavos integer not null);
  `);
  return db;
}
