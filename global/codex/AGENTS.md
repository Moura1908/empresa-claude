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
| Agent teams | Rode no máximo 2 agentes ao mesmo tempo (veja "Economia de limite"). |

No Codex solo, os devs são os próprios agentes do Codex: não execute `codex_delegar.py` dentro do Codex. Só a sessão principal commita, e somente após aprovação explícita do dono. Siga `python3 .claude/fluxo.py proximo` como no Claude para determinar a próxima etapa.

## Economia de limite (obrigatório)

O limite do Codex acaba rápido: cada agente relê o contexto inteiro a cada passo. Portanto:

- No máximo **2 agentes simultâneos**. Revisores rodam **um de cada vez**, em sequência, e cada um recebe só o resumo do anterior.
- Dê a cada agente um prompt enxuto: objetivo, arquivos exatos e critérios de aceite. Ele lê só esses arquivos e as regras do seu cargo, não os quatro documentos da empresa inteiros nem o repositório todo.
- Antes de abrir um agente, pergunte-se se a sessão principal resolve sozinha. Tarefas pequenas não precisam de agente.
- Rode a verificação integrada (lint, testes, build) **uma vez** por etapa, na sessão principal, e repasse a saída resumida. Agentes não repetem a suíte inteira; rodam só os testes dos arquivos que tocaram.
- Não releia arquivos grandes nem `node_modules/next/dist/docs/` por inteiro: busque o trecho necessário.
<!-- empresa-codex:fim -->
