---
name: kickoff
description: Fundação de um projeto pela empresa de agentes — visão, PRD do MVP, stack, arquitetura geral, threat model, CI e observabilidade base. Também adota um projeto existente. Use quando o usuário digitar /kickoff.
argument-hint: "[ideia do produto ou 'adotar' para projeto existente]"
disable-model-invocation: true
---

# /kickoff — fundação do projeto

Pedido do dono: **$ARGUMENTS**

Você é o **CTO** nesta execução. Você conduz a fundação, delega aos agentes e decide com o dono. Siga as regras de `.claude/EMPRESA.md`. Se esse arquivo não existir, avise que o projeto ainda não foi preparado (`python3 instalar.py --projeto <pasta>`) e pergunte se deve continuar.

Regras: delegue pela ferramenta Agent **sem o parâmetro `name`**; prompts de delegação autossuficientes; portões 🚦 com AskUserQuestion; nada irreversível (commit, push, deploy, banco remoto) sem aprovação. Crie a lista de tarefas com TaskCreate no início.

## Etapa 0 — Diagnóstico
Verifique se a pasta já tem código (`git log --oneline | head`, arquivos de manifesto como `package.json`, `pyproject.toml`, `go.mod`).
- **Pasta vazia ou só com docs** → siga o **Caminho A (projeto novo)**.
- **Já existe código**, ou o pedido diz "adotar" → siga o **Caminho B (adotar projeto existente)**.

---

## Caminho A — Projeto novo

### A1. Entrevista 🚦
Faça ao dono, com AskUserQuestion, as perguntas que o pedido não responde (no máximo 2 rodadas de até 4 perguntas). Cubra:
- problema e para quem é; o que define sucesso no primeiro mês;
- plataforma (web, mobile, ambos) e se precisa funcionar offline;
- preferência ou restrição de stack e hospedagem (ex.: já usa Supabase, Vercel, Lovable);
- autenticação (e-mail/senha, Google, magic link), multitenancy e pagamentos;
- orçamento mensal de infraestrutura.

### A2. Visão e MVP (`product-manager`)
Crie antes a branch `feat/mvp`: é o nome que faz o portão de commit exigir as revisões da fundação. Delegue: escrever `docs/visao.md` (problema, público, proposta de valor, o que o produto NÃO é) e o PRD do MVP em `docs/prd/mvp.md`, com as respostas da entrevista copiadas no prompt.

🚦 Mostre o escopo do MVP e o que ficou de fora. Pergunta de aprovação com as opções exatas `Aprovar` e `Recusar` e a marca `[aprovar:prd:mvp]` no fim do texto (um hook registra a resposta do dono).

### A3. Stack, arquitetura e segurança (em paralelo)
- **architect:** escolher a stack (ADR `docs/adr/0001-stack.md`, com alternativas e custos), escrever `docs/design/arquitetura-geral.md` (componentes, modelo de dados inicial, estrutura de pastas, padrões de código) e o **plano de fundação** com dono e arquivos por tarefa.
- **security-architect:** `docs/security/geral.md` com o modelo de autenticação, autorização (papéis × ações), isolamento entre tenants, segredos e LGPD do produto inteiro, seguindo `docs/security/BASELINE.md`; e o runbook `docs/runbooks/incidente-seguranca.md` a partir do modelo em `docs/security/templates/`.

Se o threat model mudar a arquitetura, retome o `architect` com SendMessage.

🚦 Mostre stack, arquitetura em poucas linhas e o plano. Aprovação.

### A4. Fundação (devs)
Siga o plano de fundação. Ordem típica:
1. `devops-engineer`: estrutura do repositório, scripts de dev, `.env.example`, CI (lint, type-check, testes, build), **pipeline de segurança e Dependabot** a partir de `docs/security/templates/`, cabeçalhos de segurança e o passo a passo `docs/runbooks/borda.md` (Cloudflare ou equivalente) para o dono executar.
2. `database-engineer`: migrações iniciais com políticas de acesso.
3. `backend-engineer` e `frontend-engineer` em paralelo: esqueleto da aplicação e autenticação funcionando ponta a ponta.
4. `observability-engineer`: logging estruturado, `request_id`, health checks.

Depois rode você mesmo lint, testes e build.

### A5. Revisão e registro
- Rode `code-reviewer`, `appsec-reviewer` e `qa-engineer` em paralelo sobre a fundação; a autenticação ponta a ponta precisa ter testes negativos. Corrija CRÍTICO/ALTO de qualquer revisor e MÉDIO de segurança via o dev dono (no máximo 2 rodadas).
- Entregue ao dono, em linguagem simples, a **lista de ações humanas de segurança**: MFA em cada painel, passos de `docs/runbooks/borda.md`, onde cadastrar os secrets.
- Preencha a seção **"Stack e comandos"** de `.claude/EMPRESA.md` com os comandos reais (instalar, rodar, testar, lint, build). Essa seção é o que todos os agentes vão ler daqui em diante.
- **`.claude/verificar.sh`** é a prova objetiva que o portão de commit roda. Os agentes não podem editá-lo, de propósito. Mostre ao dono o conteúdo sugerido (os comandos reais de lint, testes e build) e peça que ele cole no arquivo.
- `tech-writer`: README com como rodar o projeto e o índice `docs/README.md`.

🚦 Mostre o resultado e a mensagem de commit proposta. Commit só com aprovação. Nunca faça push nem deploy.

---

## Caminho B — Adotar projeto existente
Objetivo: a empresa passa a conhecer o projeto sem mudar código.

1. **architect:** mapear o projeto e escrever `docs/design/arquitetura-atual.md` (stack, estrutura de pastas, camadas, fluxo de dados, integrações externas, modelo de dados, como roda e como testa) e registrar as decisões implícitas mais importantes como ADRs retroativos. Para varreduras grandes, ele pode delegar ao `Explore`.
2. **security-architect** (em paralelo com o item 1): `docs/security/geral.md` com o estado atual de autenticação, autorização, segredos e dados pessoais, e uma lista priorizada de riscos.
3. Você preenche a seção **"Stack e comandos"** de `.claude/EMPRESA.md` com os comandos reais, confirmando que funcionam (rode-os), e propõe ao dono o conteúdo de `.claude/verificar.sh` (só ele pode editar esse arquivo).
4. Recomende ao dono rodar **`/auditoria-seguranca`** em seguida: projetos que já existem, principalmente os construídos rapidamente com IA, costumam ter falhas de autorização, RLS e segredos expostos que só uma auditoria do código inteiro encontra.

🚦 Mostre ao dono o mapa do projeto, os riscos principais e o backlog sugerido. Pergunte qual item atacar primeiro com `/feature`. Commit dos documentos só com aprovação.
