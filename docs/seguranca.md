# Segurança: o que é garantido e por quê

Cada proteção diz de onde vem a garantia. A distinção importa: um controle do sistema operacional não depende do modelo obedecer; uma instrução depende.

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

"Testado" significa coberto pela suíte em `testes/`. O que está como "instrução" depende do modelo seguir o prompt; é exatamente o que o [`evals/`](../evals) existe para medir.

## Limitações

- **Nenhum sistema é impossível de invadir.** Agentes não substituem pentest humano antes de operar com dinheiro ou dados sensíveis em escala.
- **O sandbox só protege se estiver ativo.** Sem `bubblewrap` e `socat`, os comandos rodam sem ele e a proteção de Bash cai para os filtros de texto, que são melhor esforço.
- **O filtro de comandos dos cargos de leitura é contornável** por quem se esforçar (ex.: script num arquivo novo). O que sustenta a garantia é a detecção no fim do agente, que bloqueia o commit, e não o filtro.
- **Revisor e construtor são o mesmo modelo.** O contrato e o portão impedem aprovação falsa ou desatualizada, mas não garantem que o revisor viu tudo. É isso que o eval mede.
- **O portão roda os testes isolados só no Linux com bubblewrap.** No macOS (ou com o bubblewrap bloqueado) eles rodam sem isolamento e o Claude Code mostra um aviso. A rede cortada não basta: as últimas 25 linhas da saída de um teste que falha voltam ao modelo. Por isso, no sandbox, os arquivos de segredo do projeto (`.env`, `.env.*` exceto example/sample/template, `*.pem`, `*.key`, `id_rsa*`, `credentials.*`, `secrets.*`, `service-account*.json`) aparecem vazios, e a cauda sempre passa pelo mascaramento do `escanear_segredos.py`. O mascaramento só reconhece formatos conhecidos (chaves AWS, Stripe, GitHub, JWT, URL de banco…): sem bubblewrap, um teste que imprima o `.env` devolve ao modelo senhas sem formato reconhecível. Olhe o diff antes de aprovar o commit.
- **Os hooks chamam `python3` e `git` pelo PATH herdado da sessão.** O `bwrap` e o `bash` do portão vêm só de caminhos fixos do sistema (`/usr/bin/bwrap`, `/bin/bash`…), nunca de dentro do projeto; mas um `python3` ou `git` falso que esteja antes no PATH (ex.: `.venv/bin` de código não revisado ativado antes de abrir o Claude Code) rodaria no lugar dos verdadeiros. Risco residual conhecido, anterior a esta versão.
- **O que foi e o que não foi medido** está em [auditoria da v3.1](auditorias/2026-10-v3.1.md): hooks dentro do Claude Code real e eval dos dois revisores foram medidos; o sandbox com isca, um `/feature` completo até o commit e colegas de agent team ainda não (o sandbox não iniciava na máquina da auditoria, por causa do AppArmor).
- **Agent teams é experimental** e tem limitações de retomada e encerramento.

As regras que os agentes recebem em cada projeto estão em [`projeto/.claude/SEGURANCA.md`](../projeto/.claude/SEGURANCA.md). Para relatar uma falha, veja [SECURITY.md](../SECURITY.md).
