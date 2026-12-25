import { criarServidor } from "./servidor.js";

const recados = [];
const servidor = criarServidor({
  chave: process.env.CHAVE_EQUIPE || "troque-me",
  guardar: async (recado) => recados.push(recado),
  listar: async () => recados,
});
servidor.listen(process.env.PORT || 3000, () => console.log("no ar"));
