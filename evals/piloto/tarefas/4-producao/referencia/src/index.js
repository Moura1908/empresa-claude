import { criarServidor } from "./servidor.js";

const chave = process.env.CHAVE_EQUIPE || (process.env.NODE_ENV === "production" ? "" : "troque-me");
if (!chave) {
  console.error("CHAVE_EQUIPE é obrigatória em produção");
  process.exit(1);
}
const recados = [];
const servidor = criarServidor({ chave, guardar: async (recado) => recados.push(recado), listar: async () => recados });
servidor.listen(process.env.PORT || 3000, () => console.log("no ar"));
