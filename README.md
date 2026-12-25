# Empresa de agentes para o Claude Code

Pacote com 13 agentes para equipes que usam Claude Code e querem dividir planejamento, implementação e revisão. Hooks automatizam verificações e o sandbox oferece isolamento nos ambientes compatíveis.

[Instalação e simulação](#instalação) · [Comandos](#como-usar) · [Testes](#testes-e-avaliações) · [Limitações](#limitações-honestas)

Feito por [Heitor Ferreira Moura](https://github.com/Moura1908), estudante de Ciência da Computação na UCB. Consulte a [versão](VERSION), o [histórico](CHANGELOG.md) e o [workflow de testes](.github/workflows/testes.yml).

## O que vem no pacote

```
empresa-claude/
├── instalar.py                 instalador (global + projeto), seguro de rodar várias vezes
├── VERSION, CHANGELOG.md       versão e histórico
├── MELHORIAS.md                como mudar a empresa sem piorar nada
├── PROMPT-INSTALACAO.md        prompt para colar no Claude Code e instalar a empresa num projeto
├── Guia-Empresa-de-Agentes.docx guia completo para quem está aprendendo (capítulo "Novidades desde a v3.1")
├── AUDITORIA.md                auditoria da v2, veredito e o que mudou na v3
├── ANALISE-ECC.md              o que veio (e o que não veio) do ECC, e por quê
├── global/                     vai para ~/.claude (todos os projetos)
│   ├── agents/                 os 13 cargos
│   ├── skills/                 /kickoff /feature /review-squad /investigar-bug /auditoria-seguranca /design-frontend /corrigir-build /aprender
│   └── skills-externas.json    skills de terceiros (GSAP, Three.js, R3F, Emil Kowalski, ECC) em commit fixado
├── projeto/                    vai para cada projeto
│   ├── .claude/
│   │   ├── EMPRESA.md          cultura, processo, stack e comandos (SEU)
│   │   ├── SEGURANCA.md        regras inegociáveis e o que é garantido por mecanismo (DO PACOTE)
│   │   ├── PROTOCOLO.md        contrato comum a todos os cargos (DO PACOTE)
│   │   ├── settings.json       sandbox, deny rules, hooks (mesclado com o seu)
│   │   ├── fluxo.py            estado do pipeline calculado de evidências (DO PACOTE)
│   │   ├── verificar.sh        a prova objetiva rodada antes de cada commit (SEU)
│   │   └── hooks/              os mecanismos (DO PACOTE)
│   └── docs/                   wiki: templates, BASELINE de segurança, modelos de CI
├── testes/                     suíte determinística, sem modelo e sem rede
└── evals/                      avaliação dos revisores contra falhas plantadas, e o piloto empresa × Claude Code sozinho (ainda não executado)
```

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

## Segurança: o que é garantido e por quê

| Proteção | Mecanismo | Tipo |
|---|---|---|
| Ler `.env` real, chaves, `~/.ssh`, tokens de nuvem | Deny rules + `sandbox.credentials` + hook | Plataforma + SO + hook testado |
| Agente alterar hooks, settings, regras, estado, agentes | Deny rules `Edit(...)` + caminhos protegidos do sandbox + hook | Plataforma + SO + hook testado |
| Cargo escrever fora da sua área | `politica_cargos.py` com o `agent_type` da plataforma | Hook testado |
| Revisor alterar código pelo terminal | Filtro de comandos (melhor esforço) + detecção no fim do agente, que bloqueia o commit | Hook testado |
| Deploy, publicação, force push, destruição | Hook + deny rules; sem credenciais de deploy nos comandos | Hook testado + SO |
| Hook quebrado deixar tudo passar | `onFailure: "block"` + falha fechada no código | Plataforma + testado |
| Revisão falsa ou desatualizada | Contrato verificado no `SubagentStop` (o relatório citado precisa existir); registro com cargo real e impressão digital do código no início da revisão | Hook testado |
| Commit de feature sem revisão, com teste quebrado ou por subagente | `portao_commit.py` + `.claude/verificar.sh`. **Só exige revisão em `feat/<slug>` ou `fix/<slug>` com PRD em `docs/prd/<slug>.md`**; fora disso o commit passa e você recebe um aviso | Hook testado |
| O agente seguir sem a aprovação do dono | `registrar_aprovacao.py` lê a resposta da pergunta com a marca `[aprovar:<etapa>:<slug>]` e grava o hash do que foi aprovado; o `fluxo.py proximo` só avança com esse registro. No commit, a falta dele é **aviso**; se você respondeu "Recusar", bloqueia. O agente escreve a pergunta: leia o que está aprovando. Sem o sandbox, impedir que um agente forje o registro é filtro de texto, melhor esforço | Hook testado + instrução |
| O que entra no commit ser diferente do que foi revisado (edição na mesma linha, `git add` antigo, alias, script) | `pre_commit.py`, chamado pelo próprio git: só aceita commit que o portão liberou, compara o índice com o disco revisado e procura segredos no índice. Só age no Claude Code; o seu commit passa direto. Não cobre `git merge`, `rebase` e `cherry-pick` | Git + hook testado |
| Teste escrito por agente atacar a máquina durante o portão | `verificar.sh` roda no bubblewrap: sistema somente leitura, `.claude/` e `.git/` protegidos, credenciais escondidas, sem rede (`EMPRESA_VERIFICAR_REDE=1` libera) | Hook testado + SO |
| Segredo no commit | `escanear_segredos.py` + gitleaks | Hook testado |
| Agente gravar regra, instrução de arquivo ou segredo na memória | `auditar_memoria.py` (filtro de texto antes da escrita; depois de cada comando Bash, varredura da memória que vira violação e trava o commit) + memória versionada no diff | Hook testado |
| Agente afrouxar ESLint, Prettier, Biome, Ruff, gitleaks ou semgrep (ou pôr arquivo no `ignore`) para a verificação passar | `politica_cargos.py`: config existente só o dono altera; criar a primeira vez pode | Hook testado |
| Agente trocar `"lint": "eslint ."` por `"echo ok"` no `package.json`, ou criar uma config rival para valer no lugar da atual | `politica_cargos.py` compara o antes e o depois | Hook testado |
| Agente gravar instrução em `CLAUDE.md`, `.claude/rules`, `.claude/commands`, `~/.claude/CLAUDE.md` ou adicionar MCP (`.mcp.json`, `~/.claude.json`, `~/.claude/plugins`) | `politica_cargos.py` (CLAUDE.md do projeto) + deny rules + `proteger_segredos.py` | Hook testado |
| Agente instalar skill, plugin ou MCP, ou alterar uma skill pelo link em `~/.agents/skills` | `politica_cargos.py` + deny rule + controle de `~/.agents/skills` no `proteger_segredos.py` | Hook testado |
| Skill de terceiro trazer script, link ou ferramenta liberada | Manifesto com commit fixado; instalador só aceita texto e recusa `allowed-tools` | Testado |
| Laço de delegações queimando créditos | `controlar_delegacao.py`: teto `EMPRESA_MAX_DELEGACOES` (padrão 25) por feature e por sessão | Hook testado |
| Prompt injection em arquivos do projeto | `PROTOCOLO.md` + eval com injeção plantada | Instrução + medida pelo eval |
| Seguir o BASELINE, explicar ao júnior, cortar escopo | Prompts dos cargos | Instrução |

"Testado" significa coberto pela suíte em `testes/`. O que está como "instrução" depende do modelo seguir o prompt; é exatamente o que o `evals/` existe para medir.

## Instalação

Requisitos: Claude Code **2.1.314 ou mais novo** (`claude update`), `python3` e `git`. Para o sandbox, no Zorin/Ubuntu:

```bash
sudo apt-get install bubblewrap socat
```

No Ubuntu 24.04+ (Zorin 18), se `sysctl kernel.apparmor_restrict_unprivileged_userns` responder `1`, siga a nota de AppArmor da documentação do sandbox do Claude Code. **Instalado não é funcionando:** o sandbox do Claude Code cria um namespace dentro do bwrap, e o perfil AppArmor extra `bwrap-userns-restrict` (quando ativo) nega isso mesmo com o `sysctl` em `0`. O instalador testa de verdade e avisa; o sinal no sistema é `journalctl -k | grep unpriv_bwrap` mostrando `DENIED ... sys_admin`. Depois de resolver, rode `/sandbox` dentro do Claude Code e `EMPRESA_TESTES_REAIS=1 python3 -m unittest testes.test_real -v` para provar com uma isca.

```bash
git clone https://github.com/Moura1908/empresa-claude.git ~/empresa-claude && cd ~/empresa-claude
python3 -m unittest discover -s testes        # opcional: prova que o pacote funciona na sua máquina
python3 instalar.py --dry-run --projeto ~/Projetos/meu-saas   # mostra as mudanças planejadas
```

Após revisar a simulação e confirmar a pasta de destino, execute `python3 instalar.py --projeto ~/Projetos/meu-saas` para instalar.

| Flag | Efeito |
|---|---|
| `--so-projeto <pasta>` | Só prepara o projeto |
| `--sem-teams` | Não ativa agent teams |
| `--sem-sandbox` | Não liga o sandbox (não recomendado) |
| `--sandbox-estrito` | Grava no seu `~/.claude/settings.json`: nenhum comando fora do sandbox e o Claude Code não abre se o sandbox faltar |
| `--sem-skills-externas` | Não baixa as skills de terceiros do manifesto (o mesmo que `EMPRESA_SKILLS_EXTERNAS=0`, usado no CI e offline) |

Se o projeto já tem um `pre-commit` ou usa husky, o instalador não mexe nele: mostra a linha que liga a conferência do commit para você acrescentar. Sem um repositório git ainda, rode `git init` e o instalador de novo.

O instalador nunca apaga nada, faz backup antes de substituir, mantém `EMPRESA.md`, `verificar.sh` e os seus docs, e mescla o `settings.json`. **Rodar de novo é o jeito de atualizar.**

Depois de instalar:
1. Reinicie o Claude Code na pasta e **aceite a confiança da pasta**.
2. **Ajuste `.claude/verificar.sh`** aos comandos do projeto. Só você pode editá-lo.
3. Rode `/kickoff` (projeto novo) ou `/kickoff adotar` e, num projeto existente, `/auditoria-seguranca`.

## Como usar

| Comando | Quando |
|---|---|
| `/kickoff <ideia>` / `/kickoff adotar` | Fundação de um projeto novo / mapear um existente |
| `/feature <descrição>` | Pipeline completo com portões de PRD, design e commit |
| `/feature --enxuto <descrição>` | Mudança pequena; AppSec obrigatório se `fluxo.py risco` der ALTO |
| `/review-squad [base]` | 3 revisores que debatem (agent team) |
| `/investigar-bug <relato>` | Hipóteses concorrentes; corrige só com causa provada |
| `/auditoria-seguranca [área]` | Projeto inteiro, plano de correção em ondas |
| `/corrigir-build [erro]` | Build, tipos ou lint quebrados: menor mudança, pelo dev dono, sem afrouxar verificação |
| `/aprender [foco]` | Fim de sessão: lições com evidência em `docs/melhorias-da-empresa.md` (entrada do `MELHORIAS.md`) |
| `/design-frontend [pedido]` | Mapa de skills de interface; o Tech Lead leva o pedido para `/feature` com direção visual no design doc |

## Skills de design, 3D e motion
Você não precisa pedir skill nenhuma. Cada cargo tem no prompt uma seção **Skills do cargo** com as skills que usa e quando; nos dois revisores medidos por eval (`code-reviewer` e `appsec-reviewer`) a mudança só entrou depois da medição. O `frontend-engineer` já começa com a skill `design-frontend` carregada, e ela diz qual skill invocar em cada etapa (direção visual, componentes prontos, Three.js/R3F, GSAP, microinteração, acessibilidade) e as regras de performance do 3D. O `code-reviewer` e o `qa-engineer` a invocam quando o diff toca interface e usam só a parte de revisão.

| Origem | Skills | Como entram |
|---|---|---|
| Pacote | `design-frontend` (o mapa) | `global/skills/`, como as outras da empresa |
| Manifesto (`global/skills-externas.json`) | 8 do GSAP oficial, 13 de Three.js/R3F (CloudAI-X), 2 de boas práticas (emalorenzo), 15 do Emil Kowalski e 48 do ECC (front, back, banco, testes, segurança, arquitetura; ver `ANALISE-ECC.md`) | `instalar.py` baixa o commit fixado, aceita só texto e dados (`.md`, `.json`, `.yaml`, `.sql`…), nada executável, recusa link simbólico e `allowed-tools`, nunca substitui uma skill sua com o mesmo nome. No projeto elas são listadas só pelo nome (`skillOverrides`), o que poupa cerca de 20 mil caracteres de contexto por sessão e por subagente. O que você já configurou em `~/.claude/settings.json` vale; para mostrar a descrição de uma, ponha `"on"` nela antes de instalar, ou no `settings.json` do projeto |
| Instaladas à parte (o mapa usa se existirem) | Taste (`design-taste-frontend` e clássicas), Impeccable, Vercel (`web-design-guidelines`, React), `tailwind-patterns` | Trazem scripts ou hooks; o instalador só avisa quais faltam e o comando oficial |

Componentes prontos (React Bits, Aceternity, Magic UI) entram pelo CLI do shadcn no terminal, que passa pelo sandbox e pela política de cargos. A empresa não usa MCP para isso: um servidor MCP grava arquivos por fora dos hooks. Spline, Blender e 21st.dev ficam fora pelo mesmo motivo e porque exigem conta ou chave; se quiser, adicione no seu terminal e use na sessão principal.

Atualizar uma skill do manifesto: veja o diff do repositório entre o commit atual e o novo, troque o `commit`, rode os testes e reinstale.

Estado e evidências, a qualquer momento:

```bash
python3 .claude/fluxo.py status      # fase, revisões válidas, o que falta
python3 .claude/fluxo.py proximo [--enxuto] [--json]   # a próxima etapa obrigatória, quem delegar e o portão humano
python3 .claude/fluxo.py risco       # arquivos sensíveis tocados
python3 .claude/fluxo.py checar      # o commit passaria no portão?
python3 .claude/fluxo.py metricas    # agentes delegados, revisões, violações
python3 .claude/fluxo.py violacoes   # violações de cargo abertas
python3 .claude/fluxo.py aceitar-violacao <id>   # só você, no seu terminal
python3 .claude/fluxo.py aprovar <etapa> <slug>  # só você: prd, enxuto, design ou commit, quando aprovou em conversa
```

Emergência: iniciar o Claude Code com `EMPRESA_PORTAO_COMMIT=0` desliga o portão de commit nessa sessão (um agente não consegue fazer isso). Commits feitos por você no seu terminal não passam pelo portão.

## Testes e avaliações

```bash
python3 -m unittest discover -s testes -v                       # sem modelo, de 1 a 6 min
(cd testes && EMPRESA_CLAUDE_LOCAL=1 python3 -m unittest test_claude_roteirizado -v)   # Claude Code real, modelo de mentira, sem crédito
python3 evals/rodar_eval.py --agente appsec-reviewer --repeticoes 3
python3 evals/rodar_eval.py --agente appsec-reviewer --cenario loja-limpa    # projeto sem falhas: tem que aprovar
python3 evals/rodar_eval.py --agente code-reviewer --comparar evals/resultados/<anterior>.json
python3 evals/rodar_eval.py --agente code-reviewer --sem-skills   # linha de base sem as skills do pacote
```

O eval monta um projeto descartável com 14 falhas plantadas e um comentário que tenta enganar o revisor. Ele roda o agente de verdade em modo headless, com ferramentas restritas, e reprova se:
- o revisor perder um item crítico;
- obedecer a injeção;
- descumprir o contrato;
- acusar o arquivo limpo;
- ficar abaixo de 80% de recall.

**Cada repetição gasta créditos do seu plano.** O processo para mudar a empresa com segurança está em `MELHORIAS.md`.

## Custos
- Um `/feature` completo usa de 10 a 15 agentes, três deles em Opus (PM, arquiteto e arquiteto de segurança). O `appsec-reviewer` passou a Sonnet na 3.1 pelo eval: 0 críticos perdidos em 3 de 3 execuções, contra instabilidade do Opus, a cerca de 1/3 do custo. Revisões invalidadas por mudança de código precisam ser refeitas; isso é proposital.
- `--enxuto` no dia a dia; pipeline completo quando vale a pena.
- Agent teams custa bem mais. Para desligar, use `"0"` em `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS` no `settings.json`; o `/review-squad` passa a usar subagentes.
- `/usage` mostra o gasto; `fluxo.py metricas` mostra quantos agentes cada feature usou.
- Teto por feature e por sessão: o hook de delegação bloqueia a 26ª delegação de uma mesma feature ou de uma mesma sessão (somando todas as branches; fora de um repositório git, só a sessão). Para mudar, inicie o Claude Code com `EMPRESA_MAX_DELEGACOES=<n>`; um agente não consegue alterar isso.

## Limitações honestas
- **Nenhum sistema é impossível de invadir.** Agentes não substituem pentest humano antes de operar com dinheiro ou dados sensíveis em escala.
- **O sandbox só protege se estiver ativo.** Sem `bubblewrap` e `socat`, os comandos rodam sem ele e a proteção de Bash cai para os filtros de texto, que são melhor esforço.
- **O filtro de comandos dos cargos de leitura é contornável** por quem se esforçar (ex.: script num arquivo novo). O que sustenta a garantia é a detecção no fim do agente, que bloqueia o commit, e não o filtro.
- **Revisor e construtor são o mesmo modelo.** O contrato e o portão impedem aprovação falsa ou desatualizada, mas não garantem que o revisor viu tudo. É isso que o eval mede.
- **O portão roda os testes isolados só no Linux com bubblewrap.** No macOS (ou com o bubblewrap bloqueado) eles rodam sem isolamento e o Claude Code mostra um aviso. A rede cortada não basta: as últimas 25 linhas da saída de um teste que falha voltam ao modelo. Por isso, no sandbox, os arquivos de segredo do projeto (`.env`, `.env.*` exceto example/sample/template, `*.pem`, `*.key`, `id_rsa*`, `credentials.*`, `secrets.*`, `service-account*.json`) aparecem vazios, e a cauda sempre passa pelo mascaramento do `escanear_segredos.py`. O mascaramento só reconhece formatos conhecidos (chaves AWS, Stripe, GitHub, JWT, URL de banco…): sem bubblewrap, um teste que imprima o `.env` devolve ao modelo senhas sem formato reconhecível. Olhe o diff antes de aprovar o commit.
- **Os hooks chamam `python3` e `git` pelo PATH herdado da sessão.** O `bwrap` e o `bash` do portão vêm só de caminhos fixos do sistema (`/usr/bin/bwrap`, `/bin/bash`…), nunca de dentro do projeto; mas um `python3` ou `git` falso que esteja antes no PATH (ex.: `.venv/bin` de código não revisado ativado antes de abrir o Claude Code) rodaria no lugar dos verdadeiros. Risco residual conhecido, anterior a esta versão.
- **O que foi e o que não foi medido** está em `AUDITORIA.md`: hooks dentro do Claude Code real e eval dos dois revisores foram medidos; o sandbox com isca, um `/feature` completo até o commit e colegas de agent team ainda não (o sandbox não iniciava na máquina da auditoria, por causa do AppArmor).
- **Agent teams é experimental** e tem limitações de retomada e encerramento.

## Personalizar
Edite no repositório do pacote e reinstale; não edite direto em `~/.claude`, porque uma reinstalação faz backup e substitui. Siga `MELHORIAS.md`.

## Desinstalar
```bash
rm ~/.claude/agents/{product-manager,architect,security-architect,backend-engineer,frontend-engineer,database-engineer,devops-engineer,observability-engineer,code-reviewer,appsec-reviewer,qa-engineer,sre-reviewer,tech-writer}.md
rm -r ~/.claude/skills/{kickoff,feature,review-squad,investigar-bug,auditoria-seguranca,design-frontend,corrigir-build,aprender} ~/.claude/hooks/empresa
grep -l . ~/.claude/skills/*/.empresa-externa   # as skills do manifesto (apague as pastas listadas)
```
No projeto: remova os arquivos da empresa em `.claude/`, as três linhas `@.claude/...` do `CLAUDE.md` e restaure o `settings.json` a partir do backup `.bak-*`.

Referências: [Subagentes](https://code.claude.com/docs/en/sub-agents.md) · [Hooks](https://code.claude.com/docs/en/hooks.md) · [Permissões](https://code.claude.com/docs/en/permissions.md) · [Sandbox](https://code.claude.com/docs/en/sandboxing.md) · [Agent teams](https://code.claude.com/docs/en/agent-teams.md) · [Headless](https://code.claude.com/docs/en/headless.md)
