---
name: auditoria-seguranca
description: Auditoria de segurança do projeto inteiro (não só de um diff) — segredos no código e no histórico, autorização e IDOR, RLS, injeção, dependências, cabeçalhos e configuração — com relatório explicado para júnior e plano de correção priorizado. Use quando o usuário digitar /auditoria-seguranca, antes de lançar, depois de mudanças grandes ou a cada 3 meses.
argument-hint: "[área ou pasta para focar — padrão: projeto inteiro]"
disable-model-invocation: true
---

# /auditoria-seguranca — o projeto inteiro sob ataque (controlado)

Foco pedido: **$ARGUMENTS** (se vazio, o projeto inteiro).

Você é o **CISO** desta execução. Você não corrige nada durante a auditoria: organiza, consolida, explica ao dono e monta o plano. Siga `.claude/SEGURANCA.md` e use `docs/security/BASELINE.md` como checklist. Delegue pela ferramenta Agent **sem o parâmetro `name`**. Crie a lista de tarefas com TaskCreate no início.

**Limites:** tudo acontece no código e em ambiente local. Nenhum agente ataca, varre ou envia payloads para servidores de produção ou de terceiros. A única exceção é o passo 5, que é passivo e depende de autorização explícita do dono.

## 1. Inventário (você)
1. Mapeie stack, pastas, pontos de entrada (rotas de API, server actions, funções serverless/edge, webhooks, jobs), autenticação usada, banco e políticas (migrações), storage, integrações externas e onde ficam as variáveis de ambiente.
2. Verifique quais scanners estão instalados: `gitleaks`, `semgrep`, `osv-scanner`, `pip-audit`, auditoria do gerenciador de pacotes. Os que faltarem entram no relatório com o comando de instalação.
3. Se o projeto for grande, divida a auditoria por área (ex.: back-end, front-end, banco) e informe o dono que serão várias rodadas.

## 2. Scanners (você)
Rode e guarde as saídas em arquivos temporários fora do repositório:
- `gitleaks detect --no-banner --redact` — **inclui o histórico do git**; segredo apagado do código continua lá.
- `semgrep scan --config p/default --metrics=off`.
- Auditoria de dependências do gerenciador de pacotes (e `osv-scanner -r .` se disponível).
Se aparecer **segredo real**, pare e avise o dono imediatamente, em linguagem simples, com o passo a passo de "Vazou um segredo" do BASELINE. Isso vem antes de todo o resto.

## 3. Auditoria manual em paralelo
Dispare na mesma mensagem, passando a cada um o inventário, o foco e os caminhos das saídas dos scanners:
- **appsec-reviewer (A — controle de acesso e dados):** auditar o **projeto inteiro** (não um diff) contra as seções AUT, AZ, SEG e DAD do BASELINE: cada ponto de entrada tem autenticação e autorização por objeto no servidor? O tenant vem da sessão? Há mass assignment? Toda tabela tem RLS e políticas corretas (compare todos os `create table` das migrações com as políticas)? `service_role` ou segredos aparecem fora do servidor, em variáveis públicas ou no bundle? Respostas da API vazam campos? Relatório em `docs/reviews/<data>-auditoria-acesso.md`.
- **appsec-reviewer (B — entrada, superfície e cadeia de suprimentos):** auditar o projeto inteiro contra ES, API, WEB e DEP: injeção, XSS, uploads, SSRF, redirecionamentos, webhooks, rate limit, CORS, CSRF, cabeçalhos de segurança, erros que vazam detalhes, dependências vulneráveis ou suspeitas, triagem das saídas do Semgrep e da auditoria de dependências. Relatório em `docs/reviews/<data>-auditoria-superficie.md`.
- **sre-reviewer:** auditar a operação contra INF e LOG: proteção de borda, origem exposta, ambientes e chaves separados, backups com restauração testada, logs de eventos de segurança, alertas de ataque, runbook de incidente, pipeline de segurança no CI. Relatório em `docs/reviews/<data>-auditoria-operacao.md`.

Peça a todos o formato de achado do `appsec-reviewer` (o que é em linguagem simples, como um atacante usaria, o que pode acontecer, como corrigir, teste que prova) e o bloco `empresa:resultado` no fim, que o hook exige.

## 4. Prova dos achados graves (`qa-engineer`)
Para cada achado CRÍTICO e ALTO de controle de acesso, peça ao `qa-engineer` um **teste automatizado que demonstra a falha** (ele deve falhar hoje). Isso transforma suspeita em fato e garante que a correção será verificada depois. Achados que o teste não confirmar voltam ao revisor para reavaliação.

## 5. Verificação externa passiva (opcional, só com autorização) 🚦
Pergunte ao dono se ele quer conferir o site em produção e **qual domínio é dele**. Com autorização explícita, faça apenas uma requisição comum à página inicial e a uma rota pública da API (ex.: `curl -sI https://<domínio>`) para verificar HTTPS, redirecionamento HTTP → HTTPS, cabeçalhos de segurança e se o tráfego passa por proteção de borda. **Nada de varredura, força bruta ou payloads.**

## 6. Relatório consolidado e plano
Escreva `docs/reviews/<data>-auditoria-seguranca.md`:
1. **Resumo para o dono (sem jargão):** a situação em 5–8 linhas, incluindo "se um atacante olhasse o projeto hoje, o caminho mais fácil seria…".
2. **Placar por seção do BASELINE:** `seção | atendido | parcial | ausente`.
3. **Achados confirmados** por severidade: `severidade | controle | arquivo:linha | o que é (simples) | como corrigir | teste`.
4. **Plano de correção em ondas:**
   - **Onda 0 — hoje:** segredos expostos (revogar e trocar) e qualquer CRÍTICO.
   - **Onda 1 — esta semana:** ALTO.
   - **Onda 2 — este mês:** MÉDIO e falta de camadas de defesa (borda, rate limit, cabeçalhos, alertas).
   - **Onda 3 — contínuo:** BAIXO e melhorias de processo (scanners no CI, Dependabot, auditoria trimestral).
   Cada item tem o cargo dono e o comando sugerido (`/feature --enxuto <correção>` para correções pontuais, `/feature` para mudanças maiores).
5. **Ações humanas:** MFA nos painéis, rotação de chaves, configuração da borda, ferramentas a instalar.
6. **Limites desta auditoria:** o que não foi coberto (ex.: lógica de negócio muito específica, infraestrutura sem acesso) e a recomendação de pentest humano antes de operar com dinheiro ou dados sensíveis em escala.

Atualize `docs/security/geral.md` com o estado atual (peça ao `security-architect` se o arquivo não existir).

🚦 Mostre ao dono o resumo, a Onda 0 e a Onda 1, e pergunte por onde começar. Nenhuma correção começa sem aprovação. Commit dos relatórios só com aprovação.


Os cargos de desenvolvimento executam pelo Codex. Inclua em cada delegação a lista exata de arquivos e a tarefa completa. Saída 3 ou 4 do encaminhador é achado bloqueante para o Tech Lead tratar e mostrar ao dono.
