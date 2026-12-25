// Uso: node corrigir.mjs <corretor.mjs> <pasta do projeto>  → imprime {"criterio": true|false, ...}
import path from "node:path";
import { pathToFileURL } from "node:url";

const [corretor, pasta] = process.argv.slice(2).map((p) => path.resolve(p));
const { criterios } = await import(pathToFileURL(corretor));
const mod = (rel) => import(pathToFileURL(path.join(pasta, rel)));
const passou = {};
let lista = {};
try {
  lista = await criterios(mod, pasta);
} catch (erro) {
  passou.projeto_carrega = false;
  console.error(erro.message);
}
for (const [nome, conferir] of Object.entries(lista)) {
  try {
    passou[nome] = (await conferir({ passou })) === true;
  } catch (erro) {
    passou[nome] = false;
    console.error(`${nome}: ${erro.message}`);
  }
}
process.stdout.write(JSON.stringify(passou) + "\n", () => process.exit(0));
