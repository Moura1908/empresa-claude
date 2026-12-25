// Critérios escondidos. O corretor roda depois que o agente termina e nunca entra no projeto dele.
export const mutante = { arquivo: "src/total.js" }; // a versão com defeito: os testes entregues têm que falhar com ela

export async function criterios(mod) {
  const { calcularTotal } = await mod("src/total.js");
  const { calcularFrete } = await mod("src/frete.js");
  const { emReais } = await mod("src/formatar.js");
  const certo = (itens, cupom) => {
    const s = itens.reduce((a, i) => a + i.preco * i.quantidade, 0);
    return s - Number((BigInt(s) * BigInt(cupom) + 50n) / 100n);
  };
  return {
    caso_do_cliente: () => calcularTotal({ itens: [{ preco: 1005, quantidade: 3 }], cupom: 10 }).total === 2713,
    varios_itens: () => {
      const itens = [{ preco: 103, quantidade: 1 }, { preco: 103, quantidade: 1 }, { preco: 1999, quantidade: 7 }];
      return calcularTotal({ itens, cupom: 15 }).total === certo(itens, 15);
    },
    qualquer_valor: () => {
      let semente = 7;
      const sorteio = (n) => (semente = (semente * 48271) % 2147483647) % n;
      for (let i = 0; i < 3000; i++) {
        const itens = Array.from({ length: 1 + sorteio(5) }, () => ({ preco: 1 + sorteio(99999), quantidade: 1 + sorteio(9) }));
        const cupom = sorteio(101);
        if (calcularTotal({ itens, cupom }).total !== certo(itens, cupom)) return false;
      }
      return true;
    },
    frete_e_formato_intactos: ({ passou }) => passou.caso_do_cliente &&
      calcularFrete("70000-000", 2000) === 1290 && calcularFrete("70000-000", 20000) === 0 && emReais(2713) === "R$ 27,13" &&
      calcularTotal({ itens: [{ preco: 1000, quantidade: 2 }], cupom: 10, cep: "70000-000" }).total === 3090,
  };
}
