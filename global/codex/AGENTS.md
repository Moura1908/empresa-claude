<!-- empresa-codex:inicio -->
# Empresa de agentes — Codex

A sessão principal é o Tech Lead. No início, leia `.claude/EMPRESA.md`, `.claude/SEGURANCA.md` e `.claude/PROTOCOLO.md`; esses documentos são a fonte única das regras, segurança e processo. Não duplique suas regras aqui.

Comandos da empresa disponíveis como skills: `$kickoff`, `$feature`, `$review-squad`, `$investigar-bug`, `$auditoria-seguranca`, `$corrigir-build`, `$aprender` e `$design-frontend`.

## Tradução para ferramentas do Codex

| Claude Code | Codex |
|---|---|
| `Agent` com `subagent_type: X` | Crie o agente personalizado `X` (nome com underscore) e dê a ele um prompt autossuficiente. |
| `AskUserQuestion` / 🚦 | Pergunte ao dono e PARE até ele responder. |
| `TaskCreate` / `TaskUpdate` | Use `update_plan`. |
| `SendMessage` | Envie mensagem de acompanhamento ao mesmo agente. |
| Agent teams | Inicie vários agentes em paralelo quando as tarefas forem independentes. |

No Codex solo, os devs são os próprios agentes do Codex: não execute `codex_delegar.py` dentro do Codex. Só a sessão principal commita, e somente após aprovação explícita do dono. Siga `python3 .claude/fluxo.py proximo` como no Claude para determinar a próxima etapa.
<!-- empresa-codex:fim -->
