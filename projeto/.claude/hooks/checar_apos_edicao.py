#!/usr/bin/env python3
"""Hook PostToolUse da empresa: lint rápido no arquivo que acabou de ser editado.

Roda só o que estiver instalado no projeto e só no arquivo alterado:
- Python: ruff (se estiver no PATH ou no .venv)
- JS/TS: eslint de node_modules/.bin

Se o lint encontrar erro, devolve a saída ao Claude (exit 2) para ele corrigir.
Se não houver ferramenta, não faz nada. Nunca altera o arquivo.
"""
import json
import os
import shutil
import subprocess
import sys

LIMITE_SAIDA = 3000
TIMEOUT = 25

EXT_PY = {".py"}
EXT_JS = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte"}


def achar(raiz: str, *candidatos: str) -> str:
    for c in candidatos:
        caminho = os.path.join(raiz, c)
        if os.path.isfile(caminho) and os.access(caminho, os.X_OK):
            return caminho
    return ""


def comando_lint(raiz: str, arquivo: str):
    ext = os.path.splitext(arquivo)[1].lower()
    if ext in EXT_PY:
        ruff = achar(raiz, ".venv/bin/ruff", "venv/bin/ruff") or shutil.which("ruff")
        if ruff:
            return [ruff, "check", "--quiet", arquivo]
    if ext in EXT_JS:
        eslint = achar(raiz, "node_modules/.bin/eslint")
        if eslint:
            return [eslint, arquivo]
    return None


def main() -> int:
    try:
        dados = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return 0
    entrada = dados.get("tool_input") or {}
    arquivo = entrada.get("file_path") or ""
    if not arquivo or not os.path.isfile(arquivo):
        return 0

    raiz = os.environ.get("CLAUDE_PROJECT_DIR") or dados.get("cwd") or os.getcwd()
    cmd = comando_lint(raiz, arquivo)
    if not cmd:
        return 0
    try:
        r = subprocess.run(cmd, cwd=raiz, capture_output=True, text=True, timeout=TIMEOUT)
    except (subprocess.TimeoutExpired, OSError):
        return 0
    if r.returncode == 0:
        return 0
    saida = (r.stdout + r.stderr).strip()
    if not saida:
        return 0
    print(
        f"Lint encontrou problemas em {os.path.relpath(arquivo, raiz)}:\n{saida[:LIMITE_SAIDA]}",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())
