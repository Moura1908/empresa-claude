# 00 — Estado da auditoria

- **Objetivo:** auditoria independente do `empresa-claude`, com plano de evolução baseado em evidência.
- **Restrições:** sem mudar o original, sem commit, push ou credencial real; implementação só com aprovação.
- **Commit analisado:** `a54b6666b4d8a29e7a8f3d876469b90bfe524447`. ECC: `88e768f5966094ce7ee163d205ce61c0a566ae31`.
- **Data:** 24/12/2026.

| Fase | Estado | Onde |
|---|---|---|
| 0 Linha de base | APROVADA | `01` |
| 1 Inventário | APROVADA COM RESSALVAS: `.docx` e corpo das skills externas não lidos | `01` |
| 2 Arquitetura | APROVADA | `01` |
| 3 Primeira revisão | APROVADA | `revisoes/sintese.md` |
| 4 Engenharia | APROVADA | `02` |
| 5 Agentes | APROVADA COM RESSALVAS: 11 de 13 sem medição | `03` |
| 6 Orquestração, contexto, memória | APROVADA COM RESSALVAS: roteamento não medido | `02`, `04` |
| 7 Segurança | APROVADA COM RESSALVAS: sua máquina não testada | `02` |
| 8 Testes e avaliadores | APROVADA | `04` |
| 9 Benchmark | **PENDENTE DE EVIDÊNCIA**: precisa de orçamento | `04` |
| 10 Segunda revisão | APROVADA | `revisoes/sintese.md` |
| 11 Pesquisa externa | APROVADA COM RESSALVAS: leitura por trechos | `05` |
| 12 Autoria | APROVADA | `05` |
| 13 a 18 | APROVADAS | `06` |
| 19 Revisão final | APROVADA | abaixo |
| 20 Entrega | APROVADA | `08` |
| 21 e 22, onda 0 | APROVADAS COM RESSALVAS | `09` |
| 21 e 22, versão 3.11.0 | APROVADAS COM RESSALVAS | `10` |
| 21 e 22, piloto e T-13 | piloto pronto, sem execução; T-13 não iniciado | `10` |

## Recursos usados
Zero crédito em execuções do pacote contra modelo real. A conversa da auditoria e um revisor independente consumiram o seu limite normal.

## Hipóteses abertas
1. A empresa entrega melhor que o Claude Code sozinho?
2. As skills externas mudam o resultado?
3. PM e arquiteto em Sonnet bastam?
4. O sandbox inicia na sua máquina com o perfil AppArmor oficial?
5. `SubagentHandback` pode esconder o bloco de resultado?

## Decisões que são suas
1. Onda 0: no GitHub, PR #2, à espera do seu merge. Versão 3.11.0: pronta na branch local `release/3.11.0`, à espera da sua autorização para o push.
2. Orçamento do piloto (até US$ 36)?
3. Versão principal: Claude (decidido em 24/12/2026).

## Reproduzir
```bash
cp -r empresa-claude /tmp/copia
cd auditoria/experimentos
python3 exp_hooks.py /tmp/copia saida.json
python3 exp_extra.py /tmp/copia saida2.json
python3 exp_revisor.py /tmp/copia saida3.json
python3 exp_avaliador.py /tmp/copia saida4.json
python3 exp_reavaliar_historico.py /tmp/copia
python3 exp_validas.py /tmp/copia
# harness/: exige `claude` instalado; não usa a API real nem crédito
export EMPRESA_RAIZ=/tmp/copia SKILLS_EXT=/caminho/.claude/skills   # SKILLS_EXT só para t6.py
cd harness && python3 t2.py
```

## Revisão final (fase 19)

| Item | |
|---|---|
| Commit, cobertura e componentes críticos | sim |
| Conclusões com evidência; hipótese separada de fato | sim, níveis E0 a E5 |
| Código × documentação; decisões históricas | sim |
| O que já funciona foi reconhecido | sim, F-01 a F-07 |
| Avaliadores analisados | sim |
| Referências externas verificadas | parcial: resumos e trechos; Spec Kit, BMAD e afins só por fonte secundária |
| Comparação com o ECC independente | sim, mesmos critérios |
| Experimentos reproduzíveis | sim; o harness depende da versão do Claude Code |
| Nenhum benchmark inventado | sim; o principal está pendente |
| Propostas contestadas; prioridades justificadas | sim; a contestação da fase 17 é minha, com insumos do revisor |
| Original intacto | sim: nenhum arquivo versionado mudou. Um `.ruff_cache` meu ficou lá e foi removido |

## Próxima ação
Merge do PR #2, push da 3.11.0 e orçamento do piloto: três decisões suas.
