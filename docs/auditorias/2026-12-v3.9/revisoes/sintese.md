# Síntese das revisões (fases 3, 10 e 17)

Quem revisou: um agente com contexto separado, que respondeu 8 perguntas sobre o código **antes** de ver minhas conclusões (parte 1) e depois tentou derrubá-las (parte 2). É outra instância de modelo de IA: reduz o risco de eu aprovar a mim mesmo, mas pode ter os mesmos pontos cegos. Não substitui uma pessoa.

## Fase 3: entendi o sistema?
Sem ver minha análise, ele chegou ao mesmo mapa: condições do portão, impressão digital no fim da revisão, limites do contrato e do avaliador. Nenhuma divergência na arquitetura central. **APROVADA.**

## Fase 10: o que mudou por causa dele

| Item | Antes | Depois |
|---|---|---|
| D-07 (v3.9.0) | "decisão errada" | decisão **sem evidência**; não provada errada |
| D-09 (saturação) | "todas as execuções em 1,0" | definição explícita do que é execução válida |
| Protótipo da onda 0 | "corrige" | serve só de prova de viabilidade; tem 3 regressões |
| Lista | faltavam 5 problemas | D-28, D-29, D-31, D-33, D-34, os testáveis reproduzidos por mim em `exp_revisor.py` |
| Meus scripts | H13 com rótulo e contagem errados; X07 e X09 eram leitura contada como falha; evidência de contexto não reproduzível | corrigidos e rodados de novo |
| Pasta original | deixei um `.ruff_cache` lá ao medir o código | removido; nenhum arquivo versionado foi tocado |

Não aceitei só pela palavra dele: conferi cada achado novo testável.

## Regressões do protótipo (`experimentos/prototipo-onda0.patch`) — não aplicar como está
1. Nome de arquivo que não é UTF-8 derruba registro, status, portão e scanner.
2. `verificar.sh` passa a barrar projeto só com HTML ou docs.
3. REPROVADO com mudança no meio repete o revisor antes de corrigir.
Também não liga a conferência pós-commit no `settings.json` e não alcança o `verificar.sh` de projeto já instalado. Tudo isso virou critério de aceitação em `07-tarefas.md`.
