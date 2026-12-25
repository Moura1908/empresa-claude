# 10 — Versão 3.11.0: implementação e revisão (fases 21 e 22)

**Autorização:** sua, em 25/12/2026, para trabalhar a noite sozinho nas pendências. Sem push, sem merge, sem crédito, sem tocar no seu computador.
**Onde:** PR #3 (`release/3.11.0`), em cima do PR #2.

## Linha de base e resultado
| | 3.10.0 | 3.11.0 |
|---|---|---|
| Suíte | 233 testes (231 passam, 2 pulados) | 335 testes (326 passam, 9 pulados) |
| Claude Code real com modelo de mentira | scripts soltos | 7 ensaios na suíte, todos passam; job próprio no CI, onde os 3 que dependem do sandbox são pulados |
| Decisões certas do avaliador, 12 casos sintéticos | 5 | 12 |
| Texto fixo das skills por sessão e por subagente | base | cerca de 20,6 mil caracteres a menos |
| Crédito gasto | 0 | 0 |

Dos 9 pulados, 7 são os ensaios com o Claude Code real, que rodei à parte, e 2 são pagos.

## O defeito mais importante da noite
Com o sandbox ligado e revisores em paralelo, que é o fluxo padrão, um revisor levava uma **violação falsa** ("alterou `.bash_profile`, `.bashrc`…") e o commit travava. O sandbox cria esses arquivos vazios no projeto enquanto um comando roda, e os hooks rodam fora dele. Reproduzido na versão original e na 3.10.0. A auditoria não tinha visto; apareceu ao investigar um ensaio que oscilava.

## Revisão independente (outra instância de IA, não uma pessoa)
| Rodada | Resultado |
|---|---|
| 1 | Entra com correções: 6 importantes, 11 menores. Uma era regressão minha: teste trocado por dev de outra sessão passava pelo QA |
| 2 | Correções aprovadas. Piloto: "não rode ainda", com 3 problemas importantes |

Corrigi os da segunda rodada com teste, mutação e ensaio real. Essa última leva, com a correção do sandbox, **não** passou por uma terceira rodada.

Mutações: 41 nas duas levas de correção. Sobreviveram 3: uma linha redundante, que removi; uma equivalente; e uma que ganhou teste.

**Incidente:** num ensaio, o revisor chamou o `claude` 6 vezes sem o modelo de mentira. Não havia login no ambiente. Cinco registraram "Not logged in" e custo 0; a sexta quebrou antes de registrar, no mesmo ambiente.

## Classificação (fase 22)
| Item | Classe | Por quê |
|---|---|---|
| Marcadores do sandbox | Melhoria comprovada | falha antes e passa depois, no Claude Code real |
| T-06 aprovações registradas | Comprovada no mecanismo, **inconclusiva no uso** | não se sabe com que frequência um modelo real segue o formato da pergunta |
| T-07 avaliador | Comprovada em casos sintéticos | falta uma linha de base com modelo real |
| T-08 skills só pelo nome | Comprovada em tamanho, **inconclusiva em qualidade** | o modelo pode passar a invocar menos skills |
| T-10 branch e mini-PRD nas skills | Inconclusiva | só o texto mudou |
| T-11 faxina | Melhoria comprovada | testes |
| T-12 Claude Code real nos testes | Melhoria comprovada | achou defeitos que os testes de unidade não viam |
| T-09 piloto | Pronto, não executado | exige orçamento |

Nenhum item pede reversão. Se o uso mostrar que as skills deixaram de ser invocadas, o T-08 é o primeiro a voltar atrás.

## Experimentos da auditoria repetidos
`exp_hooks_3_11.py` e `exp_revisor_3_11.py` são cópias adaptadas ao contrato novo; rodaram antes das duas levas de correção da revisão. O que ainda aparece como FALHA:
- H06, H06b e R02: medem só o portão. Quem barra é a conferência do git.
- H10: o script testa um agente interrompido há segundos; a regra vale depois de 2 horas ou em outra sessão.
- H13: a saída continua 0, mas o texto diz que nada foi verificado.
- H12 e H14: dependem de decisão sua.

## Continua aberto
- H12: o que conta como pasta de teste. H14: o filtro que barra comando inofensivo que cita `.env`. Afrouxar proteção é decisão sua.
- Sem sandbox, um agente decidido forja uma aprovação por script.
- T-13 (núcleo único com a versão do Codex): não iniciado.
- Não testado: a sua máquina e macOS. No CI do GitHub, o sandbox não abre (AppArmor).
