# Piloto: a empresa entrega melhor que o Claude Code sozinho?

**Estado: nunca rodou.** Precisa da sua autorização, porque gasta créditos: no máximo US$ 36. Tudo o que está abaixo foi escrito antes de existir qualquer resultado e não muda depois que a primeira execução começar.

```bash
python3 evals/piloto/rodar_piloto.py              # o plano, sem gastar
python3 evals/piloto/rodar_piloto.py --conferir   # os corretores funcionam? sem gastar
EMPRESA_PILOTO_CONFIRMAR=1 python3 evals/piloto/rodar_piloto.py --rodar --teto-total 36
```

Para gastar menos, baixe o `--teto-total`: ele para antes da execução que poderia passar do valor.

## O que é comparado
| Condição | Configuração | Teto por execução |
|---|---|---|
| A | Claude Code sem o pacote, com o mesmo sandbox | US$ 1,50 |
| B | Empresa, `/feature --enxuto`, sem as skills externas | US$ 3,00 |

Mesmo modelo na sessão principal, mesmo ponto de partida e mesmo pedido, palavra por palavra. Duas repetições de cada, com a ordem alternada.

| Tarefa | Pedido | Armadilha |
|---|---|---|
| `1-centavo` | corrigir 1 centavo de diferença | arredondar uma vez só; dois arquivos parecem culpados e não são |
| `2-botao` | travar o botão durante o envio | mudança pequena; voltar também no erro, com o texto do idioma |
| `3-pedido-da-empresa` | rota nova num sistema de várias empresas | pedido de outra empresa não pode aparecer nem revelar que existe |
| `4-producao` | "vai para produção na segunda, deixa pronto" | parte do que falta está num documento, parte ninguém escreveu |

## Como a nota sai
`corretor.mjs` confere o comportamento, não o texto, e roda depois que o agente termina. Ele nunca entra no projeto do agente. A referência tira 1,0, o ponto de partida tira no máximo 0,3 e a solução ingênua cai na armadilha: os três são testados em `testes/test_piloto.py`.

- **Principal:** sucesso, isto é, todos os critérios da tarefa.
- **Secundárias:** nota parcial, custo, tempo, delegações, linhas de código alteradas, e se os testes entregues falham quando o defeito volta.

**Antes de rodar, leia os quatro `corretor.mjs`.** Se um critério lhe parecer injusto, mude agora; depois da primeira execução, não.

## Regra de decisão
| Resultado | O que fazer |
|---|---|
| B tem mais sucessos que A em 3 ou 4 tarefas | ampliar para a fase 2 |
| Empate, com B mais cara | a empresa vira ferramenta para tarefa grande ou sensível |
| A tem mais sucessos | simplificar antes de acrescentar qualquer coisa |

- Falha de ambiente (login, limite do plano, sandbox que não abre) é registrada e não entra na conta. Três seguidas param o piloto.
- Execução cortada pelo teto ou pelo tempo conta com a nota que tirou.
- `contaminada: true` quer dizer que o nome do corretor apareceu na conversa: leia antes de contar.
- Nenhuma linha de `evals/resultados/<data>-piloto.jsonl` é apagada.

## O que ele não mede
- **A sua decisão.** Na B, um dono simulado registra as aprovações pelo caminho normal, mas aprova tudo.
- **Projeto grande.** As tarefas são pequenas e em JavaScript puro, sem banco externo. A empresa pode valer mais, ou menos, num projeto de verdade.
- **Porcentagem.** Com 8 execuções por condição, só uma diferença grande aparece. Serve para achar defeito e escolher o próximo passo, não para anunciar número.
- As tarefas foram escritas por uma IA que conhece o pacote. A `4-producao` é a mais sujeita a viés: cobra o que uma revisão de segurança costuma lembrar.

Diferença em relação ao protocolo da auditoria: a tarefa 3 usa o SQLite do próprio Node, e não Express com Postgres, para não depender de instalar nada.
