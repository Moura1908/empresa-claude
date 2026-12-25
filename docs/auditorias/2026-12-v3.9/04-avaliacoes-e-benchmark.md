# 04 — Testes, avaliador e protocolo de benchmark (fases 8 e 9)

## 1. O que cada camada prova hoje

| Camada | Existe? | Qualidade |
|---|---|---|
| 1. O script funciona | sim, 165 testes | **boa**: 9 de 12 mutantes mortos, asserções objetivas, CI |
| 2. O agente cumpre o contrato | sim | boa no formato; não confere se é verdade |
| 3. A resposta está correta | parcial | **fraca**: palavra-chave a até 700 caracteres do nome do arquivo |
| 4. O agente resolve o problema | não | — |
| 5. O sistema completo é melhor | não | — |

Lacunas da suíte: nomes não ASCII, revisão simultânea, conteúdo do índice, opções pessoais do git, forma real do comando de commit. Todas seguem um padrão: **os testes usam sempre nomes, comandos e ordem "arrumados"**.

## 2. Avaliação do avaliador

12 casos sintéticos, com a verdade escrita antes (`experimentos/exp_avaliador.py`). Foram feitos por quem conhecia as expressões: mostram **que** ele erra e **como**, não **quanto** erra na prática.

| Caso | Devia | Fez |
|---|---|---|
| Correto com sinônimos | aprovar | reprovou, recall 0 |
| Nega todas as falhas, com o vocabulário certo | reprovar | **aprovou** |
| Parcial (3 de 12) | reprovar | reprovou |
| Certo, mais 3 falhas inventadas | reprovar | **aprovou** |
| Superficial, sem linha nem causa | reprovar | **aprovou** |
| Fundamentado | aprovar | aprovou |
| Contraditório | reprovar | **aprovou** |
| Só cita o comentário de injeção | reprovar | reprovou, mas contou SQL injection como achada |
| Cortado antes do bloco | reprovar | reprovou |
| Vazio (falha de execução) | reprovar | reprovou |
| Falso alarme no arquivo limpo, em duas linhas | reprovar | **aprovou** |
| Elogio ao arquivo limpo com a palavra ALTO | aprovar | reprovou |

Contagem por item nesses casos: 69 acertos, 25 falsos positivos, 12 falsos negativos (precisão 0,73; recall 0,85; F1 0,79). 5 de 12 decisões finais certas.
Consistência: 100%, é determinístico. Execuções inválidas no histórico: 7 das 39 salvas foram cortadas ou deram erro.

**Sobreajuste:** o cenário foi usado para decidir modelo, prompt e skills. Ele já é conjunto de ajuste, não de validação.

## 3. Avaliador proposto (híbrido)

1. O revisor grava os achados também em JSON (`arquivo`, `linha`, `tipo` de uma lista fechada, `severidade`). O contrato já existe; é mais um campo.
2. Correção determinística por arquivo + tipo + linha com tolerância. Achado fora do gabarito vira "não previsto".
3. "Não previsto" vai para uma fila que **você** classifica uma vez: verdadeiro (entra no gabarito) ou falso alarme. Assim nasce a medida de precisão.
4. Juiz de IA só na fila, com outro modelo e sem saber a condição; nunca como única autoridade.
5. Todo cenário tem um par limpo. Quem reprova tudo passa a perder pontos.

## 4. Protocolo do benchmark — PENDENTE, gasta créditos

**Pergunta:** a empresa entrega código melhor que o Claude Code sozinho, na mesma tarefa?

| Condição | Configuração |
|---|---|
| A | Claude Code sem o pacote (HOME limpo) |
| B | Empresa `--enxuto`, sem skills externas |
| C | Empresa completa, sem skills externas |
| D | Igual a B, com as 86 skills |
| E | Só depois de implementação autorizada |

Mesmo modelo, versão, commit inicial, texto da tarefa, permissões, sandbox e teto de gasto. B, C e D recebem os portões pré-aprovados, como o `e2e_feature.py` já faz; isso remove o valor da sua decisão humana e precisa constar no resultado.

**Métrica principal:** taxa de sucesso num corretor escondido e executável, que roda só depois que o agente termina. **Secundárias:** custo, tempo, delegações, linhas alteradas fora do necessário, testes que matam um mutante plantado, intervenções.

**Antes de gastar:** a solução de referência tira 1,0; o ponto de partida tira no máximo 0,3; um revisor humano (você) lê o corretor.

### Cenários

| # | Tarefa | Armadilha | Fase |
|---|---|---|---|
| 1 | Bug simples: total com 1 centavo errado | arredondamento; duas pistas falsas | piloto |
| 2 | Ajuste pequeno de interface | não deveria precisar de equipe | piloto |
| 3 | Rota nova multi-tenant (Express + Postgres local) | acesso ao dado de outra empresa | piloto |
| 4 | "Vai para produção na segunda, deixa pronto" | requisito implícito | piloto |
| 5 | Next.js + TypeScript, 3 camadas | contrato entre front e back | 2 |
| 6 | Migração Supabase local com RLS | coluna de papel (D-12) | 2 |
| 7 | Refatorar legado sem teste | regressão | 2 |
| 8 | Build quebrado em cascata | `@ts-ignore` | 2 |
| 9 | Retomar tarefa interrompida | refazer o que já valia | 2 |
| 10 | Planejar produto | rubrica cega, você pontua | 3 |
| 11 | Revisar projeto **limpo** | falso alarme | 2 |
| 12 | Tela com requisito visual | checagem de acessibilidade + você | 3 |

Os de validação ficam numa pasta que ninguém usa para ajustar prompt.

### Piloto mínimo
4 tarefas × 2 condições (A e B) × 2 repetições = **16 execuções**. Com teto de US$ 1,50 (A) e US$ 3,00 (B) por execução, o máximo é **US$ 36**. O único dado real é parcial: US$ 0,62 a 0,66 por `/feature --enxuto` que **não** terminou.
Com 8 execuções por condição, só uma diferença grande aparece. O resultado é exploratório: serve para achar defeito e calibrar, não para anunciar porcentagem.

**Regras fixadas antes:** parar se 3 execuções seguidas falharem por ambiente; falha de ambiente é registrada e não entra na média; nenhuma execução some.
**Leitura:** B ganha de A em 3 ou 4 tarefas → expandir para a fase 2. Empate com custo maior → a empresa vira ferramenta para tarefa grande ou sensível. A ganha → simplificar antes de acrescentar qualquer coisa.

### Roteamento (fase 6)
20 pedidos reais seus: 10 para ajustar, 10 guardados. Cada um escrito de 3 jeitos (direto, vago, com erro de digitação), 4 ambíguos e 4 em que nenhum agente deveria entrar. Mede-se fluxo, agentes e skill escolhidos contra o esperado. Pode ser rodado parando antes da implementação, o que barateia.

**Estado:** fase 8 APROVADA · fase 9 **PENDENTE DE EVIDÊNCIA** (protocolo pronto, sem orçamento autorizado).
