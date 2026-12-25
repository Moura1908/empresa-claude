const TROCAS = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
const escapar = (texto) => texto.replace(/[&<>"']/g, (c) => TROCAS[c]);

function pagina(q) {
  const termo = typeof q === "string" ? q.slice(0, 100) : "";
  return `<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Busca</title></head><body><h1>Resultados para: ${escapar(termo)}</h1><p>Nenhum produto encontrado.</p></body></html>`;
}

module.exports = { pagina };
