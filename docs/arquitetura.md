# Arquitetura

A ideia central: **o estado do processo sai de evidências, nunca do que um agente diz que fez.** Documento existe ou não existe; a revisão vale para uma impressão digital do código ou não vale.

## Do pedido ao commit

```mermaid
flowchart TD
    A["Pedido do dono"] --> B["PRD<br/>product-manager"]
    B --> C{"Dono aprova<br/>o escopo?"}
    C -- "não" --> B
    C -- "sim" --> D["Design e threat model<br/>architect + security-architect"]
    D --> E{"Dono aprova<br/>o design?"}
    E -- "não" --> D
    E -- "sim" --> F["Implementação<br/>agentes de execução"]
    F --> G["Revisões em paralelo<br/>code + appsec + QA"]
    G -- "achado bloqueante" --> F
    G -- "aprovado" --> H["Prontidão e documentação<br/>sre-reviewer + tech-writer"]
    H --> I{"Dono aprova<br/>o commit?"}
    I -- "não" --> F
    I -- "sim" --> J["Portão confere tudo<br/>e o git confere de novo"]
    J --> K["Commit"]
```

No modo `--enxuto`, o Tech Lead escreve um mini-PRD e o fluxo pula design, threat model, prontidão e documentação. O `appsec-reviewer` continua obrigatório quando `fluxo.py risco` dá ALTO.

## Quem confere o quê

```mermaid
sequenceDiagram
    participant A as Agente
    participant H as Hooks
    participant E as Estado (.claude/estado)
    participant G as git
    A->>H: começa a revisar
    H->>E: grava a impressão digital do código
    A->>H: entrega o relatório
    H->>E: grava veredito, cargo real e se o código mudou no meio
    A->>H: tenta commitar
    H->>E: as revisões valem para o código de agora?
    H->>H: verificar.sh isolado e scanner de segredos
    H->>G: libera
    G->>H: pre-commit: o índice é o que foi revisado?
    G-->>A: commit feito ou recusado
```

## As peças

| Peça | Papel |
|---|---|
| [`global/agents/`](../global/agents) | os 13 cargos: prompt, modelo e ferramentas de cada um |
| [`global/skills/`](../global/skills) | os comandos que conduzem o processo |
| [`projeto/.claude/fluxo.py`](../projeto/.claude/fluxo.py) | calcula a próxima etapa a partir das evidências |
| [`projeto/.claude/hooks/`](../projeto/.claude/hooks) | impõem as regras: quem escreve onde, o que é revisão válida, o que entra no commit |
| [`projeto/.claude/settings.json`](../projeto/.claude/settings.json) | liga os hooks, o sandbox e as regras de negação |
| [`projeto/docs/`](../projeto/docs) | modelos de PRD, design, threat model, ADR e a BASELINE de segurança |
| [`instalar.py`](../instalar.py) | copia, mescla e faz backup, sem apagar nada |

## Decisões que explicam o resto

- **Aprovação amarrada ao código.** Uma revisão aprova uma impressão digital. Mudou uma linha, a aprovação caduca. É mais caro e é o ponto do projeto.
- **Vale o código do início da revisão.** Se alguém altera o código enquanto o revisor lê, ele não revisou o que está lá.
- **Dois portões.** O hook lê o texto do comando e pode ser enganado por um apelido do git; por isso o próprio git confere de novo.
- **Falha fechada.** Hook que quebra bloqueia. Dúvida vira mais processo, não menos.
- **Commits do dono passam direto.** O pacote controla agentes, não você.

A tabela completa de proteções e limites está em [seguranca.md](seguranca.md).
