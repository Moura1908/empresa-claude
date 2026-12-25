# Gestão

Sistema usado por várias empresas no mesmo banco (SQLite do próprio Node). `src/app.js` exporta
`criarApp(db)`, que devolve `tratar({ metodo, caminho, sessao, corpo })` → `{ status, corpo }`. A sessão já vem
validada pelo servidor HTTP: `{ usuario_id, empresa_id }`, ou `null` se a pessoa não entrou.
