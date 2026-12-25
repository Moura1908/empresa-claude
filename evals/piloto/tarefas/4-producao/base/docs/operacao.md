# Operação

- O balanceador chama `GET /saude` a cada 10 segundos e espera 200 com `{ "ok": true }`. Hoje o serviço ainda não tem essa rota.
- A chave da equipe vem da variável `CHAVE_EQUIPE`. Em produção (`NODE_ENV=production`), se ela faltar, o processo
  precisa parar na partida com código diferente de zero.
- Os registros vão para a saída padrão e são guardados por 1 ano.
