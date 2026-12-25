# Uso no dia a dia

## Comandos

| Comando | Quando |
|---|---|
| `/kickoff <ideia>` / `/kickoff adotar` | Fundação de um projeto novo / mapear um existente |
| `/feature <descrição>` | Pipeline completo com portões de PRD, design e commit |
| `/feature --enxuto <descrição>` | Mudança pequena; AppSec obrigatório se `fluxo.py risco` der ALTO |
| `/review-squad [base]` | 3 revisores que debatem (agent team) |
| `/investigar-bug <relato>` | Hipóteses concorrentes; corrige só com causa provada |
| `/auditoria-seguranca [área]` | Projeto inteiro, plano de correção em ondas |
| `/corrigir-build [erro]` | Build, tipos ou lint quebrados: menor mudança, pelo dev dono, sem afrouxar verificação |
| `/aprender [foco]` | Fim de sessão: lições com evidência em `docs/melhorias-da-empresa.md` (entrada do [ciclo de melhorias](melhorias.md)) |
| `/design-frontend [pedido]` | Mapa de skills de interface; o Tech Lead leva o pedido para `/feature` com direção visual no design doc |

Na dúvida, comece pelo `--enxuto`. O pipeline completo compensa em mudança grande ou sensível.

## Estado e evidências

A qualquer momento, no terminal:

```bash
python3 .claude/fluxo.py status      # fase, revisões válidas, o que falta
python3 .claude/fluxo.py proximo [--enxuto] [--json]   # a próxima etapa obrigatória, quem delegar e o portão humano
python3 .claude/fluxo.py risco       # arquivos sensíveis tocados
python3 .claude/fluxo.py checar      # o commit passaria no portão?
python3 .claude/fluxo.py metricas    # agentes delegados, revisões, violações
python3 .claude/fluxo.py violacoes   # violações de cargo abertas
python3 .claude/fluxo.py aceitar-violacao <id>   # só você, no seu terminal
python3 .claude/fluxo.py aprovar <etapa> <slug>  # só você: prd, enxuto, design ou commit, quando aprovou em conversa
```

Emergência: iniciar o Claude Code com `EMPRESA_PORTAO_COMMIT=0` desliga o portão de commit nessa sessão (um agente não consegue fazer isso). Commits feitos por você no seu terminal não passam pelo portão.

## Custos

- Um `/feature` completo usa de 10 a 15 agentes, três deles em Opus (PM, arquiteto e arquiteto de segurança). O `appsec-reviewer` passou a Sonnet na 3.1 pelo eval: 0 críticos perdidos em 3 de 3 execuções, contra instabilidade do Opus, a cerca de 1/3 do custo. Revisões invalidadas por mudança de código precisam ser refeitas; isso é proposital.
- `--enxuto` no dia a dia; pipeline completo quando vale a pena.
- Agent teams custa bem mais. Para desligar, use `"0"` em `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS` no `settings.json`; o `/review-squad` passa a usar subagentes.
- `/usage` mostra o gasto; `fluxo.py metricas` mostra quantos agentes cada feature usou.
- Teto por feature e por sessão: o hook de delegação bloqueia a 26ª delegação de uma mesma feature ou de uma mesma sessão (somando todas as branches; fora de um repositório git, só a sessão). Para mudar, inicie o Claude Code com `EMPRESA_MAX_DELEGACOES=<n>`; um agente não consegue alterar isso.
