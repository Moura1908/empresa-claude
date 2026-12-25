# 03 — Agentes e skills (fase 5)

Li os 13 prompts por inteiro. Só dois cargos têm eficácia medida (`code-reviewer` e `appsec-reviewer`), num cenário só. Para os outros, a classificação vem da leitura, e toda mudança sugerida é hipótese a testar, não ordem.

Comum a todos: saída em formato fixo, memória `project`, `maxTurns`, "não faça commit". Contexto inicial medido: ~14 a 17 mil tokens, mais ~5,5 mil com as skills externas (caracteres ÷ 4).

## 1. Matriz

| Agente | Modelo / turnos | Responsabilidade | Não acionar quando | Validação da saída | Evidência | Classificação |
|---|---|---|---|---|---|---|
| `product-manager` | Opus / 30 | PRD verificável | mudança de 1 a 3 arquivos | existência do arquivo + você | nenhuma | **MANTER** no completo; modelo a INVESTIGAR |
| `architect` | Opus / 50 | design, ADR, plano com dono por arquivo | tarefa de um dono só | idem | nenhuma | **MANTER** |
| `security-architect` | Opus / 40 | threat model, SEC-NN | feature sem superfície sensível | idem | nenhuma | **TORNAR CONDICIONAL** (P-14) |
| `backend-engineer` | Sonnet / 80 | API e regra de negócio | — | revisores, testes | nenhuma | **MANTER** |
| `frontend-engineer` | Sonnet / 80 | interface | — | revisores, testes | nenhuma | **MANTER**; mapa pré-carregado de ~3 mil tokens a INVESTIGAR |
| `database-engineer` | Sonnet / 60 | migrações, RLS | sem schema | revisores | nenhuma | **MANTER** |
| `devops-engineer` | Sonnet / 60 | CI, Docker, ambiente | feature sem infra | revisores | nenhuma | **MANTER** |
| `observability-engineer` | Sonnet / 60 | logs, métricas, SLO | projeto sem usuário | revisores | nenhuma | **INVESTIGAR**: em projeto pequeno, uma skill usada pelo backend pode bastar |
| `code-reviewer` | Sonnet / 50 | correção e contrato | — | contrato + portão | 8 execuções válidas | **MANTER** |
| `appsec-reviewer` | Sonnet / 60 | segurança | risco normal no enxuto | contrato + portão | 11 execuções válidas | **MANTER**; skills a INVESTIGAR (D-07, D-12) |
| `qa-engineer` | Sonnet / 70 | critério de aceite vira teste | — | contrato (não aprova com teste falhando) | nenhuma | **MANTER** |
| `sre-reviewer` | Sonnet / 40 | prontidão para produção | feature que não vai para produção | contrato + portão | nenhuma | **TORNAR CONDICIONAL** (P-14) |
| `tech-writer` | Haiku / 30 | docs e changelog | nada mudou para o usuário | só o pedido de delegação (D-24) | nenhuma | **TORNAR CONDICIONAL** |

**REMOVER:** nenhum. Não há evidência suficiente para isso.
**Novos agentes:** nenhum. Não achei tarefa sem dono.

## 2. Sobreposições e lacunas

| Situação | Avaliação |
|---|---|
| `code-reviewer` × `appsec-reviewer` | 5 de 14 itens em comum no eval. É proposital; vale manter enquanto o custo for ~US$ 1 por rodada |
| `sre-reviewer` × `observability` × `devops` | três cargos falam de rollback, alerta e runbook. Em projeto sem produção, é revisão repetida |
| Verificação determinística melhor que agente | conferir se relatório existe, se CHANGELOG mudou, se comando rodou: tudo é script |
| Tarefa sem responsável | conferir skill de terceiro desatualizada (D-12); fechar entrada de `docs/melhorias-da-empresa.md` |

## 3. Qualidade dos prompts

**Fortes:** critério objetivo de severidade, "não invente problema para parecer rigoroso", formato de achado didático, posse de arquivos, limite explícito para o que a skill pode mandar.

| Problema | Onde | Sugestão |
|---|---|---|
| Regra contraditória | `docs/reviews/README.md` × `SEGURANCA.md` (D-26) | corrigir o README; os próprios agentes apontaram |
| Mesmo parágrafo em 11 prompts ("Invoque pelo Skill tool…") | seção "Skills do cargo" | mover para o PROTOCOLO, que todos já carregam |
| Regras repetidas em três níveis | SEGURANCA, prompt do backend, BASELINE | não enxugar às cegas: testar com eval depois do P-06 |
| Agente recebe regra que não usa | tech-writer carrega as 15 regras de segurança e o organograma | o Claude Code tem `omitClaudeMd`; testar só no tech-writer |
| Vereditos com dois vocabulários | `sre-reviewer` (PRONTO × APROVADO) | aceitável; o hook só lê o segundo |

## 4. Skills

- **8 próprias:** `/feature`, `/kickoff` e `/auditoria-seguranca` são o produto. `/investigar-bug` e `/corrigir-build` precisam criar `fix/<slug>` e mini-PRD para o portão valer (D-06).
- **86 externas** (~300 mil tokens de corpo, lidos só quando invocadas). O custo fixo é a lista de descrições. Pelos nomes e descrições, várias se sobrepõem (`react-patterns` e `frontend-patterns`; `accessibility` e `frontend-a11y`; duas famílias de motion).
- Estudo externo de referência: skills curadas ajudam em média, mas o ganho em engenharia de software foi o menor dos domínios, e as focadas venceram documentação extensa (ver `05`).

**Estado da fase 5:** APROVADA COM RESSALVAS: 11 de 13 cargos sem medição de eficácia.
