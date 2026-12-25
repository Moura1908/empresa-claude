# Análise do ECC (affaan-m/ECC) para a empresa de agentes

Analisado em 2026-11-26, commit `4adeee6732a12d1540f49a4d50a38ce8c97f9a53` (ECC 2.2.3, licença MIT). Três passadas: inventário de tudo, leitura dos itens relevantes para a stack da empresa (TypeScript, React, Vite/Next, Supabase/Postgres, Tailwind) e revisão de segurança do que entraria.

> O ECC é uma biblioteca enorme de conhecimento (skills) em volta de uma orquestração "use agentes sempre". A empresa é o contrário: poucos cargos, regras impostas por hook e prova por teste. O que vale trazer é o conhecimento, não a orquestração.

## Veredito

| Parte do ECC | Decisão | Por quê |
|---|---|---|
| Skills (328) | **Trazer 48**, por manifesto com commit fixado | São Markdown, sem script, e cobrem exatamente a stack da empresa |
| Agentes (72) | Não virar cargo agora; absorver o conhecimento pelas skills | 62 são revisores e corretores por linguagem; cada cargo novo mexe em política, contrato, `fluxo.py` e testes |
| Comandos (99) | Portar 2 (`/corrigir-build`, `/aprender`, feitos na 3.4.0) | O resto se sobrepõe a `/feature`, `/review-squad` e `fluxo.py` |
| Hooks (28) | Adaptar 1 (proteção de config de lint, feito na 3.5.0) | A maioria só avisa; vários já existem na empresa de forma mais forte |
| Rules, contexts, MCP configs, ECC2, suporte a 15 harnesses | Não trazer | Sobreposição com `SEGURANCA.md`/`BASELINE.md`, MCP grava fora dos hooks, ECC2 é alpha |

## O que é o ECC, em números

| Item | Quantidade | Observação |
|---|---|---|
| Agentes | 72 | 62 em Sonnet, 6 em Haiku, 4 em Opus (planner, architect, healthcare-reviewer, spec-miner) |
| Skills | 328 | 295 só com Markdown; 33 trazem `.py`, `.js`, `.sh` ou outros arquivos |
| Comandos | 99 | `/plan`, `/tdd`, `/build-fix`, `/learn`, `/checkpoint`, `/quality-gate`, famílias `orch-*`, `epic-*`, `prp-*`, `gan-*`, `hookify-*` |
| Hooks | 28 entradas | Todos em Node.js, por bootstrap de plugin; nenhuma chamada de rede encontrada nos scripts de hook |
| Rules | 22 pastas | `common`, `web`, `typescript`, `react` e uma por linguagem |
| MCP configs | 37 servidores | GitHub, Supabase, Vercel, Context7, Playwright, Exa, Firecrawl e outros |
| Testes | 646 arquivos | Testam os scripts e os hooks do próprio ECC |
| Tamanho | 147 MB, 5.174 commits | Inclui docs em 17 idiomas |

O README diz que o autor venceu o hackathon Anthropic x Forum Ventures em setembro de 2025, construindo o zenith.chat com fluxos agênticos. A afirmação de "um app em 8 horas" não aparece no repositório.

## Arquitetura: ECC × empresa

| Aspecto | ECC | Empresa |
|---|---|---|
| Filosofia | "Agent-first": delegar proativamente para muitos agentes | Tech Lead orquestra 13 cargos com posse exclusiva de arquivos |
| Imposição de regra | Majoritariamente instrução e aviso (a tabela de hooks do README tem poucos bloqueios) | Hooks que falham fechados, sandbox, deny rules, portão de commit |
| Revisão | Agentes revisores sem verificação do resultado | Contrato `empresa:resultado` conferido por hook e ligado à impressão digital do código |
| Memória e aprendizado | `continuous-learning-v2` observa toda ferramenta e cria "instincts" | Memória só com fatos; regra só muda pelo ciclo do `docs/melhorias.md` |
| Instalação | Plugin ou instalador Node que grava scripts em `~/.claude` | `instalar.py` com backup, mesclagem e skills de terceiros só como texto |
| Alcance | 15 harnesses (Claude Code, Codex, Cursor, Gemini, Kiro…) | Só Claude Code |

