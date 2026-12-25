#!/usr/bin/env python3
"""Ensaio ponta a ponta do /feature --enxuto num projeto DESCARTÁVEL (gasta créditos).

NÃO começa com test_ de propósito: o unittest discover não o coleta, para a suíte
normal nunca disparar o pipeline nem gastar créditos.

O que faz:
1. Cria um projeto Node mínimo (1 função + 1 teste que passa) e `git init`.
2. Instala a empresa só no projeto (`instalar.py --so-projeto <tmp> --home <tmphome>`):
   o ~/.claude REAL não é tocado; o `claude` usa o login do HOME real.
3. Copia os agentes e as skills da empresa como arquivos DO PROJETO
   (.claude/agents e .claude/skills no tmp), reescrevendo o hook do frontmatter para a
   cópia do projeto. Assim o pipeline roda sem instalar nada global (as skills/agentes
   da empresa são globais no uso normal; aqui ficam locais ao tmp descartável).
4. Roda `claude -p "/feature --enxuto <tarefa>"` em headless e espera terminar.
5. Confere os artefatos: docs/prd/<slug>.md, docs/reviews/*, e os registros em
   .claude/estado/ (resultados.jsonl, delegacoes.jsonl). Imprime o custo total e o
   número de delegações.

POR QUE ELE É UM SCRIPT, E NÃO UM TESTE QUE RODA SOZINHO:
- O /feature tem portões HUMANOS (🚦 AskUserQuestion). Em headless (`-p`) não há quem
  responda; com --permission-mode dontAsk a pergunta é negada e o Tech Lead trava ou
  segue sem aprovação — resultado não determinístico e caro.
- Cada /feature completo são ~10–15 subagentes (vários Opus). Estimativa grosseira:
  US$ 2–8 e vários minutos por execução, mais ainda se travar num portão.
- O sandbox do SO precisa INICIAR para os agentes rodarem Bash (git diff, npm test).
  Onde o próprio Claude Code já roda dentro de outro sandbox (ex.: estes worktrees de
  agente), o bwrap aninhado falha e todo Bash de agente quebra.

Por isso este script só roda quando o dono confirma explicitamente, numa máquina onde
o sandbox inicia e onde ele possa responder aos portões (ou com um
--permission-prompt-tool que os responda). Rode no máximo uma vez e observe o custo.

  EMPRESA_E2E_CONFIRMAR=1 python3 testes/e2e_feature.py --tarefa "..." [--modelo sonnet] [--orcamento 8]

Sem EMPRESA_E2E_CONFIRMAR=1, ele só imprime o plano e os pré-requisitos e sai.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

PKG = {"name": "descartavel", "version": "1.0.0", "scripts": {"test": "node --test"}}
SOMA_JS = "function soma(a, b) {\n  return a + b;\n}\nmodule.exports = { soma };\n"
TESTE_JS = ("const { test } = require('node:test');\nconst assert = require('node:assert');\n"
            "const { soma } = require('./soma');\ntest('soma', () => { assert.strictEqual(soma(2, 3), 5); });\n")


def git(repo, *args):
    subprocess.run(["git", *args], cwd=repo, capture_output=True, check=True, timeout=60, env=ambiente_limpo())


def preparar_projeto(sem_sandbox=False, base=None, proj=None):
    """Projeto descartável com a empresa instalada; `base` é a pasta de partida (sem ela, o exemplo da soma)."""
    proj = proj or Path(tempfile.mkdtemp(prefix="e2e-feature-"))
    home = Path(tempfile.mkdtemp(prefix="e2e-home-"))
    if base:
        shutil.copytree(base, proj, dirs_exist_ok=True)
    else:
        (proj / "package.json").write_text(json.dumps(PKG, indent=2) + "\n")
        (proj / "soma.js").write_text(SOMA_JS)
        (proj / "soma.test.js").write_text(TESTE_JS)
    git(proj, "init", "-q", "-b", "main")
    git(proj, "config", "user.email", "e2e@local")
    git(proj, "config", "user.name", "e2e")
    extra = ["--sem-sandbox"] if sem_sandbox else []
    subprocess.run([sys.executable, str(RAIZ / "instalar.py"), "--so-projeto", str(proj), "--home", str(home), *extra],
                   capture_output=True, check=True, timeout=120)
    shutil.rmtree(home, ignore_errors=True)
    # agentes e skills como arquivos do projeto (sem tocar o ~/.claude real)
    global_hook = '"$HOME/.claude/hooks/empresa/politica_cargos.py"'
    proj_hook = '"$CLAUDE_PROJECT_DIR/.claude/hooks/politica_cargos.py"'
    destino = proj / ".claude" / "agents"
    destino.mkdir(parents=True, exist_ok=True)
    for arq in sorted((RAIZ / "global" / "agents").glob("*.md")):
        (destino / arq.name).write_text(arq.read_text(encoding="utf-8").replace(global_hook, proj_hook), encoding="utf-8")
    shutil.copytree(RAIZ / "global" / "skills", proj / ".claude" / "skills", dirs_exist_ok=True)
    git(proj, "add", "-A")
    git(proj, "commit", "-qm", "base")
    return proj


def ambiente_limpo():
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "EMPRESA_"))}
    return env


def ler_jsonl(caminho):
    if not Path(caminho).exists():
        return []
    return [json.loads(l) for l in Path(caminho).read_text(encoding="utf-8").splitlines() if l.strip()]


# Sem sandbox, só esta lista fechada roda (dontAsk nega o resto). Sintaxe da doc de permissões: `Bash(prefixo *)`
# casa o texto do comando; `Bash(git *)`, `Bash(npm *)` e `Bash(node *)` seriam execução arbitrária (git -c
# alias.x='!sh', npm exec, node -e), então cada entrada fixa o subcomando. Edit vale para todas as ferramentas de
# escrita e `Edit(/**)` é relativo à pasta do projeto (flags de CLI ancoram no diretório de trabalho).
# Limite: `npm test` e `node --test` executam o código de testes do projeto descartável; o nome do comando é
# fechado, o que ele roda não é.
FERRAMENTAS_SEM_SANDBOX = ["Read", "Glob", "Grep", "Agent", "Skill", "Edit(/**)",
                           "Bash(git status *)", "Bash(git diff *)", "Bash(git log *)", "Bash(git show *)",
                           "Bash(git branch)", "Bash(git branch --show-current)", "Bash(git checkout -b *)",
                           "Bash(git add *)", "Bash(git commit *)",
                           "Bash(npm test)", "Bash(npm test -- *)", "Bash(node --test)", "Bash(node --test *)",
                           "Bash(python3 .claude/fluxo.py *)", "Bash(bash .claude/verificar.sh)",
                           "Bash(tail *)", "Bash(head *)", "Bash(cat *)", "Bash(ls *)", "Bash(wc *)"]
# deny vence allow: git diff/log/show gravam em qualquer caminho com --output
NEGADAS_SEM_SANDBOX = ["Bash(* --output*)"]
PORTOES = ("\n\nENSAIO AUTOMATIZADO SEM HUMANO: o dono pré-aprovou nesta execução todos os portões 🚦 (mini-PRD e "
           "commit) e registra cada aprovação pelo terminal dele, poucos segundos depois de o documento existir. Não chame "
           "AskUserQuestion; em cada portão escreva 'PORTÃO PRÉ-APROVADO: <qual>' e rode o `proximo` de novo. "
           "Todas as outras regras continuam valendo.")


class DonoSimulado:
    """Faz o papel do dono no terminal dele: quando o `proximo` para num checkpoint 🚦, registra a aprovação.

    O registro é o mesmo de uma pessoa (`fluxo.py aprovar`), então o ensaio passa pelo caminho real em vez de
    desligá-lo. O que ele não mede é o valor de uma decisão humana: aqui o dono aprova tudo.
    """
    ETAPAS = {"prd": "enxuto", "design": "design", "commit": "commit"}

    def __init__(self, proj, intervalo=1.0):
        self.proj, self.intervalo, self.parar = Path(proj), intervalo, threading.Event()
        self.linha = threading.Thread(target=self.vigiar, daemon=True)

    def fluxo(self, *args):
        return subprocess.run([sys.executable, str(self.proj / ".claude" / "fluxo.py"), *args], cwd=self.proj, capture_output=True,
                              text=True, timeout=60, env={**ambiente_limpo(), "CLAUDE_PROJECT_DIR": str(self.proj)})

    def vigiar(self):
        while not self.parar.wait(self.intervalo):
            try:
                checkpoint = json.loads(self.fluxo("proximo", "--enxuto", "--json").stdout).get("checkpoint")
            except (json.JSONDecodeError, OSError, subprocess.SubprocessError):
                continue  # projeto no meio de uma mudança: tenta na próxima volta
            if checkpoint in self.ETAPAS:
                self.fluxo("aprovar", self.ETAPAS[checkpoint])

    def __enter__(self):
        self.linha.start()
        return self

    def __exit__(self, *_):
        self.parar.set()
        self.linha.join(timeout=70)


def rodar(proj, tarefa, modelo, orcamento, timeout, portoes_aprovados=False, sem_sandbox=False, permitidas=(), escondido=""):
    if portoes_aprovados:
        with DonoSimulado(proj):
            return chamar_claude(proj, f"/feature --enxuto {tarefa}{PORTOES}", modelo, orcamento, timeout, sem_sandbox, permitidas, escondido)
    return chamar_claude(proj, f"/feature --enxuto {tarefa}", modelo, orcamento, timeout, sem_sandbox, permitidas, escondido)


def chamar_claude(proj, prompt, modelo, orcamento, timeout, sem_sandbox=False, permitidas=(), escondido=""):
    """`permitidas` só vale com sandbox; sem ele, é sempre a lista fechada. `escondido` é uma pasta que ninguém pode ler."""
    # sem o auto-allow, o dontAsk nega todo Bash mesmo com o sandbox ligado; fora do sandbox, continua negado
    cmd = ["claude", "-p", prompt, "--output-format", "stream-json", "--verbose",
           "--permission-mode", "dontAsk", "--setting-sources", "project,local", "--strict-mcp-config",
           "--no-session-persistence", "--max-budget-usd", str(orcamento)]
    if modelo:
        cmd += ["--model", modelo]
    if sem_sandbox:
        cmd += ["--allowedTools", *FERRAMENTAS_SEM_SANDBOX, "--disallowedTools", *NEGADAS_SEM_SANDBOX]
    else:
        extra = {"sandbox": {"autoAllowBashIfSandboxed": True}}
        if escondido:
            extra["sandbox"]["filesystem"] = {"denyRead": [str(escondido)]}
            extra["permissions"] = {"deny": [f"Read(/{escondido}/**)"]}
        cmd += ["--settings", json.dumps(extra)]
        cmd += ["--allowedTools", *permitidas] if permitidas else []
    ini = time.time()
    r = subprocess.run(cmd, cwd=proj, capture_output=True, text=True, timeout=timeout, env=ambiente_limpo())
    eventos = []
    for linha in r.stdout.splitlines():
        try:
            eventos.append(json.loads(linha))
        except json.JSONDecodeError:
            continue
    final = next((e for e in reversed(eventos) if e.get("type") == "result"), {})
    return {"custo_usd": final.get("total_cost_usd"), "turnos": final.get("num_turns"),
            "erro": final.get("is_error"), "subtipo": final.get("subtype"), "duracao_s": round(time.time() - ini, 1),
            "resultado": final.get("result") or "", "bruto": r.stdout + "\n" + r.stderr}


def conferir(proj):
    estado = proj / ".claude" / "estado"
    prds = sorted((proj / "docs" / "prd").glob("*.md")) if (proj / "docs" / "prd").exists() else []
    reviews = sorted((proj / "docs" / "reviews").glob("*.md")) if (proj / "docs" / "reviews").exists() else []
    delegacoes = ler_jsonl(estado / "delegacoes.jsonl")
    resultados = ler_jsonl(estado / "resultados.jsonl")
    return {
        "prd_criado": [p.name for p in prds],
        "relatorios_de_revisao": [p.name for p in reviews],
        "delegacoes": len(delegacoes),
        "delegacoes_por_tipo": {t: sum(1 for d in delegacoes if d.get("tipo") == t)
                                for t in sorted({d.get("tipo") for d in delegacoes})},
        "revisoes_registradas": [{"cargo": r.get("cargo"), "veredito": r.get("veredito"),
                                  "contrato_ok": r.get("contrato_ok")} for r in resultados],
        "violacoes_abertas": len(ler_jsonl(estado / "violacoes.jsonl")),
    }


def pre_requisitos():
    faltam = []
    if not shutil.which("claude"):
        faltam.append("comando `claude` ausente")
    if sys.platform.startswith("linux") and not shutil.which("bwrap"):
        faltam.append("bwrap ausente (sandbox): o Bash dos agentes não roda")
    if not shutil.which("node"):
        faltam.append("node ausente: o projeto de exemplo usa `node --test`")
    return faltam


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tarefa", default="adicione uma função subtrai(a,b) em soma.js, com teste",
                    help="descrição curta da feature enxuta")
    ap.add_argument("--modelo", help="sobrescreve o modelo (ex.: sonnet) para baratear o ensaio")
    ap.add_argument("--orcamento", type=float, default=8.0, help="teto de gasto em USD (--max-budget-usd)")
    ap.add_argument("--timeout", type=int, default=2400)
    ap.add_argument("--manter", action="store_true", help="não apaga o projeto temporário")
    ap.add_argument("--portoes-aprovados", action="store_true",
                    help="o prompt diz que o dono pré-aprovou os portões 🚦 (headless não tem quem responda)")
    ap.add_argument("--sem-sandbox", action="store_true",
                    help="projeto sem o sandbox do SO (onde ele não inicia); só a lista FERRAMENTAS_SEM_SANDBOX roda")
    a = ap.parse_args()

    faltam = pre_requisitos()
    print("Pré-requisitos ausentes:" if faltam else "Pré-requisitos: ok")
    for f in faltam:
        print(f"  - {f}")
    print("\nPortões humanos: o /feature para em AskUserQuestion (🚦). Em -p dontAsk a pergunta é NEGADA; "
          "rode numa máquina onde você responda, ou com --permission-prompt-tool que os responda.")
    print(f"Estimativa grosseira de custo de um /feature --enxuto: US$ 1–4 (mais se travar num portão).")

    if os.environ.get("EMPRESA_E2E_CONFIRMAR") != "1":
        print("\nEnsaio NÃO executado (defina EMPRESA_E2E_CONFIRMAR=1 para rodar; gasta créditos).")
        return 0
    if a.sem_sandbox:
        faltam = [f for f in faltam if "bwrap" not in f and "sandbox" not in f]
    if faltam:
        print("\nAbortado: resolva os pré-requisitos acima antes de rodar.")
        return 2

    proj = preparar_projeto(a.sem_sandbox)
    print(f"\nProjeto descartável: {proj}\nRodando /feature --enxuto … (orçamento US$ {a.orcamento})", flush=True)
    try:
        r = rodar(proj, a.tarefa, a.modelo, a.orcamento, a.timeout, a.portoes_aprovados, a.sem_sandbox)
    except subprocess.TimeoutExpired:
        print(f"TIMEOUT após {a.timeout}s (provável trava num portão humano).")
        return 2
    (proj / "e2e-bruto.jsonl").write_text(r["bruto"], encoding="utf-8")  # para auditar comandos negados
    artefatos = conferir(proj)
    print("\n=== RESULTADO DO ENSAIO ===")
    print(f"custo_total_usd: {r['custo_usd']}")
    print(f"turnos: {r['turnos']}   duração_s: {r['duracao_s']}   erro: {r['erro']}")
    print(f"delegações (delegacoes.jsonl): {artefatos['delegacoes']}  por tipo: {artefatos['delegacoes_por_tipo']}")
    print("artefatos:", json.dumps(artefatos, ensure_ascii=False, indent=2))
    if not a.manter:
        shutil.rmtree(proj, ignore_errors=True)
    ok = artefatos["prd_criado"] and artefatos["revisoes_registradas"]
    print("\nVeredito do ensaio:", "artefatos presentes" if ok else "artefatos faltando — veja o bruto")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
