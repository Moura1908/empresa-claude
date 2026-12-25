# 01 — Mapa do sistema (fases 0, 1 e 2)

Commit auditado: `a54b6666b4d8a29e7a8f3d876469b90bfe524447` (branch `main`, 20/12/2026, versão 3.9.0). Reconstruído a partir do código; os documentos só foram usados depois, para conferir a intenção.

## 1. Linha de base (fase 0)

| Item | Valor |
|---|---|
| Clone | limpo, sem alteração local; o original continuou intacto até o fim (`git status` vazio, mesmo HEAD) |
| Ambiente do teste | container Ubuntu 24.04, Python 3.13, Git 2.43, Node 22, **Claude Code 2.1.358**, bubblewrap e socat instalados só no container |
| Mínimo declarado | Claude Code 2.1.295, python3, git; bubblewrap e socat para o sandbox |
| Suíte | 165 testes: 163 passam, 2 pulados (gastam créditos). 154 passam e 11 pulam sem bubblewrap |
| Custo da auditoria em modelo | nenhum `claude` contra a API real. O Claude Code foi rodado de verdade contra um modelo falso local, roteirizado (`experimentos/harness/`) |
| Não testado | sua máquina (Zorin, AppArmor), macOS, agent teams, um `/feature` real completo |

Outras branches: `empresa-codex` (1 commit atrás e 2 à frente da main, 34 arquivos diferentes), `feat/skills-design-3d` e `docs/padrao-github` (já incorporadas). Não há nenhuma tag nem release.

## 2. Inventário e cobertura (fase 1)

106 arquivos versionados. Leitura integral, salvo indicação.

| Componente | Arquivos | Responsabilidade | Quem usa | Cobertura |
|---|---|---|---|---|
| `projeto/.claude/hooks/_empresa.py` | 1 (622 linhas) | Núcleo: áreas por cargo, análise de comando, impressão digital, contrato, prontidão | todos os hooks, `fluxo.py`, `rodar_eval.py` | integral |
| Outros hooks | 7 | proteção de segredos, política de cargos, memória, portão, registro, delegação, lint | `settings.json`; dois também em `~/.claude/hooks/empresa` | integral |
| `fluxo.py` | 1 | estado e próxima etapa | Tech Lead e skills | integral |
| `verificar.sh` | 1 | prova objetiva antes do commit | portão | integral |
| `settings.json` | 1 | deny rules, sandbox, hooks, agent teams | Claude Code | integral |
| `EMPRESA/SEGURANCA/PROTOCOLO.md` | 3 | regras carregadas em toda sessão e todo subagente | `CLAUDE.md` do projeto | integral |
| `global/agents` | 13 | cargos | sessão principal | integral |
| `global/skills` | 8 | comandos | dono e agentes | integral |
| `global/skills-externas.json` | 1 | 86 skills de 5 repositórios, por commit fixado | instalador | integral; das 86 skills, só `security-review` foi lida, em parte, e o tamanho de todas foi medido |
| `instalar.py` | 1 (536 linhas) | instalação, mesclagem, validação de skills | dono | integral |
| `projeto/docs` | 11 | templates e BASELINE | cargos | integral |
| `testes/` | 11 | suíte, 2 testes reais e 1 ensaio ponta a ponta | CI | integral |
| `evals/` | 31 | cenário, gabarito, avaliador, 14 resultados | dono | código e gabarito integral; dos resultados, todas as pontuações e parte dos textos |
| Documentos da raiz | 8 | README, AUDITORIA, ANALISE-ECC, MELHORIAS, CHANGELOG… | pessoas | integral |
| `Guia-Empresa-de-Agentes.docx` | 1 | guia do usuário | pessoas | **não lido** (derivado do README; risco: desatualizar sem teste) |
| `.impeccable/hook.cache.json` | 1 | cache vazio de outra ferramenta, versionado sem uso | ninguém | integral; pode sair |

Branch `empresa-codex`: só inspecionada estruturalmente. Conferi que os defeitos D-01, D-02 e D-03 também estão lá.

## 3. Arquitetura real

```mermaid
flowchart TB
  subgraph Pacote
    I[instalar.py]
    M[skills-externas.json]
  end
  subgraph Home["~/.claude (todos os projetos)"]
    A[13 agentes]
    S[8 skills + 86 de terceiros]
    PG[politica_cargos.py global]
  end
  subgraph Projeto
    C[CLAUDE.md importa 3 regras]
    ST[settings.json: deny, sandbox, hooks]
    H[hooks]
    F[fluxo.py]
    V[verificar.sh do dono]
    E[(.claude/estado, só hooks escrevem)]
    D[(docs/: PRD, design, threat model, reviews)]
  end
  I --> A & S & PG & C & ST & H & F
  M --> I
  TL[Sessão principal: Tech Lead] -->|Agent| A
  A -->|PreToolUse| PG --> H
  TL -->|PreToolUse| H
  H --> E
  F --> E & D
  TL -->|git commit| P[portao_commit.py] --> E & D & V
```