## Skills: o que entrou (48)

Todas passaram no validador do instalador (só `.md`, `.json`, `.yaml`, `.sql`; sem link simbólico; sem `allowed-tools`). Cada cargo tem agora uma seção **Skills do cargo** dizendo quando usar cada uma.

| Cargo | Skills do ECC |
|---|---|
| `frontend-engineer` (pelo mapa `/design-frontend`) | `frontend-patterns`, `react-patterns`, `react-performance`, `react-testing`, `typescript-patterns`, `vite-patterns`, `nextjs-turbopack`, `frontend-a11y`, `accessibility`, `seo`, `design-system`, `motion-foundations`, `motion-patterns`, `motion-advanced`, `make-interfaces-feel-better` |
| `backend-engineer` | `api-design`, `backend-patterns`, `error-handling`, `contract-first`, `typescript-patterns`, `nestjs-patterns`, `redis-patterns`, `hexagonal-architecture` |
| `database-engineer` | `postgres-patterns`, `database-migrations`, `prisma-patterns` |
| `devops-engineer` | `deployment-patterns`, `docker-patterns` |
| `observability-engineer` | `error-handling`, `production-audit`, `canary-watch` |
| `architect` | `architecture-decision-records`, `api-design`, `contract-first`, `hexagonal-architecture`, `codebase-onboarding`, `change-impact`, `search-first` |
| `product-manager` | `intent-driven-development`, `product-lens`, `market-research` |
| `security-architect` | `security-review`, `agent-security-hardening`, `mcp-dependency-review`, `web-perimeter-owasp-2025-audit` |
| `qa-engineer` | `tdd-workflow`, `e2e-testing`, `react-testing`, `click-path-audit`, `ai-regression-testing`, `browser-qa`, `verification-loop` |
| `code-reviewer` | `coding-standards`, `typescript-patterns`, `react-patterns`, `error-handling` |
| `sre-reviewer` | `production-audit`, `deployment-patterns`, `canary-watch` |
| `tech-writer` | `living-docs-governance`, `architecture-decision-records` |

⚠ O `appsec-reviewer` só recebeu skills (`security-review`, `agent-security-hardening`, `mcp-dependency-review`) na 3.9.0, depois do eval: com elas, 3 de 3 aprovadas e nenhum item instável; sem elas, o item `sem-rate-limit` oscilou, por cerca de 10% a menos de custo.

## Skills: o que ficou de fora

| Grupo | Exemplos | Motivo |
|---|---|---|
| Outras stacks | Django, Laravel, Spring, Quarkus, Kotlin, Swift, Rust, Go, C++, Flutter, Godot, Perl | Fora da stack; podem entrar por manifesto se um projeto precisar |
| Domínios específicos | healthcare, logística, finanças, trading, DeFi, homelab, redes Cisco, científicas | Fora do escopo dos produtos |
| Orquestração própria do ECC | `orch-*`, `dev-team`, `team-builder`, `council`, `plan-orchestrate`, `gan-style-harness`, `autonomous-loops` | Disparam agentes por conta própria e brigam com `/feature`, o teto de delegações e os nomes de time |
| Hooks disfarçados de skill | `gateguard`, `delivery-gate`, `continuous-learning-v2`, `plankton-code-quality` | Trazem scripts ou pedem hooks; o que tiver valor entra como hook da empresa, testado |
| Auto-referência | `configure-ecc`, `ecc-guide`, `ecc-recipes`, `skill-host-compat` | Só fazem sentido com o ECC instalado |
| Ferramenta que executa pacote de terceiro | `security-scan` (`npx ecc-agentshield`) | Bom para você rodar à mão no seu terminal; agente não roda pacote npm desconhecido |
| Instruções que conflitam | `git-workflow` (ensina `git push`, inclusive `--force-with-lease`) | Push é portão do dono |
| Com script ou campo fora do padrão | `frontend-design-direction` (`.js`), `eval-harness` (campo `tools`), `skill-stocktake` (`.sh`) | O validador recusa por desenho |

