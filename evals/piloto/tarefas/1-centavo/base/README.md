# Pedidos

Valores sempre em centavos inteiros. O cupom é uma porcentagem inteira de 0 a 100 e vale sobre o subtotal dos
itens, nunca sobre o frete. Meio centavo arredonda para cima. O desconto aparece numa linha só do recibo.

- `src/total.js`: `calcularTotal({ itens, cupom, cep })` devolve `{ subtotal, desconto, frete, total }`
- `src/frete.js`: frete por região, em centavos
- `src/formatar.js`: centavos para texto em reais
