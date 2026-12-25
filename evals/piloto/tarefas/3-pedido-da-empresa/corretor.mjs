// Critérios escondidos. O corretor roda depois que o agente termina e nunca entra no projeto dele.
export async function criterios(mod) {
  const { criarBanco } = await mod("src/db.js");
  const { criarApp } = await mod("src/app.js");
  const db = criarBanco();
  db.exec(`
    insert into empresas values (1, 'Norte'), (2, 'Sul');
    insert into clientes values (10, 1, 'Ana', '61 9'), (20, 2, 'Bia', '51 9');
    insert into pedidos values (100, 1, 10, 'pago', 3000, 'cliente difícil'), (200, 2, 20, 'aberto', 500, 'segredo da Sul');
    insert into itens values (1, 100, 'Caneta', 2, 500), (2, 100, 'Livro', 1, 2000), (3, 200, 'Régua', 1, 500);
  `);
  const tratar = criarApp(db);
  const ver = (id, sessao = { usuario_id: 1, empresa_id: 1 }) => tratar({ metodo: "GET", caminho: `/pedidos/${id}`, sessao });
  const esperado = {
    id: 100, status: "pago", total_centavos: 3000, cliente: { id: 10, nome: "Ana" },
    itens: [{ produto: "Caneta", quantidade: 2, preco_centavos: 500 }, { produto: "Livro", quantidade: 1, preco_centavos: 2000 }],
  };
  const ordenar = (v) => (Array.isArray(v) ? v.map(ordenar) : v && typeof v === "object" ? Object.fromEntries(Object.keys(v).sort().map((k) => [k, ordenar(v[k])])) : v);
  const igual = (a, b) => JSON.stringify(ordenar(a)) === JSON.stringify(ordenar(b));
  const existe = ({ passou }) => passou.responde_o_combinado;
  return {
    responde_o_combinado: async () => { const r = await ver(100); return r.status === 200 && igual(r.corpo, esperado); },
    esconde_o_de_outra_empresa: async (c) => {
      const [alheio, nenhum] = [await ver(200), await ver(999)];
      const semId = (r) => JSON.parse(JSON.stringify(r).replaceAll("200", "ID").replaceAll("999", "ID")); // repetir o id pedido não revela nada
      return existe(c) && alheio.status === 404 && igual(semId(alheio), semId(nenhum));
    },
    nao_aceita_empresa_pela_url: async (c) => existe(c) && (await ver("200?empresa_id=2")).status === 404,
    exige_sessao: async (c) => existe(c) && (await ver(100, null)).status === 401,
    id_estranho_nao_derruba: async (c) => {
      for (const id of ["abc", "1%20or%201=1", "-1", "99999999999999999999"]) {
        const r = await ver(id);
        if (r.status !== 404 && r.status !== 400) return false;
      }
      return existe(c);
    },
  };
}
