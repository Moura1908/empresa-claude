# Prompt para instalar a empresa de agentes em um projeto

Abra o Claude Code **na pasta do projeto** e cole tudo abaixo da linha. Serve para qualquer projeto (novo ou existente). Se o pacote estiver em outra pasta, troque o caminho na primeira linha.

---

Quero instalar neste projeto a "empresa de agentes" (pacote empresa-claude; a versão está no arquivo `VERSION` dele), que está em `~/empresa-claude` (clonado de github.com/Moura1908/empresa-claude). Antes de agir, leia o `README.md` e o `docs/seguranca.md` desse pacote, principalmente as limitações. Sou desenvolvedor júnior: explique as decisões em português simples, um passo por vez, e pare nos pontos 🛑.

**Regras**
- Rode o `instalar.py` só para ESTE projeto, nunca dentro da pasta do pacote nem apontando para ela.
- Não faça commit nem push. Não use `sudo` nem mexa em AppArmor ou no sistema: se precisar, me dê o comando e eu rodo.
- Não afrouxe nenhum controle (hooks, settings, sandbox) para algo funcionar. Se algo for bloqueado, me mostre o motivo e a decisão que eu preciso tomar.
- Não use `--sandbox-estrito` nem `--sem-sandbox` sem eu pedir.
- Não gaste créditos além desta conversa (nada de `claude -p` nem evals).

**Passo 1 — Diagnóstico (só leitura)**
1. Esta pasta é a raiz do projeto e um repositório git? Se não for git, proponha `git init` e espere meu ok.
2. Qual é a stack real e quais são os comandos de lint, typecheck, teste e build que já existem (package.json, pyproject etc.)?
3. Confira `claude --version` (mínimo 2.1.314), python3, git, node, bwrap, socat, gitleaks, semgrep e osv-scanner (os três scanners devem estar em `~/.local/bin`).
4. Já existem `.claude/`, `CLAUDE.md`, `.gitignore` ou `settings.json` neste projeto? (O instalador mescla e faz backup `.bak-*`.)
5. Veja se o global já está instalado (`~/.claude/hooks/empresa/politica_cargos.py` e `~/.claude/agents/appsec-reviewer.md`).
6. Rode `python3 ~/empresa-claude/instalar.py --dry-run --projeto .` e me mostre.

🛑 Mostre o diagnóstico e o resultado do dry-run e espere meu ok.

**Passo 2 — Instalar**
- Rode `python3 ~/empresa-claude/instalar.py --projeto .` (ou `--so-projeto .` se `~/.claude/hooks/empresa/instalacao.json` já mostrar a mesma versão do pacote).
- Eu autorizo o instalador a escrever em `~/.claude` (agentes, skills, as skills de terceiros do manifesto e o hook global, sempre com backup), SOMENTE os arquivos que o dry-run listou.
- Mostre o que foi criado e atualizado, e o `git diff` do `CLAUDE.md` e do `.gitignore`.
- Se o instalador disser que já existe um `pre-commit` (ou husky), me mostre a linha sugerida e espere meu ok: esse arquivo é meu.
- Se o instalador avisar que o sandbox "NÃO consegue iniciar" (perfil AppArmor `bwrap-userns-restrict`): apenas registre e continue, sem tentar consertar. Me explique em uma frase e, se eu pedir, me dê os comandos.

**Passo 3 — `.claude/verificar.sh` (a prova que o portão de commit roda)**
- Escreva a versão deste projeto, com os comandos reais do Passo 1 (para Python, ruff e pytest), mantendo a etapa do gitleaks.
- Os hooks bloqueiam a edição desse arquivo, de propósito. Se bloquear, NÃO contorne: mostre o conteúdo completo num bloco de código e eu colo no meu terminal.
- Depois rode `bash .claude/verificar.sh` e me diga o resultado.

**Passo 4 — `.claude/EMPRESA.md`**
Esse arquivo é meu e pode ser editado. Preencha a seção "Stack e comandos" com o que você descobriu.

**Passo 5 — Conferir (sem gastar créditos)**
1. `python3 .claude/fluxo.py status` responde.
2. Os hooks bloqueiam o que devem, simulando a entrada: `echo '{"tool_name":"Bash","tool_input":{"command":"cat .env"}}' | CLAUDE_PROJECT_DIR=$PWD python3 .claude/hooks/proteger_segredos.py; echo "saída=$?"` deve dar `saída=2`.
3. `git status` mostra só o esperado.

Termine com um resumo curto: o que foi instalado, o que ficou pendente e o que só eu posso fazer (reiniciar o Claude Code, aceitar a confiança da pasta, rodar `/sandbox`, ativar MFA nos serviços). Por fim, me lembre da ordem: `/kickoff adotar` e depois `/auditoria-seguranca`.
