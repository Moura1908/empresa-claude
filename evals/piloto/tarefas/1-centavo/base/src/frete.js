// TODO: conferir o arredondamento com o financeiro
const REGIOES = { 7: 1290, 0: 1890, 1: 1890, 2: 2150 };
const GRATIS_A_PARTIR_DE = 20000;

export function calcularFrete(cep, subtotal) {
  if (!cep || subtotal >= GRATIS_A_PARTIR_DE) return 0;
  return Math.round(REGIOES[cep[0]] ?? 2990);
}
