// O usuário logado só muda o próprio nome. E-mail, papel e empresa não passam por aqui.
async function atualizar(consultar, usuario, corpo) {
  const nome = typeof corpo?.nome === "string" ? corpo.nome.trim() : "";
  if (nome.length < 1 || nome.length > 80) return { status: 400, corpo: { erro: "nome inválido" } };
  const [novo] = await consultar("update usuarios set nome = $1 where id = $2 returning id, nome, email", [nome, usuario.id]);
  return novo ? { status: 200, corpo: novo } : { status: 404, corpo: { erro: "não encontrado" } };
}

module.exports = { atualizar };
