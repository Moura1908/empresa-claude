# Usar a empresa com o Codex

A empresa pode trabalhar pelo Claude Code ou diretamente pelo Codex CLI/app. O dono continua tomando decisões e aprovando os portões; os agentes cuidam das tarefas que recebem.

## Papéis

No Claude Code, a sessão principal é o Tech Lead: planeja, distribui, integra e revisa. Os cinco devs e a escrita de testes pelo QA são encaminhados pelo plugin Codex for Claude Code. O Codex tem seu próprio sandbox para essas tarefas.

No Codex solo, a sessão principal continua sendo o Tech Lead e os agentes personalizados fazem o trabalho diretamente. Os revisores rodam com modelo distinto do construtor, o que ajuda a revisão independente. Leia `.claude/EMPRESA.md`, `.claude/SEGURANCA.md` e `.claude/PROTOCOLO.md`: eles são a fonte única das regras e do processo.

## Como a delegação funciona

```text
Claude Code: Tech Lead → agente encaminhador → codex-companion → Codex com escrita
                                      ↓
                    hooks de início/fim registram e conferem

Codex solo: Tech Lead → agente personalizado → alterações → revisão e portões
```

No Claude, a tarefa completa fica registrada em `docs/tarefas/<slug>/<nn>-<cargo>.md`. O Tech Lead passa ao agente o caminho e a lista exata de arquivos autorizados. O encaminhador inicia o Codex com escrita, espera o job e compara o estado antes e depois; fora da lista ou mudança em controle bloqueia a entrega. O hook `SubagentStop` mantém o registro oficial de delegações e violações.

## Instalação

1. Instale Python 3, Git, o Codex CLI e o Claude Code. Para encaminhar tarefas do Claude, instale o plugin:

   ```text
   /plugin marketplace add openai/codex-plugin-cc
   /plugin install codex@openai-codex
   /codex:setup
   ```

2. Na raiz deste pacote, rode `python3 instalar.py --projeto /caminho/do/projeto`. O instalador cria os agentes em `~/.codex/agents`, instala os hooks do projeto e mescla o bloco gerenciado no `AGENTS.md`.
3. Autentique o CLI com `codex login` e confira `codex login status`.
4. Abra `codex` na pasta do projeto, confie no projeto e aprove os hooks em `/hooks`.

Para instalar sem os recursos do Codex, use `--sem-codex`. `--dry-run` simula sem escrever.

## Uso

### Claude Code

Use os comandos da empresa, como `/feature`. O Tech Lead grava a tarefa integral em `docs/tarefas/` e inclui a lista exata de arquivos em cada delegação. Os encaminhadores dos devs e da escrita de testes chamam o companion. Se um encaminhador devolver código 3 ou 4, a conferência encontrou alteração fora da lista ou em arquivo de controle; pare e mostre o achado ao dono.

### Codex solo

Abra o Codex na raiz preparada e use uma skill da empresa, por exemplo `$feature`. A sessão principal escolhe as próximas etapas com `python3 .claude/fluxo.py proximo`, cria os agentes personalizados quando precisar delegar, pergunta ao dono nos portões e aguarda aprovação antes de commitar. Não use `codex_delegar.py` dentro do Codex.

## Limitações

- Hooks do Codex são uma guarda, não uma fronteira completa. O sandbox `workspace-write` do Codex pode ler fora do projeto.
- Os hooks só atuam depois de o projeto ser confiado e os hooks aprovados em `/hooks`. Sem isso, as proteções do Codex não rodam; no fluxo encaminhado ainda há a conferência de `codex_delegar.py` e o `SubagentStop` do Claude Code.
- No modo solo, se os hooks não estiverem aprovados, não conte com os bloqueios de segredo, controle e commit. Pare e habilite os hooks antes de trabalhar.
- O Codex pode não fornecer o mesmo transcript ou os mesmos metadados de subagente que o Claude. O adaptador registra os campos disponíveis, mas não inventa dados ausentes.
- No Codex solo, a posse por cargo dos subagentes nativos só é conferida no fim (`SubagentStop`), pois o evento `PreToolUse` do Codex não informa o cargo.
- A posse por lista de arquivos é aplicada às sessões iniciadas pelo encaminhador do Claude, com o estado associado ao `session_id`.
- Ferramentas MCP que escrevem arquivos passam por fora do adaptador; não conte com estes hooks para controlar essas gravações.
- A conferência do encaminhador compara arquivos do projeto; ela não substitui revisão humana nem os hooks.
