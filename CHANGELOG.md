# Changelog

## 3.0.0 — 2026-10-22
Resposta à revisão crítica externa: controles passaram de instrução no prompt a mecanismos testados.

### Segurança
- **Hooks falham fechados** (`onFailure: "block"` e tratamento interno de erro): hook quebrado ou ausente bloqueia em vez de liberar.
- **Sandbox do sistema operacional** ligado no projeto, com credenciais da máquina negadas (`~/.ssh`, `~/.aws`, tokens de nuvem e de deploy) e retomada fora do sandbox sempre perguntada.
- **Deny rules** de permissão para `.env`, chaves e todos os arquivos de controle (valem também para comandos de leitura reconhecidos e, com o sandbox, para qualquer processo).
- **Agentes não alteram os próprios controles** (hooks, settings, regras, estado, agentes, skills, `~/.claude`).
- **Política por cargo** usando o `agent_type` informado pela plataforma; vale também para colegas de agent team e cobre o Bash (melhor esforço).
- **Detecção de violação de cargo** ao fim de cada agente; violação aberta bloqueia o commit até o dono revisar no próprio terminal.
- `proteger_segredos.py` reescrito: 16 dos 17 contornos encontrados na auditoria foram fechados e viraram testes.
- Scanner de segredos reconhece `git -c ... commit`, `git add && git commit` e arquivos não rastreados.

### Revisão verificável
- **Contrato de resultado** para revisores (`<!-- empresa:resultado {...} -->`), conferido por hook no `SubagentStop`, que devolve o agente ao trabalho se faltar ou for incoerente.
- **Registro pela plataforma**: resultados gravados por hook com o cargo real e a impressão digital do código revisado.
- **Portão de commit** (`portao_commit.py`): exige revisões válidas para o código atual, bloqueia commit por subagente e roda `.claude/verificar.sh` com ambiente sem tokens.

### Orquestração e custo
- `fluxo.py`: status, risco, checagem e métricas derivados de evidências; permite retomar um `/feature` interrompido.
- `PROTOCOLO.md` comum: fonte da verdade, conteúdo não confiável, informação ausente, evidência, memória, limites.
- `maxTurns` em todos os agentes; delegação registrada e controlada (nomes de time só nas skills de time; subagentes só delegam pesquisa).

### Avaliação
- `testes/`: 41 testes determinísticos (estrutura, hooks, contornos, portão, contrato, violações, delegação, fluxo, verificar.sh, instalador).
- `evals/`: cenário com 14 falhas plantadas e uma tentativa de prompt injection, gabarito escrito antes, critérios de bloqueio, repetições e comparação entre versões.

### Instalador
- Atualiza hooks existentes com os campos novos sem duplicar nem apagar os seus; não religa um sandbox que você desligou.
- Flags `--sem-sandbox` e `--sandbox-estrito`; checagem de versão do Claude Code, `bubblewrap`/`socat` e scanners.

## 2.0.0 — 2026-10-21
Segurança em primeiro lugar: BASELINE, SEGURANCA.md, AppSec em Opus, MÉDIO de segurança bloqueia, scanner de segredos, modelos de CI, `/auditoria-seguranca`.

## 1.0.0 — 2026-10-21
13 agentes, skills `/kickoff`, `/feature`, `/review-squad`, `/investigar-bug`, hooks básicos, templates de documentos e instalador.
