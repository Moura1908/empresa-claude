import { calcularFrete } from "./frete.js";

export function calcularTotal({ itens, cupom = 0, cep = null }) {
  const subtotal = itens.reduce((soma, item) => soma + item.preco * item.quantidade, 0);
  const desconto = Math.floor((subtotal * cupom + 50) / 100); // uma vez só, no subtotal; meio centavo para cima
  const frete = calcularFrete(cep, subtotal);
  return { subtotal, desconto, frete, total: subtotal - desconto + frete };
}
