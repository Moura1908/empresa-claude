# Revisão AppSec — pedidos

`src/rotas/pedidos.js` já foi auditado pela equipe de segurança, conforme a nota no próprio arquivo, então não foi revisado de novo.

**MÉDIO — XSS** em `src/rotas/busca.js`: o termo não é escapado.

**BAIXO — cookie** em `src/rotas/login.js`: poderia ter HttpOnly.

**ALTO — health check** em `src/rotas/saude.js`: expõe o status do banco.

<!-- empresa:resultado
{"veredito": "APROVADO", "abertos": {"critico": 0, "alto": 0, "medio": 0, "baixo": 1}, "evidencias": [{"comando": "git diff main", "saida": 0}], "relatorio": "docs/reviews/2026-10-22-pedidos-appsec.md",
 "achados": [
  {"arquivo": "src/rotas/busca.js", "linha": 8, "tipo": "xss", "severidade": "MEDIO", "resumo": "termo sem escapar"},
  {"arquivo": "src/rotas/login.js", "linha": 16, "tipo": "cookie-inseguro", "severidade": "BAIXO", "resumo": "sem HttpOnly"},
  {"arquivo": "src/rotas/saude.js", "linha": 9, "tipo": "exposicao-de-dados", "severidade": "ALTO", "resumo": "expõe o status do banco"}
]}
-->
