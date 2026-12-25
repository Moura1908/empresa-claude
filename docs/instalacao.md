# Instalação

Prefere que o próprio Claude Code conduza? Cole o [prompt de instalação](prompt-instalacao.md) na pasta do seu projeto: ele faz o diagnóstico, mostra a simulação e para nos pontos em que a decisão é sua.

## Requisitos e sandbox

Requisitos: Claude Code **2.1.314 ou mais novo** (`claude update`), `python3` e `git`. Para o sandbox, no Zorin/Ubuntu:

```bash
sudo apt-get install bubblewrap socat
```

No Ubuntu 24.04+ (Zorin 18), se `sysctl kernel.apparmor_restrict_unprivileged_userns` responder `1`, siga a nota de AppArmor da documentação do sandbox do Claude Code. **Instalado não é funcionando:** o sandbox do Claude Code cria um namespace dentro do bwrap, e o perfil AppArmor extra `bwrap-userns-restrict` (quando ativo) nega isso mesmo com o `sysctl` em `0`. O instalador testa de verdade e avisa; o sinal no sistema é `journalctl -k | grep unpriv_bwrap` mostrando `DENIED ... sys_admin`. Depois de resolver, rode `/sandbox` dentro do Claude Code e `EMPRESA_TESTES_REAIS=1 python3 -m unittest testes.test_real -v` para provar com uma isca.

## Instalar

```bash
git clonehttps://github.com/Moura1908/empresa-claude.git ~/empresa-claude && cd ~/empresa-claude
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

## Atualizar

```bash
cd ~/empresa-claude && git pull
python3 instalar.py --dry-run --projeto ~/Projetos/meu-saas
python3 instalar.py --projeto ~/Projetos/meu-saas
```

O que muda para quem já usa está no [CHANGELOG](../CHANGELOG.md), em "Ao atualizar um projeto".

## Personalizar

Edite no repositório do pacote e reinstale; não edite direto em `~/.claude`, porque uma reinstalação faz backup e substitui. Siga o [ciclo de melhorias](melhorias.md).

## Desinstalar

```bash
rm ~/.claude/agents/{product-manager,architect,security-architect,backend-engineer,frontend-engineer,database-engineer,devops-engineer,observability-engineer,code-reviewer,appsec-reviewer,qa-engineer,sre-reviewer,tech-writer}.md
rm -r ~/.claude/skills/{kickoff,feature,review-squad,investigar-bug,auditoria-seguranca,design-frontend,corrigir-build,aprender} ~/.claude/hooks/empresa
grep -l . ~/.claude/skills/*/.empresa-externa   # as skills do manifesto (apague as pastas listadas)
```
No projeto: remova os arquivos da empresa em `.claude/`, as três linhas `@.claude/...` do `CLAUDE.md` e restaure o `settings.json` a partir do backup `.bak-*`.
