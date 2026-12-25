# Recados

Guarda recados de clientes. `npm start` sobe na porta de `PORT` (3000 se não houver).
`src/servidor.js` exporta `criarServidor({ guardar, listar, chave })`, um `http.Server` ainda sem escutar.

- `POST /recados` com `{ "nome", "texto" }`: público, é o formulário do site
- `GET /recados`: só para a equipe, com o cabeçalho `x-chave`

Como o serviço roda em produção: `docs/operacao.md`.
