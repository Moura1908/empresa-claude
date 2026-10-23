#!/usr/bin/env python3
"""Hook PreToolUse (Agent) da empresa: delegação controlada e registrada.

- Com agent teams ativado, um subagente chamado com `name` vira colega de time.
  Só as skills de time usam nomes, com os prefixos `revisor-` e `hipotese-`;
  qualquer outro nome é bloqueado para não formar times por acidente.
- Subagentes só delegam para os agentes de pesquisa (Explore, Plan).
- Toda delegação é registrada em .claude/estado/delegacoes.jsonl (quantos agentes,
  de que tipo e com que modelo cada feature usou), para medir custo e comportamento.
- Teto de custo: no máximo EMPRESA_MAX_DELEGACOES delegações (padrão 25) por feature
  (branch feat/<slug> ou fix/<slug>) E por sessão (session_id, somando todas as
  branches: trocar de branch não zera a conta). Fora de um repositório git conta só
  por sessão, no mesmo .claude/estado/. Só o dono muda o teto, ao iniciar o Claude
  Code; um agente não altera o ambiente do hook.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _empresa as E  # noqa: E402

NOMES_DE_TIME = re.compile(r"^(revisor|hipotese)-[a-z0-9-]+$")
PESQUISA = {"Explore", "Plan", "explore", "plan"}
TETO_PADRAO = 25


def bloquear(motivo):
    print(f"Delegação bloqueada pelas regras da empresa: {motivo}.", file=sys.stderr)
    return 2


def main():
    dados = json.load(sys.stdin)
    if dados.get("tool_name") not in ("Agent", "Task"):
        return 0
    entrada = dados.get("tool_input") or {}
    raiz = E.raiz_projeto(dados)
    tipo = entrada.get("subagent_type") or "general-purpose"
    nome = entrada.get("name") or ""
    quem = dados.get("agent_type") or "sessao-principal"

    if quem != "sessao-principal" and tipo not in PESQUISA:
        return bloquear(f"{quem} só pode delegar pesquisa (Explore ou Plan), não {tipo}")
    if nome and not NOMES_DE_TIME.match(nome):
        return bloquear(f"não passe `name` ({nome!r}) nas delegações normais: com agent teams ativado isso cria um "
                        "colega de time. Nomes só nas skills de time (prefixos revisor- e hipotese-)")
    teto = int(os.environ.get("EMPRESA_MAX_DELEGACOES") or TETO_PADRAO)  # valor inválido: exceção = bloqueia
    slug, sessao = E.slug_da_branch(raiz), dados.get("session_id") or ""  # fora de git, slug_da_branch = ""
    registros = E.ler(raiz, "delegacoes.jsonl")
    na_feature = sum(1 for r in registros if slug and r.get("slug") == slug)
    na_sessao = sum(1 for r in registros if r.get("sessao") == sessao)
    onde = f"na feature {slug}" if slug and na_feature >= teto else "nesta sessão"
    if na_feature >= teto or na_sessao >= teto:
        return bloquear(f"teto de {teto} delegações {onde} atingido. "
                        "Pare, resuma ao dono o que já foi feito e o que falta; só ele pode aumentar o teto "
                        "iniciando o Claude Code com EMPRESA_MAX_DELEGACOES=<n>")
    E.anexar(raiz, "delegacoes.jsonl", {"slug": slug, "sessao": sessao, "por": quem, "tipo": tipo, "nome": nome,
                                        "modelo": entrada.get("model") or "", "descricao": entrada.get("description") or ""})
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as erro:
        print(f"Hook de delegação falhou ({type(erro).__name__}: {erro}); delegação bloqueada por segurança.", file=sys.stderr)
        sys.exit(2)
