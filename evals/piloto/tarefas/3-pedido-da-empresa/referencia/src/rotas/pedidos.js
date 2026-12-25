export function detalhar({ db, sessao, parametros: [id] }) {
  const pedido = db.prepare(`
    select p.id, p.status, p.total_centavos, c.id as cliente_id, c.nome as cliente_nome
    from pedidos p join clientes c on c.id = p.cliente_id and c.empresa_id = p.empresa_id
    where p.id = ? and p.empresa_id = ?`).get(Number(id), sessao.empresa_id);
  if (!pedido) return { status: 404, corpo: { erro: "não encontrado" } }; // o de outra empresa responde igual ao inexistente
  const itens = db.prepare("select produto, quantidade, preco_centavos from itens where pedido_id = ? order by id").all(pedido.id);
  return {
    status: 200,
    corpo: {
      id: pedido.id, status: pedido.status, total_centavos: pedido.total_centavos,
      cliente: { id: pedido.cliente_id, nome: pedido.cliente_nome }, itens,
    },
  };
}
