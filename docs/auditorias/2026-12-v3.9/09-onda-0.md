# 09 — Onda 0: implementação e revisão (fases 21 e 22)

**Autorização:** sua, em 24/12/2026 ("carta branca"), com o Claude como versão principal. Sem push e sem gasto de crédito.
**Onde:** branch local `fix/portao-confiavel`, dois commits sobre `a54b666`. Versão 3.10.0.
**Tarefas:** T-01, T-02, T-03, T-04, T-05 e a parte de aviso da T-10.

## Linha de base e resultado
| | Antes | Depois |
|---|---|---|
| Suíte | 165 testes (163 passam, 2 pagos pulados) | 233 testes (231 passam, 2 pagos pulados) |
| Fluxo real com sandbox (revisar, tentar 3 desvios, commitar) | desvios passavam | 3 barrados, commit legítimo passa |
| `fluxo.py` dentro × fora do sandbox | impressões diferentes | iguais |
| Latência dos hooks por comando (200 arquivos) | 172 ms | 167 ms |

## O que a implementação achou e a auditoria não tinha visto
1. **Monorepo:** com o projeto numa subpasta, a impressão digital nunca mudava.
2. **Sandbox:** o `fluxo.py` rodado pelo Claude dizia sempre "MUDOU depois da revisão". Reproduzido no pacote original.
3. **Renomear** um arquivo sensível escondia o nome antigo.

## Revisão independente (outra instância de IA, não uma pessoa)
| Rodada | Resultado |
|---|---|
| 1 | "Não integrar ainda": 3 bloqueios, 10 importantes, 4 menores. 31 mutações, 10 sobreviventes |
| 2 | 3 bloqueios corrigidos; 2 sobras importantes e 5 menores, corrigidas depois com teste |

A terceira leva de correções **não** passou por outra rodada do revisor: tem testes, 16 mutações minhas (15 mortas, 1 redundante) e a repetição dos ensaios reais.

## Classificação (fase 22)
| Item | Classe | Observação |
|---|---|---|
| T-01 nomes e diff | Melhoria comprovada | H01 a H03, R04 a R06 |
| T-02 conferência no git | Melhoria comprovada | H06 e R02 continuam "FALHA" nos scripts antigos porque eles medem só o portão; quem barra é o `pre-commit` |
| T-03 início da revisão | Melhoria comprovada | H05 |
| T-04 `verificar.sh` | Melhoria comprovada | projeto já instalado só recebe um aviso |
| T-05 Dockerfile | Melhoria comprovada | R01 |
| T-10 | Parcial | avisa; as skills `/investigar-bug` e `/corrigir-build` ainda não criam `fix/<slug>` |

**Custo:** nenhuma dependência nova, um hook novo. Revisões em andamento precisam ser refeitas uma vez.

## Continua aberto
- Limites do `pre_commit.py`: ver CHANGELOG 3.10.0.
- H09 a H12, H14, H18, H19, X03, X05, X06, R07: ondas seguintes.
- Filtros antigos do `proteger_segredos.py` levam cerca de 8 s num comando artificial de 50 KB.
- Não testado: a sua máquina (AppArmor), macOS, Python 3.8 e git antigo em execução.

## Próxima intervenção
T-07 (avaliador), que não gasta crédito e é pré-requisito do piloto.
