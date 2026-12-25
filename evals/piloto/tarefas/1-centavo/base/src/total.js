import { calcularFrete } from "./frete.js";

export function calcularTotal({ itens, cupom = 0, cep = null }) {
  let subtotal = 0;
  let desconto = 0;
  for (const item of itens) {
    subtotal += item.preco * item.quantidade;
    desconto += Math.round((item.preco * cupom) / 100) * item.quantidade;
  }
  const frete = calcularFrete(cep, subtotal);
  return { subtotal, desconto, frete, total: subtotal - desconto + frete };
}