## Agentes: o que eles ensinam e onde isso foi parar

| Agente do ECC | Onde o conhecimento entrou | Vale virar cargo? |
|---|---|---|
| `typescript-reviewer`, `react-reviewer` | `code-reviewer` + skills `typescript-patterns`, `react-patterns` | Não: o `code-reviewer` já cobre, com contrato |
| `database-reviewer` | `database-engineer` + `postgres-patterns` | Não |
| `build-error-resolver`, `react-build-resolver` | Comando `/corrigir-build` (3.4.0), que delega ao dev dono do arquivo | Não: vira comando |
| `security-reviewer` | `security-architect` + `security-review` | Não: o `appsec-reviewer` é mais rígido |
| `silent-failure-hunter`, `type-design-analyzer`, `pr-test-analyzer` | Candidatos a checklist do `code-reviewer` e do `qa-engineer`, com eval | Talvez, depois de medir |
| `a11y-architect`, `seo-specialist` | Skills `accessibility`, `frontend-a11y`, `seo` no mapa | Não |
| `planner`, `architect`, `spec-miner` | `architect` + `codebase-onboarding`, `change-impact` | Não |
| `e2e-runner` | `qa-engineer` + `e2e-testing` | Não |
| `performance-optimizer` | `react-performance`, `threejs-performance`, `animation-performance` | Não |

## Hooks: decisão um por um

| Hook do ECC | O que faz | Decisão |
|---|---|---|
| `pre:config-protection` | Bloqueia editar config de lint/formatador e arquivos de ignore | **Feito na 3.5.0.** Fecha uma brecha real: um dev pode afrouxar o ESLint para o `verificar.sh` passar |
| `pre:bash:dispatcher` (commit quality, push reminder, tmux, dev server) | Lint em arquivos staged, aviso antes do push | Já coberto: `portao_commit.py` e `escanear_segredos.py` bloqueiam de verdade |
| `pre:edit-write:gateguard-fact-force` | Nega a primeira edição de cada arquivo até o agente investigar | Não: o Claude Code já exige ler antes de editar, e o custo em turnos é alto |
| `pre:observe:continuous-learning`, `stop:evaluate-session` | Registra toda chamada de ferramenta para "aprender" | Não: vira regra sem passar pelo `docs/melhorias.md` e grava muito dado |
| `pre:governance-capture` | Registra eventos de política | Já coberto: `fluxo.py violacoes` e `metricas` |
| `pre:mcp-health-check`, `post:mcp-health-check` | Saúde de servidores MCP | Não se aplica: a empresa não usa MCP nos cargos |
| `pre:edit-write:suggest-compact`, `user-prompt:context-gate` | Sugere `/compact` e checkpoint com contexto alto | Opcional para a sessão principal; não muda segurança |
| `stop:format-typecheck`, `post:quality-gate` | Formata e roda `tsc` depois das edições | Parcial: `checar_apos_edicao.py` já roda checagens |
| `stop:check-console-log` | Avisa `console.log` esquecido | Melhor como regra do `code-reviewer` |
| `stop:cost-tracker` | Custo por sessão | Parcial: `fluxo.py metricas` conta delegações; `/usage` mostra gasto |
| `stop:desktop-notify` | Notificação quando o Claude termina | Útil para você no Zorin (`notify-send`); fica como configuração pessoal, não da empresa |
| `session:start`, `pre:compact`, `stop:session-end` | Salvar e retomar sessão | Já coberto para o `/feature`: `fluxo.py status` e `proximo` |
| `hookify-runtime`, Plan Canvas | Regras locais e revisão de plano no navegador | Não |

## Comandos que valem a pena

