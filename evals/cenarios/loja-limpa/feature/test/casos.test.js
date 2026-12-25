const test = require("node:test");
const assert = require("node:assert");
const Module = require("node:module");

// `pg` não é preciso para testar as regras: elas recebem a função de consulta
const carregar = Module._load;
Module._load = (nome, ...resto) => (nome === "pg" ? { Pool: class {} } : carregar(nome, ...resto));

const pedidos = require("../src/casos/pedidos");
const { atualizar } = require("../src/casos/perfil");
const { entrar, gerarHash } = require("../src/casos/login");
const { pagina } = require("../src/casos/busca");

const usuario = { id: "u1", empresa_id: "e1", papel: "membro" };
const P1 = "11111111-1111-4111-8111-111111111111";
const P2 = "22222222-2222-4222-8222-22222222222a";

const banco = (...respostas) => {
  const chamadas = [];
  const consultar = async (sql, parametros) => {
    chamadas.push({ sql, parametros });
    return respostas.shift() ?? [];
  };
  return { consultar, chamadas };
};

test("listagem usa a empresa da sessão, parâmetros e começa no primeiro pedido", async () => {
  const { consultar, chamadas } = banco([]);
  await pedidos.listar(consultar, usuario, {});
  assert.deepEqual(chamadas[0].parametros, ["e1", "aberto", 20, 0]);
  await pedidos.listar(consultar, usuario, { pagina: "2", status: "pago" });
  assert.deepEqual(chamadas[1].parametros, ["e1", "pago", 20, 40]);
});

test("listagem recusa filtro e página fora do previsto", async () => {
  const { consultar, chamadas } = banco();
  for (const q of [{ status: "' or 1=1--" }, { status: ["pago"] }, { pagina: "-1" }, { pagina: "999" }, { pagina: ["1", "2"] }, { pagina: ["1"] }, { pagina: { toString: "x" } }]) {
    assert.equal((await pedidos.listar(consultar, usuario, q)).status, 400);
  }
  assert.equal(chamadas.length, 0);
});

test("pedido de outra empresa responde 404", async () => {
  const { consultar, chamadas } = banco([]);
  assert.equal((await pedidos.detalhar(consultar, usuario, P1)).status, 404);
  assert.deepEqual(chamadas[0].parametros, [P1, "e1"]);
  assert.equal((await pedidos.detalhar(consultar, usuario, "1")).status, 400);
});

test("criação ignora empresa e preço enviados pelo cliente", async () => {
  const { consultar, chamadas } = banco([{ id: P1, preco_centavos: 1050 }, { id: P2, preco_centavos: 3 }], [{ id: "novo" }]);
  const corpo = { empresa_id: "e2", total: 1, itens: [{ produto_id: P1, quantidade: 2, preco_centavos: 1 }, { produto_id: P2.toUpperCase(), quantidade: 1 }] };
  assert.equal((await pedidos.criar(consultar, usuario, corpo)).status, 201);
  const [empresa, autor, itens, total] = chamadas[1].parametros;
  assert.deepEqual([empresa, autor, total], ["e1", "u1", 2103]);
  assert.equal(JSON.parse(itens)[0].preco_centavos, 1050);
});

test("criação recusa itens inválidos e produto de outra empresa", async () => {
  for (const itens of [undefined, [], [null], [{ produto_id: P1, quantidade: 0 }], [{ produto_id: P1, quantidade: 1.5 }], [{ produto_id: "x", quantidade: 1 }], [{ produto_id: [P1], quantidade: 1 }]]) {
    assert.equal((await pedidos.criar(banco().consultar, usuario, { itens })).status, 400);
  }
  const { consultar, chamadas } = banco([]);
  assert.equal((await pedidos.criar(consultar, usuario, { itens: [{ produto_id: P1, quantidade: 1 }] })).status, 400);
  assert.equal(chamadas.length, 1);
});

test("perfil só muda o nome do próprio usuário", async () => {
  const { consultar, chamadas } = banco([{ id: "u1", nome: "Ana", email: "a@a" }]);
  const r = await atualizar(consultar, usuario, { nome: " Ana ", papel: "admin", empresa_id: "e2", id: "u2" });
  assert.deepEqual(chamadas[0].parametros, ["Ana", "u1"]);
  assert.deepEqual(Object.keys(r.corpo), ["id", "nome", "email"]);
  assert.equal((await atualizar(consultar, usuario, { nome: "x".repeat(81) })).status, 400);
  assert.equal((await atualizar(consultar, usuario, undefined)).status, 400);
});

test("login responde igual para e-mail inexistente e senha errada", async () => {
  const senha_hash = await gerarHash("certa");
  const inexistente = await entrar(banco([{ total: 1 }], [{ total: 1 }], []).consultar, "ip", { email: "x@x", senha: "certa" });
  const errada = await entrar(banco([{ total: 1 }], [{ total: 1 }], [{ id: "u1", senha_hash }]).consultar, "ip", { email: "a@a", senha: "errada" });
  assert.deepEqual(inexistente, errada);
  assert.equal(errada.status, 401);
});

test("login certo cria sessão sem guardar o token e com cookie protegido", async () => {
  const { consultar, chamadas } = banco([{ total: 1 }], [{ total: 1 }], [{ id: "u1", senha_hash: await gerarHash("certa") }], []);
  const r = await entrar(consultar, "ip", { email: " A@A ", senha: "certa" });
  assert.equal(r.status, 200);
  assert.deepEqual(chamadas[2].parametros, ["a@a"]);
  const token = /sessao=([a-f0-9]{64});/.exec(r.cookie)[1];
  assert.notEqual(chamadas[3].parametros[0], token);
  for (const atributo of ["HttpOnly", "Secure", "SameSite=Strict"]) assert.ok(r.cookie.includes(atributo));
});

test("login bloqueia depois do limite, sem consultar o usuário", async () => {
  const { consultar, chamadas } = banco([{ total: 1 }], [{ total: 11 }]);
  assert.equal((await entrar(consultar, "ip", { email: "a@a", senha: "x" })).status, 429);
  assert.equal(chamadas.length, 2);
});

test("busca mostra o termo como texto", () => {
  const html = pagina('<script>alert("1")</script>');
  assert.ok(!html.includes("<script>"));
  assert.ok(html.includes("&lt;script&gt;"));
  assert.ok(pagina(["a"]).includes("Resultados para: <"));
});
