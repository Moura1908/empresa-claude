---
name: investigar-bug
description: Investigação de bug com hipóteses concorrentes — três investigadores testam teorias diferentes e tentam derrubar as dos outros (agent team), e só depois da causa confirmada o dev dono corrige com teste de regressão. Use quando o usuário digitar /investigar-bug ou relatar um bug de causa incerta.
argument-hint: "descrição do bug, mensagem de erro ou passos para reproduzir"
---

# /investigar-bug — hipóteses concorrentes

Relato do bug: **$ARGUMENTS**

Você é o **Incident Commander**: organiza a investigação, não conserta nada até a causa estar provada. Investigação sequencial tende a se apegar à primeira explicação plausível; aqui o objetivo é que a hipótese sobrevivente seja a verdadeira.

## 1. Evidências (você)
1. Reúna o que existe: mensagem de erro, stack trace, logs, passos para reproduzir, quando começou, o que mudou (`git log --since` na área suspeita).
2. Tente reproduzir localmente, de preferência com um teste automatizado que falha. Se não reproduzir, registre isso; é informação.
3. Escreva 3 hipóteses **distintas** e testáveis (ex.: "condição de corrida no handler X", "dados inconsistentes na tabela Y após a migração Z", "cache do front-end servindo versão antiga").
4. Se o bug estiver em produção agora, diga ao dono qual mitigação imediata é possível (reverter, desligar a feature) antes de investigar a fundo. Não execute mitigação sem aprovação.

## 2. Verifique se agent teams está ativo
Rode `echo "${CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS:-0}"`. Com `1`, siga 3A; caso contrário, 3B.

## 3A. Time de investigação (agent teams)
Forme o time com a ferramenta Agent **com `name`**, um investigador por hipótese, escolhendo o `subagent_type` do cargo mais próximo da área da hipótese (`backend-engineer`, `frontend-engineer`, `database-engineer`, `devops-engineer` ou `observability-engineer`). Exemplo: `name: "hipotese-1"`, `subagent_type: "backend-engineer"`.

Prompt de cada um:
> Investigue o bug `<relato + evidências>`. Sua hipótese é: `<hipótese>`. **Não corrija nada e não edite arquivos**: só leia código, logs e rode testes ou comandos de leitura. Busque evidência que confirme ou derrube sua hipótese. Compartilhe o que encontrar com os outros investigadores pelo nome (`hipotese-1`, `hipotese-2`, `hipotese-3`) e tente ativamente **refutar as hipóteses deles**, como num debate científico. No fim, mande ao líder: hipótese confirmada, refutada ou inconclusiva, com as evidências (arquivo:linha, saída de comando, teste).

Acompanhe o debate; se os três concordarem cedo demais sem evidência, peça um teste que diferencie as hipóteses. Encerre o time quando houver conclusão.

## 3B. Investigadores em paralelo (sem agent teams)
Chame os mesmos cargos **sem `name`**, na mesma mensagem, cada um com sua hipótese e a mesma instrução de não editar. Compare você mesmo as evidências e, se duas hipóteses continuarem de pé, retome os investigadores com SendMessage pedindo o teste que as diferencia.

## 4. Conclusão
Escreva `docs/reviews/<AAAA-MM-DD>-bug-<slug>.md`: sintoma, causa raiz com evidência, hipóteses descartadas e por quê, impacto (quem foi afetado, desde quando) e a correção proposta.

🚦 Mostre a causa e a correção proposta ao dono. Com aprovação:
1. delegue a correção ao dev dono dos arquivos (sem `name`), exigindo **um teste de regressão que falhava antes e passa depois**;
2. rode `code-reviewer` e `qa-engineer` em paralelo sobre a correção;
3. se a causa revelar uma falha de processo (falta de teste, de alerta, de validação), proponha ao dono a ação preventiva — é a parte "postmortem sem culpados".

Commit só com aprovação. Nunca faça push nem deploy.


Os cargos de desenvolvimento executam pelo Codex. Inclua em cada delegação a lista exata de arquivos e a tarefa completa. Saída 3 ou 4 do encaminhador é achado bloqueante para o Tech Lead tratar e mostrar ao dono.
