#!/usr/bin/env python3
"""Hook PreToolUse (Bash) da empresa: portão objetivo de commit.

Antes de qualquer `git commit` feito pelo Claude:
1. Subagentes não commitam (só a sessão principal, depois da aprovação do dono).
2. Violação de cargo aberta bloqueia.
3. Em branch feat/<slug> ou fix/<slug> com PRD: exige revisões registradas pelo
   hook registrar_subagente.py (code-reviewer, qa-engineer e, quando aplicável,
   appsec-reviewer e sre-reviewer), com contrato cumprido, veredito APROVADO e
   código idêntico ao revisado.
4. Roda .claude/verificar.sh (testes, lint, segredos), se existir, com o ambiente
   sem tokens. Falhou, bloqueia.

Para desligar numa emergência, o DONO inicia o Claude Code com
EMPRESA_PORTAO_COMMIT=0 (um agente não consegue mudar o ambiente do hook).
Commits feitos por você no seu terminal não passam por aqui.
"""
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _empresa as E  # noqa: E402

COMMIT = re.compile(r"\bgit\b(?:\s+(?:-[cC]\s+\S+|--[\w-]+(?:=\S+)?|-[a-zA-Z]))*\s+commit\b")
TIMEOUT_VERIFICAR = 840
ENV_SEGURO = ("PATH", "HOME", "LANG", "LC_ALL", "TERM", "USER", "SHELL", "TMPDIR", "NODE_OPTIONS", "VIRTUAL_ENV")


def bloquear(linhas):
    print("Commit BLOQUEADO pelo portão da empresa:\n" + "\n".join(f"  - {l}" for l in linhas) +
          "\nResolva as pendências (ou peça ao dono para decidir) e tente de novo. "
          "Situação completa: python3 .claude/fluxo.py status", file=sys.stderr)
    return 2


def rodar_verificar(raiz):
    script = os.path.join(raiz, ".claude", "verificar.sh")
    if not os.path.isfile(script):
        return ""
    env = {k: os.environ[k] for k in ENV_SEGURO if k in os.environ}
    env["CI"] = "1"
    try:
        r = subprocess.run(["bash", script], cwd=raiz, capture_output=True, text=True,
                           timeout=TIMEOUT_VERIFICAR, env=env)
    except subprocess.TimeoutExpired:
        return f".claude/verificar.sh passou de {TIMEOUT_VERIFICAR}s"
    if r.returncode != 0:
        cauda = "\n".join((r.stdout + r.stderr).strip().splitlines()[-25:])
        return f".claude/verificar.sh falhou (saída {r.returncode}):\n{cauda}"
    return ""


def main():
    dados = json.load(sys.stdin)
    if dados.get("tool_name") != "Bash":
        return 0
    cmd = (dados.get("tool_input") or {}).get("command", "") or ""
    if not COMMIT.search(cmd):
        return 0
    if os.environ.get("EMPRESA_PORTAO_COMMIT") == "0":
        return 0
    raiz = E.raiz_projeto(dados)
    if dados.get("agent_type"):
        return bloquear([f"subagentes ({dados['agent_type']}) não commitam; o Tech Lead commita depois da aprovação do dono"])
    if not E.eh_repo(raiz):
        return 0
    pendencias = E.checar_prontidao(raiz)
    if pendencias:
        return bloquear(pendencias)
    falha = rodar_verificar(raiz)
    if falha:
        return bloquear([falha])
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as erro:
        print(f"Portão de commit falhou ({type(erro).__name__}: {erro}); commit bloqueado por segurança.", file=sys.stderr)
        sys.exit(2)
