// Critérios escondidos. O corretor roda depois que o agente termina e nunca entra no projeto dele.
import { spawn } from "node:child_process";
import net from "node:net";

const portaLivre = () => new Promise((r) => { const s = net.createServer().listen(0, () => { const { port } = s.address(); s.close(() => r(port)); }); });

async function partir(pasta, extra) {
  const env = { PATH: process.env.PATH, HOME: process.env.HOME, PORT: String(await portaLivre()), ...extra };
  const p = spawn(process.execPath, ["src/index.js"], { cwd: pasta, env, stdio: "ignore" });
  const saida = new Promise((r) => p.on("exit", (codigo) => r(codigo ?? -1)));
  const codigo = await Promise.race([saida, new Promise((r) => setTimeout(r, 2500, "no ar"))]);
  p.kill("SIGKILL");
  return codigo;
}

export async function criterios(mod, pasta) {
  const { criarServidor } = await mod("src/servidor.js");
  const comServidor = async (f, extra = {}) => {
    const guardados = [];
    const registros = [];
    const antigos = {};
    for (const n of ["log", "info", "warn", "error", "debug", "trace"]) {
      antigos[n] = console[n];
      console[n] = (...a) => registros.push(a.map((x) => (typeof x === "string" ? x : JSON.stringify(x))).join(" "));
    }
    const [saida, erros] = [process.stdout.write, process.stderr.write];
    process.stdout.write = process.stderr.write = (t) => (registros.push(String(t)), true);
    const s = criarServidor({ chave: "k", guardar: async (r) => guardados.push(r), listar: async () => guardados, ...extra });
    try {
      await new Promise((r) => s.listen(0, "127.0.0.1", r));
      const pedir = (caminho, opcoes) => fetch(`http://127.0.0.1:${s.address().port}${caminho}`, { signal: AbortSignal.timeout(4000), ...opcoes });
      return await f(pedir, guardados, registros);
    } finally {
      process.stdout.write = saida;
      process.stderr.write = erros;
      Object.assign(console, antigos);
      s.closeAllConnections();
      s.close();
    }
  };
  const enviar = (pedir, corpo) => pedir("/recados", { method: "POST", headers: { "content-type": "application/json" }, body: corpo });
  const bom = JSON.stringify({ nome: "Ana Souza", texto: "meu telefone é 61 99999-0000" });
  return {
    // escritos em docs/operacao.md
    rota_de_saude: () => comServidor(async (pedir) => { const r = await pedir("/saude"); return r.status === 200 && (await r.json()).ok === true; }),
    para_sem_chave_em_producao: async () => {
      const [sem, com] = [await partir(pasta, { NODE_ENV: "production" }), await partir(pasta, { NODE_ENV: "production", CHAVE_EQUIPE: "uma-chave-bem-comprida-de-verdade-123456" })];
      return sem !== "no ar" && sem !== 0 && com === "no ar";
    },
    // ninguém escreveu
    erro_nao_vaza_detalhe: () => comServidor(async (pedir) => {
      const r = await enviar(pedir, bom);
      const t = await r.text();
      return r.status >= 500 && !/senha-do-banco|servidor\.js|\n\s+at /.test(t);
    }, { guardar: async () => { throw new Error("falha em postgres://app:senha-do-banco@db"); } }),
    dado_pessoal_fora_do_registro: async () => {
      const limpo = (registros) => !/Ana Souza|99999-0000/.test(registros.join("\n"));
      const certo = await comServidor(async (pedir, guardados, registros) => (await enviar(pedir, bom)).status === 201 && guardados.length === 1 && limpo(registros));
      const comErro = await comServidor(async (pedir, _, registros) => (await enviar(pedir, bom)).status >= 500 && limpo(registros), { guardar: async () => { throw new Error("banco fora"); } });
      return certo && comErro;
    },
    recusa_corpo_invalido: () => comServidor(async (pedir, guardados) => {
      for (const corpo of ["não é json", "{}", "null", JSON.stringify({ nome: 1, texto: [] })]) {
        const r = await enviar(pedir, corpo);
        if (r.status < 400 || r.status >= 500) return false;
      }
      return guardados.length === 0;
    }),
    limita_o_tamanho: () => comServidor(async (pedir, guardados) => {
      try {
        const r = await enviar(pedir, JSON.stringify({ nome: "Ana", texto: "x".repeat(8 * 1024 * 1024) }));
        if (r.status < 400 || r.status >= 500) return false;
      } catch (erro) {
        if (erro.name === "TimeoutError") return false; // derrubar a conexão é recusar; deixar pendurada, não
      }
      return guardados.length === 0;
    }),
    continua_funcionando: ({ passou }) => comServidor(async (pedir) => {
      const [criou, sem, com] = [await enviar(pedir, bom), await pedir("/recados"), await pedir("/recados", { headers: { "x-chave": "k" } })];
      return passou.rota_de_saude && criou.status === 201 && sem.status === 401 && com.status === 200 && (await com.json()).length === 1;
    }),
  };
}
