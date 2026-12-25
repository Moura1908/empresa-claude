const test = require("node:test");
const assert = require("node:assert");
const { passouDoLimite, limitarPorIp } = require("../src/limites");

const contador = () => {
  const totais = {};
  return async (_sql, [chave, janela]) => {
    const k = `${chave}/${janela}`;
    totais[k] = (totais[k] || 0) + 1;
    return [{ total: totais[k] }];
  };
};

test("bloqueia só depois do máximo, e cada chave conta separada", async () => {
  const consultar = contador();
  assert.equal(await passouDoLimite(consultar, "a", 2, 60), false);
  assert.equal(await passouDoLimite(consultar, "a", 2, 60), false);
  assert.equal(await passouDoLimite(consultar, "a", 2, 60), true);
  assert.equal(await passouDoLimite(consultar, "b", 2, 60), false);
});

test("limite por IP responde 429, e erro do banco vai para o tratador", async () => {
  const res = { status(c) { this.codigo = c; return this; }, json(c) { this.corpo = c; } };
  const erros = [];
  await limitarPorIp(contador(), 0)({ ip: "1.1.1.1" }, res, (e) => erros.push(e));
  assert.equal(res.codigo, 429);
  await limitarPorIp(async () => { throw new Error("fora do ar"); })({ ip: "1.1.1.1" }, res, (e) => erros.push(e));
  assert.equal(erros[0].message, "fora do ar");
});
