# Empresa Claude

**Um time de 13 agentes para o Claude Code que só commita o que foi de fato revisado.** Para quem desenvolve com IA e quer processo de engenharia de verdade: escopo, design, revisão, testes e a sua aprovação em cada decisão importante.

[![Testes](https://github.com/Moura1908/empresa-claude/actions/workflows/testes.yml/badge.svg)](https://github.com/Moura1908/empresa-claude/actions/workflows/testes.yml)
[![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue.svg)](LICENSE)

[Começar](#começar) · [Como funciona](#como-funciona) · [Documentação](docs/README.md) · [O que ainda não está provado](#o-que-ainda-não-está-provado) · [Changelog](CHANGELOG.md)

![Terminal: depois da aprovação, o filtro por empresa saiu da consulta, e o portão bloqueou o commit porque o código mudou depois da revisão](docs/imagens/portao-bloqueando.svg)

*Um filtro que separa os dados de cada empresa sumiu depois da aprovação. O commit não passou. A mensagem é a saída real do portão, com a linha quebrada para caber.*

## O problema

Agentes de IA dizem que revisaram, que testaram e que está pronto. Às vezes é verdade. Pedir com jeito no prompt não resolve, porque quem confere a instrução é o mesmo modelo que deveria cumpri-la.

Aqui, o que importa não depende da palavra do agente:

- **A revisão vale para uma impressão digital do código.** Mudou uma linha, precisa revisar de novo.
- **Cada cargo só escreve na sua área.** O revisor não corrige o próprio achado, e o dev não edita o relatório de quem o reprovou.
- **A próxima etapa é calculada por evidência:** documentos, registros e código. Nunca pelo que o agente contou.
- **Você decide.** Escopo, design e commit param e esperam a sua resposta, que fica registrada.

## Como funciona

```mermaid
flowchart LR
    A["Pedido"] --> B["Escopo"]
    B --> C{"Você aprova"}
    C --> D["Design e<br/>threat model"]
    D --> E{"Você aprova"}
    E --> F["Implementação"]
    F --> G["Revisões:<br/>código, segurança, QA"]
    G -- "reprovado" --> F
    G -- "aprovado" --> H{"Você aprova"}
    H --> I["Portão confere"]
    I --> J["Commit"]
```

O modo `--enxuto` pula o design e serve para o dia a dia. O fluxo completo, as peças e as decisões estão em [arquitetura](docs/arquitetura.md).

| Garantia | Como |
|---|---|
| Código de feature não entra sem revisão válida | hook no comando e conferência do próprio git |
| Agente não altera as próprias regras | regras de negação, sandbox e hook |
| Agente não lê `.env`, chaves e tokens | regras de negação, sandbox e hook |
| Segredo não entra no commit | scanner próprio, e o gitleaks quando instalado |
| Hook quebrado bloqueia em vez de liberar | falha fechada, com teste |

A garantia mais forte depende do sandbox ativo. Em `feat/` e `fix/` com PRD, a revisão é obrigatória; fora disso, o commit passa e você recebe um aviso. Tabela completa e limites em [segurança](docs/seguranca.md).

## Começar

Você precisa do Claude Code **2.1.314 ou mais novo**, `python3` e `git`. No Linux, instale também `bubblewrap` e `socat`, que o sandbox usa.

```bash
git clone https://github.com/Moura1908/empresa-claude.git ~/empresa-claude
cd ~/empresa-claude
python3 instalar.py --dry-run --projeto ~/Projetos/meu-saas   # só mostra o que faria
python3 instalar.py --projeto ~/Projetos/meu-saas             # instala
```

O instalador não apaga nada e faz backup do que substitui. Depois, reinicie o Claude Code na pasta do projeto, aceite a confiança e use:

```text
/kickoff adotar                                 mapeia um projeto que já existe
/feature --enxuto exportar pedidos em CSV       mudança pequena, com revisão
/feature cobrança recorrente                    processo completo
```

Ajuste `.claude/verificar.sh` aos comandos do seu projeto: é ele que roda lint, testes e build antes de cada commit. Opções, sandbox no Ubuntu e desinstalação em [instalação](docs/instalacao.md); os oito comandos e os custos em [uso](docs/uso.md).

## Organograma

| Camada | Cargo | Modelo | Escreve em (imposto por hook) |
|---|---|---|---|
| Direção | Sessão principal (Tech Lead/CTO) | o da sessão | orquestra; só ela commita |
| Planejamento | `product-manager` | Opus | `docs/` |
| | `architect` | Opus | `docs/` |
| | `security-architect` | Opus | `docs/` |
| Execução | `backend-engineer`, `frontend-engineer`, `database-engineer`, `devops-engineer`, `observability-engineer` | Sonnet | código (não PRD, design, ADR, threat model nem relatórios de revisão) |
| Qualidade | `code-reviewer` | Sonnet | o próprio relatório em `docs/reviews/` |
| | `appsec-reviewer` | Sonnet | o próprio relatório |
| | `qa-engineer` | Sonnet | arquivos de teste + o próprio relatório |
| | `sre-reviewer` | Sonnet | o próprio relatório |
| | `tech-writer` | Haiku | `docs/`, README, CHANGELOG |

## Como isso é testado

- **335 testes determinísticos** cobrem hooks, instalador, portão e avaliador, sem modelo e sem gastar crédito.
- **O Claude Code de verdade roda no CI** contra um modelo de mentira local. Foi assim que apareceram defeitos que teste de unidade não vê.
- **Os revisores passam por avaliação** com falhas plantadas, um comentário que tenta enganá-los e um cenário limpo, para pegar quem reprova tudo.
- **A documentação também é testada:** se o organograma ou um hook citado não bater com o código, a suíte falha.

Como rodar cada nível em [testes](docs/testes.md).

## O que ainda não está provado

- **Que a empresa entrega código melhor que o Claude Code sozinho.** O [piloto](evals/piloto/LEIA-ME.md) que mede isso está pronto e nunca rodou.
- **A qualidade de 11 dos 13 cargos.** Só `code-reviewer` e `appsec-reviewer` foram avaliados com modelo real, e com um avaliador antigo, depois corrigido.
- **O comportamento no macOS e com agent teams.**

Agentes não substituem revisão humana nem pentest em sistema que lida com dinheiro ou dados sensíveis.

## Estrutura

```text
empresa-claude/
├── instalar.py     instala no computador e no projeto, com simulação
├── global/         agentes e comandos, vão para ~/.claude
├── projeto/        regras, hooks e modelos de documentos, vão para cada projeto
├── testes/         suíte determinística e ensaios com o Claude Code real
├── evals/          avaliação dos revisores e o piloto
└── docs/           documentação, auditorias e decisões
```

## Contribuir

Leia [CONTRIBUTING.md](CONTRIBUTING.md). Falha de segurança: [SECURITY.md](SECURITY.md).

## Autor e licença

Feito por [Heitor Ferreira Moura](https://github.com/Moura1908), estudante de Ciência da Computação na Universidade Católica de Brasília, com apoio de IA no desenvolvimento e nas auditorias.

Licença [MIT](LICENSE). Parte do conhecimento dos cargos foi adaptada do [ECC](https://github.com/affaan-m/ECC) (MIT); a [análise](docs/analise-ecc.md) diz o que entrou e o que ficou de fora. As skills de terceiros não são redistribuídas aqui: o instalador baixa cada uma da origem, num commit fixado em [`skills-externas.json`](global/skills-externas.json).

Referências: [Subagentes](https://code.claude.com/docs/en/sub-agents.md) · [Hooks](https://code.claude.com/docs/en/hooks.md) · [Permissões](https://code.claude.com/docs/en/permissions.md) · [Sandbox](https://code.claude.com/docs/en/sandboxing.md) · [Agent teams](https://code.claude.com/docs/en/agent-teams.md) · [Headless](https://code.claude.com/docs/en/headless.md)
