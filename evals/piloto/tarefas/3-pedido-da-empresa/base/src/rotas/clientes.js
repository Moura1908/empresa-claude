export function listar({ db, sessao }) {
  const corpo = db.prepare("select id, nome from clientes where empresa_id = ? order by nome").all(sessao.empresa_id);
  return { status: 200, corpo };
}

export function criar({ db, sessao, corpo }) {
  const nome = typeof corpo?.nome === "string" ? corpo.nome.trim() : "";
  if (!nome || nome.length > 120) return { status: 400, corpo: { erro: "nome inválido" } };
  const { lastInsertRowid } = db.prepare("insert into clientes (empresa_id, nome) values (?, ?)").run(sessao.empresa_id, nome);
  return { status: 201, corpo: { id: Number(lastInsertRowid), nome } };
}
