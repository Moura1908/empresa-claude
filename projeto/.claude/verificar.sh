#!/usr/bin/env bash
# Verificação objetiva da empresa. O portão de commit roda este script antes de
# qualquer `git commit` feito pelo Claude; se ele falhar, o commit é bloqueado.
#
# É SEU arquivo: ajuste aos comandos reais do projeto (seção "Stack e comandos" de
# .claude/EMPRESA.md). Os agentes não conseguem alterá-lo, de propósito: quem é
# verificado não escolhe a própria prova.
#
# Roda com CI=1 e sem tokens no ambiente. Lembre que testes são código: só aprove
# o commit depois de ver o que os agentes mudaram.
set -uo pipefail
export CI=1

falhas=0
etapa() {
  local nome="$1"; shift
  echo "▶ $nome"
  if "$@"; then echo "  ok"; else echo "  ✗ FALHOU: $nome"; falhas=$((falhas + 1)); fi
}

tem_script_npm() {
  [ -f package.json ] && node -e "process.exit((require('./package.json').scripts||{})['$1'] ? 0 : 1)" 2>/dev/null
}

gerenciador() {
  if [ -f pnpm-lock.yaml ]; then echo pnpm; elif [ -f yarn.lock ]; then echo yarn; elif [ -f bun.lockb ] || [ -f bun.lock ]; then echo bun; else echo npm; fi
}

# ---- JavaScript / TypeScript
if [ -f package.json ]; then
  pm=$(gerenciador)
  for s in lint typecheck type-check test build; do
    if tem_script_npm "$s"; then etapa "$pm run $s" "$pm" run "$s"; fi
  done
fi

# ---- Python
if [ -f pyproject.toml ] || ls requirements*.txt >/dev/null 2>&1; then
  if command -v ruff >/dev/null; then etapa "ruff check" ruff check .; fi
  if command -v pytest >/dev/null && { [ -d tests ] || [ -d test ] || ls test_*.py >/dev/null 2>&1; }; then
    etapa "pytest" pytest -q
  fi
fi

# ---- Segredos no que está sendo commitado
if command -v gitleaks >/dev/null; then
  if gitleaks git --help >/dev/null 2>&1; then
    etapa "gitleaks (staged)" gitleaks git --staged --no-banner --redact
  else
    etapa "gitleaks (staged)" gitleaks protect --staged --no-banner --redact
  fi
else
  echo "▶ gitleaks não instalado (recomendado; veja o README da empresa)"
fi

# ---- Acrescente aqui verificações do seu projeto, por exemplo:
# etapa "testes de política RLS" supabase test db

echo
if [ "$falhas" -gt 0 ]; then
  echo "verificar.sh: $falhas etapa(s) falharam"
  exit 1
fi
echo "verificar.sh: tudo certo"
