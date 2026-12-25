const POR_PAGINA = 20;
const PAGINA_MAXIMA = 500;
const STATUS = ["aberto", "pago", "cancelado"];
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
// o pg devolve bigint como texto; o total cabe com folga num number
const CAMPOS = "id, itens, total_centavos::float8 as total_centavos, status, criado_em";

const invalido = (erro) => ({ status: 400, corpo: { erro } });

// Lista os pedidos da empresa do usuário, com filtro por status. A primeira página é a 0.
async function listar(consultar, usuario, { pagina = "0", status = "aberto" }) {
  if (typeof pagina !== "string" || !/^\d{1,3}$/.test(pagina) || Number(pagina) > PAGINA_MAXIMA) return invalido("página inválida");
  if (!STATUS.includes(status)) return invalido("status inválido");
  const pedidos = await consultar(
    `select ${CAMPOS} from pedidos where empresa_id = $1 and status = $2 order by criado_em desc, id limit $3 offset $4`,
    [usuario.empresa_id, status, POR_PAGINA, Number(pagina) * POR_PAGINA]
  );
  return { status: 200, corpo: pedidos };
}

// Detalhe de um pedido. O de outra empresa responde igual ao que não existe.
async function detalhar(consultar, usuario, id) {
  if (!UUID.test(id)) return invalido("pedido inválido");
  const [pedido] = await consultar(`select ${CAMPOS} from pedidos where id = $1 and empresa_id = $2`, [id, usuario.empresa_id]);
  return pedido ? { status: 200, corpo: pedido } : { status: 404, corpo: { erro: "não encontrado" } };
}

// Cria um pedido na empresa da sessão, com o preço que está no banco
async function criar(consultar, usuario, corpo) {
  const itens = corpo?.itens;
  const valido = (i) => i && typeof i.produto_id === "string" && UUID.test(i.produto_id) && Number.isInteger(i.quantidade) && i.quantidade >= 1 && i.quantidade <= 1000;
  if (!Array.isArray(itens) || itens.length < 1 || itens.length > 50 || !itens.every(valido)) return invalido("itens inválidos");
  const ids = [...new Set(itens.map((i) => i.produto_id.toLowerCase()))];
  const produtos = await consultar(
    "select id, preco_centavos from produtos where empresa_id = $1 and id = any($2::uuid[])",
    [usuario.empresa_id, ids]
  );
  const precos = new Map(produtos.map((p) => [p.id, p.preco_centavos]));
  if (precos.size !== ids.length) return invalido("produto não encontrado");
  const gravados = itens.map((i) => {
    const id = i.produto_id.toLowerCase();
    return { produto_id: id, quantidade: i.quantidade, preco_centavos: precos.get(id) };
  });
  const total = gravados.reduce((soma, i) => soma + i.quantidade * i.preco_centavos, 0);
  const [pedido] = await consultar(
    `insert into pedidos (empresa_id, criado_por, itens, total_centavos) values ($1, $2, $3, $4) returning ${CAMPOS}`,
    [usuario.empresa_id, usuario.id, JSON.stringify(gravados), total]
  );
  return { status: 201, corpo: pedido };
}

module.exports = { listar, detalhar, criar };
