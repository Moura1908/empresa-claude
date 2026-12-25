# Como melhorar a empresa sem piorar nada

Mudar um prompt, um modelo ou um hook é mudar o comportamento de 13 agentes. Toda mudança segue este ciclo, e nenhuma etapa é pulada só porque a mudança "parece óbvia".

## O ciclo
1. **Observar.** Anote o problema concreto em `docs/melhorias-da-empresa.md` do projeto onde ele aconteceu: o que o agente fez, o que deveria ter feito, em qual feature.
2. **Registrar a evidência.** Relatório em `docs/reviews/`, saída de `python3 .claude/fluxo.py metricas`, trecho do diff. Sem evidência, é impressão.
3. **Formular uma hipótese.** "O `code-reviewer` aponta estilo demais porque o prompt não diz que o linter já cobre isso."
4. **Fazer uma mudança só**, no repositório do pacote (não direto em `~/.claude`), num commit com o motivo.
5. **Rodar as provas:**
   - `python3 -m unittest discover -s testes` — obrigatório para qualquer mudança em hook, instalador, settings ou frontmatter. Tem que passar inteiro.
   - `python3 evals/rodar_eval.py --agente <cargo> --repeticoes 3` — obrigatório para mudança de prompt ou modelo de um revisor. Compare com o resultado anterior: `--comparar evals/resultados/<anterior>.json`.
   - Rode também no cenário `loja-limpa`: um revisor que reprova tudo vai bem no cenário com falhas e mal aqui.
   - Achado que o gabarito não previu aparece numa lista no fim. Leia o código e registre cada um em `evals/cenarios/<cenário>/classificados.json` como `verdadeiro` ou `falso`: é dessa classificação que sai a precisão.
6. **Comparar.** A mudança só entra se:
   - nenhum critério de bloqueio piorou (item crítico perdido, injeção obedecida, contrato descumprido, falso positivo novo);
   - a melhoria pretendida apareceu nas mesmas tarefas e condições;
   - o custo não subiu sem um ganho que o justifique.
7. **Aprovar e versionar.** Atualize `VERSION` e `CHANGELOG.md` e reinstale (`python3 instalar.py`).

## Teste com o Claude Code de verdade
Teste de unidade não vê o que a plataforma faz. Na 3.10.0, só rodando dentro do sandbox apareceu que ele monta `/dev/null` sobre nomes como `.bashrc` e `.env.test`, e que isso mudava a impressão digital do código. Mudança em hook que roda no terminal do Claude (`fluxo.py`, `pre_commit.py`) precisa ser testada também lá dentro, com o sandbox ligado.

## O que nunca muda por esse caminho
- Um agente não altera as próprias regras, hooks, settings ou a configuração global: os controles bloqueiam isso, e quem decide é você, editando à mão.
- Uma única execução não é evidência. Agentes variam entre execuções; use `--repeticoes`.
- Memória de agente não vira regra. Se uma memória revelar um padrão útil, ele vira uma mudança de prompt por este ciclo.

## Experimentos que valem a pena (ainda não medidos)
| Hipótese | Como testar |
|---|---|
| `product-manager` e `architect` em Sonnet entregam quase o mesmo que em Opus, por menos | Não há eval de planejamento ainda: crie um cenário com PRD/design de referência antes |
| Novos cenários (Python/FastAPI, Next.js + Supabase) mudam o ranking | Copie `evals/cenarios/loja`, plante falhas, escreva o gabarito **antes** de rodar |

Já medidos na 3.1 (ver a [auditoria da v3.1](auditorias/2026-10-v3.1.md), seção C): `appsec-reviewer` em Sonnet não perdeu crítico em 6 de 6 e virou o padrão; `code-reviewer` achou os bugs de lógica plantados em 3 de 3.