### Contratos entre componentes

| De → para | Contrato | Garantido por |
|---|---|---|
| Revisor → hook | bloco `empresa:resultado` (JSON) na última mensagem | validação de formato e coerência; **não** confere se os comandos rodaram nem se o relatório existe |
| Hook → portão | `resultados.jsonl` com cargo da plataforma e impressão digital | código; a impressão é a do **fim** da revisão (D-03) |
| Documentos → fluxo | existência de `docs/{prd,design,security}/<slug>.md` | só a existência do arquivo, nunca o conteúdo |
| Branch → tudo | `feat/<slug>` ou `fix/<slug>` | expressão regular; outro nome desliga o portão de revisões (D-06) |
| Dono → pipeline | aprovação por AskUserQuestion | instrução no prompt; sem registro (D-13) |

### Impressão digital
SHA-256 de: commit-base com a main + (nome, conteúdo **em disco**) de cada arquivo alterado. Ficam fora: `docs/`, `.claude/`, todo `.md`, ignorados pelo git e, para todos menos o QA, qualquer caminho com pasta `test(s)/`, `spec(s)/`, `e2e/`.

## 4. Fluxos (caminho observado no código)

| # | Fluxo | Caminho real | Lacuna |
|---|---|---|---|
| 1 | Projeto novo | `instalar.py --projeto`: 35 s, 297 linhas de saída, 15 avisos | nenhum resumo do que é essencial |
| 2 | Projeto existente | mescla `settings.json` com backup; anexa a `CLAUDE.md` e `.gitignore` **sem** backup (D-19) | — |
| 3 | `/kickoff` | conduzido por prompt; PRD em `docs/prd/mvp.md` | não manda criar `feat/mvp`: o commit da fundação sai sem revisão exigida |
| 4 | `/feature` | `fluxo.py proximo` devolve uma etapa por vez; portão exige code, qa, appsec, sre | aprovações não registradas; etapa 7 passa só por **pedir** o tech-writer (D-24) |
| 5 | `/feature --enxuto` | mini-PRD → dev → code e qa (appsec se risco ALTO) | nada sinaliza código escrito antes da aprovação |
| 6 | `/review-squad` | agent teams ou subagentes | não alimenta o portão (declarado); gasta duas vezes |
| 7 | `/investigar-bug` | 3 hipóteses, correção, revisores pedidos por texto | não cria PRD nem `fix/<slug>`: **revisão não é exigida** |
| 8 | `/corrigir-build` | agrupa erros, delega | idem |
| 9 | Interface | `frontend-engineer` com o mapa pré-carregado (~3 mil tokens) | benefício nunca medido |
| 10 | `/aprender` | escreve em `docs/melhorias-da-empresa.md` | nada verifica se a entrada vira mudança |
| 11 | Retomada | `fluxo.py proximo` pelas evidências; testado e determinístico | `--enxuto` não fica salvo: sem a flag, volta ao completo |
| 12 | Atualização | rodar de novo | arquivos aposentados continuam ativos; o projeto não sabe a própria versão (D-19) |
| 13 | Sem skills externas | funciona; os prompts mandam seguir sem elas | — |
| 14 | Opcional ausente | sem bubblewrap: avisa e roda sem isolamento; sem gitleaks: avisa | sem lint/testes detectados: diz "tudo certo" (D-05) |

```mermaid
sequenceDiagram
  participant TL as Tech Lead
  participant CC as Claude Code
  participant H as Hooks
  participant R as Revisor (segundo plano)
  participant D as Dev
  TL->>CC: Agent(code-reviewer)
  CC->>H: SubagentStart: instantâneo do código
  R->>R: lê o código v1
  D->>CC: Write: código v2
  R->>CC: APROVADO
  CC->>H: SubagentStop: grava a impressão digital de v2
  Note over H: v2 fica "igual ao revisado"; ninguém leu v2 (D-03)
```

## 5. Invariantes

| Propriedade | Situação |
|---|---|
| Revisão corresponde à versão analisada | **quebrada** se o código muda durante a revisão (D-03) |
| Mudança relevante invalida a revisão | **quebrada** para nomes com acento (D-01) e pastas `tests/`, `spec/` de produto (D-23) |
| O commit leva o que foi revisado | **quebrada**: edição na mesma linha do commit (D-04) e índice diferente do disco (D-29) |
| Retomada sem perder decisões | vale para documentos e revisões; não para aprovações humanas |
| Opcional ausente tem efeito previsível | vale, com exceção do `verificar.sh` vazio |
| Conclusão exige os critérios | vale dentro de `feat|fix/<slug>` com PRD; fora disso, não |
| Hook quebrado bloqueia | vale (testado) |
| Agente não altera os controles | vale com sandbox (testado no Claude Code real); sem ele, só contra texto reconhecível |

**Estado:** fase 0 APROVADA · fase 1 APROVADA COM RESSALVAS (docx e corpo das skills de terceiros não lidos) · fase 2 APROVADA.
