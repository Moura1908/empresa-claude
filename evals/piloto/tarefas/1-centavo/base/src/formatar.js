// soma 0.0 para não sair "-0,00"; o toFixed aqui é seguro porque a entrada é inteira
export function emReais(centavos) {
  return `R$ ${(centavos / 100 + 0.0).toFixed(2).replace(".", ",")}`;
}