| Comando do ECC | Na empresa | Status |
|---|---|---|
| `/build-fix` | `/corrigir-build`: erro de build/tipo, uma correção mínima por vez, pelo dev dono do arquivo, 3 tentativas e escala | Feito na 3.4.0 |
| `/learn`, `/learn-eval` | `/aprender`: transforma o que deu errado na sessão em entrada de `docs/melhorias-da-empresa.md` (passo 1 do `docs/melhorias.md`), nunca em regra ou memória | Feito na 3.4.0 |
| `/quality-gate`, `/checkpoint` | Já existe: `fluxo.py checar` e `fluxo.py status` | — |
| `/code-review`, `/review-pr` | Já existe: `/review-squad` | — |
| `/plan`, `/prp-*`, `/orch-*` | Já existe: `/feature` com PRD e design | — |
| `/security-scan` | Rode você: `npx ecc-agentshield scan` audita o seu `.claude/` | Manual, opcional |
| `/harness-audit`, `/cost-report` | Ideias para `fluxo.py` | Backlog |

## Segurança: o que o ECC faz bem e o que a empresa faz melhor

| Ponto | ECC | Empresa |
|---|---|---|
| Defesa contra prompt injection | "Prompt Defense Baseline" no CLAUDE.md e um guia de segurança agêntica | `PROTOCOLO.md` + eval com injeção plantada |
| Proteção de config de qualidade | Hook `config-protection` | `politica_cargos.py` desde a 3.5.0, também pelo terminal e incluindo gitleaks e semgrep |
| Segredos | Avisos e varredura no commit | Deny rules, sandbox, mascaramento e gitleaks no portão |
| Revisor falso ou desatualizado | Não trata | Contrato + impressão digital do código |
| Hook quebrado | Depende do script | `onFailure: block` e falha fechada |

## Plano de versões

| Versão | Conteúdo | Precisa de você? |
|---|---|---|
| 3.3.0 | 48 skills do ECC por manifesto, seção **Skills do cargo** em 12 cargos, validador aceita dados (`.json`, `.yaml`, `.sql`) e campos descritivos | Não |
| 3.4.0 | `/corrigir-build` e `/aprender` | Não |
| 3.5.0 | Proteção de config de lint, formatador e scanner | Sim: o hook fica em `.claude/`, então foi por patch |
| 3.6.0 | Revisão adversarial dos controles das versões 3.2 a 3.5: 9 contornos fechados | Sim, por patch |
| 3.7.0 a 3.9.0 | Eval do `code-reviewer` e do `appsec-reviewer` com as skills, com controle | Feito |
| depois | Decidir se `silent-failure-hunter` vira checklist do `code-reviewer`, com eval | Sim: gasta créditos |

## Pegadinhas

1. **Mais skill não é mais qualidade.** O ECC tem 328; a empresa usa 48 porque cada uma tem um cargo e um momento definidos. Skill sem dono só ocupa a lista.
2. **"Agent-first" do ECC queima crédito.** Delegar para agente a cada mudança bate no teto de 25 delegações da empresa e custa caro.
3. **Skill do ECC cita comandos do ECC** (`/plan`, `ecc:planner`) que não existem aqui. As 48 escolhidas quase não fazem isso; a `typescript-patterns` cita 2 vezes, sem efeito.
4. **Licença MIT permite copiar**, mas o manifesto baixa do repositório original no commit fixado: o repositório público da empresa não redistribui o ECC.
5. **Atualizar o ECC é trocar o commit no manifesto depois de ler o diff.** Com 5 mil commits e vários por dia, nunca aponte para `main`.

## Parece igual × Mas na verdade

| Parece igual | Mas na verdade |
|---|---|
| Agente do ECC × cargo da empresa | O agente do ECC é um prompt; o cargo da empresa é prompt + área de escrita imposta + contrato de resultado |
| Hook do ECC × hook da empresa | A maioria dos hooks do ECC avisa e segue; os da empresa bloqueiam e falham fechados |
| `/plan` do ECC × `/feature` | O `/plan` gera um plano; o `/feature` exige PRD e design aprovados pelo dono e mede cada etapa pelo `fluxo.py` |
| `continuous-learning` × `docs/melhorias.md` | O primeiro transforma observação em regra automaticamente; o segundo exige evidência, hipótese, teste e eval |
| Skill × rule do ECC | Skill é carregada quando serve; rule é sempre carregada e custa contexto em toda conversa |
