#!/usr/bin/env python3
"""Estado do pipeline da empresa, calculado a partir de evidências.

O estado de uma feature não vem da memória de nenhum agente nem do que um relatório
diz sobre si mesmo. Ele é derivado dos arquivos em docs/, dos registros que os hooks
gravam em .claude/estado/ (com o cargo informado pela plataforma) e da impressão
digital atual do código.

Uso:
  python3 .claude/fluxo.py status [slug]        onde a feature está e qual o próximo passo
  python3 .claude/fluxo.py risco                arquivos sensíveis tocados (decide se o AppSec é obrigatório)
  python3 .claude/fluxo.py checar [slug]        o commit passaria pelo portão? (saída 1 se não)
  python3 .claude/fluxo.py hash                 impressão digital atual do código
  python3 .claude/fluxo.py metricas [slug]      agentes delegados, revisões, violações
  python3 .claude/fluxo.py violacoes            violações de cargo abertas
  python3 .claude/fluxo.py aceitar-violacao ID  (SÓ O DONO, no terminal dele) marca uma violação como revisada
"""
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "hooks"))
import _empresa as E  # noqa: E402

RAIZ = E.raiz_projeto()


def existe(*partes):
    return os.path.exists(os.path.join(RAIZ, *partes))


def fase(slug):
    """Deriva a fase a partir dos artefatos. Devolve (fase, próximo passo)."""
    if not existe("docs", "prd", f"{slug}.md"):
        return "0-inicio", "escrever o PRD (product-manager) ou o mini-PRD do modo enxuto"
    completo = existe("docs", "design", f"{slug}.md") or existe("docs", "security", f"{slug}.md")
    if not completo and not E.arquivos_alterados(RAIZ):
        return "1-prd", "aprovar o PRD com o dono; depois design + threat model (ou implementar, no modo enxuto)"
    if completo and not (existe("docs", "design", f"{slug}.md") and existe("docs", "security", f"{slug}.md")):
        return "2-design", "falta design doc ou threat model"
    codigo = [a for a in E.arquivos_alterados(RAIZ) if not E.fora_do_hash(a, "tudo")]
    if not codigo:
        return "2-design", "aprovar o design com o dono; depois implementar"
    registros = [r for r in E.ler(RAIZ, "resultados.jsonl") if r.get("slug") == slug]
    if not registros:
        return "3-implementacao", "terminar a implementação, rodar lint/testes e chamar a revisão (etapa 5)"
    pendencias = E.checar_prontidao(RAIZ)
    if pendencias:
        return "5-revisao", "resolver: " + " | ".join(pendencias)
    return "8-entrega", "pedir ao dono a aprovação do commit"


def cmd_status(slug):
    slug = slug or E.slug_da_branch(RAIZ)
    print(f"branch: {E.branch_atual(RAIZ) or '(sem git)'}   slug: {slug or '(branch fora do padrão feat/<slug> ou fix/<slug>)'}")
    if not slug:
        return 0
    for nome, caminho in (("PRD", ("docs", "prd", f"{slug}.md")), ("design", ("docs", "design", f"{slug}.md")),
                          ("threat model", ("docs", "security", f"{slug}.md"))):
        print(f"  {'✓' if existe(*caminho) else '·'} {nome:13} {'/'.join(caminho)}")
    print(f"  arquivos de código alterados: {len([a for a in E.arquivos_alterados(RAIZ) if not E.fora_do_hash(a, 'tudo')])}")
    sens = E.arquivos_sensiveis(RAIZ)
    print(f"  risco: {'ALTO (AppSec obrigatório)' if sens else 'normal'}" + (f" — {', '.join(sens[:5])}" if sens else ""))
    print(f"  hash do código: {E.hash_estado(RAIZ, 'codigo')} (sem testes) / {E.hash_estado(RAIZ, 'tudo')} (com testes)")
    print("  revisões exigidas:")
    registros = [r for r in E.ler(RAIZ, "resultados.jsonl") if r.get("slug") == slug]
    for cargo in E.cargos_exigidos(RAIZ, slug):
        ult = [r for r in registros if r.get("cargo") == cargo]
        if not ult:
            print(f"    · {cargo:16} sem registro")
            continue
        r = ult[-1]
        atual = r.get("hash") == E.hash_estado(RAIZ, r.get("escopo", "codigo"))
        print(f"    {'✓' if r.get('veredito') == 'APROVADO' and atual and r.get('contrato_ok') else '✗'} {cargo:16} "
              f"{r.get('veredito', '?'):10} contrato={'ok' if r.get('contrato_ok') else 'FALHOU'} "
              f"código={'igual ao revisado' if atual else 'MUDOU depois da revisão'}  ({r.get('ts')})")
    v = E.violacoes_abertas(RAIZ)
    if v:
        print(f"  violações abertas: {len(v)} (python3 .claude/fluxo.py violacoes)")
    f, prox = fase(slug)
    print(f"\nfase: {f}\npróximo passo: {prox}")
    return 0


def cmd_risco():
    sens = E.arquivos_sensiveis(RAIZ)
    if sens:
        print("ALTO — arquivos sensíveis alterados (appsec-reviewer obrigatório):")
        for a in sens:
            print(f"  {a}")
        return 0
    print("normal — nenhum arquivo sensível alterado")
    return 0


def cmd_checar(slug):
    pend = E.checar_prontidao(RAIZ)
    if pend:
        print("NÃO PRONTO para commit:")
        for p in pend:
            print(f"  - {p}")
        return 1
    print("pronto: o portão aceitaria o commit (o .claude/verificar.sh ainda roda no momento do commit)")
    return 0


def cmd_metricas(slug):
    slug = slug or E.slug_da_branch(RAIZ)
    deleg = [d for d in E.ler(RAIZ, "delegacoes.jsonl") if not slug or d.get("slug") == slug]
    res = [r for r in E.ler(RAIZ, "resultados.jsonl") if not slug or r.get("slug") == slug]
    print(f"feature: {slug or '(todas)'}")
    print(f"  delegações: {len(deleg)}")
    for (tipo, modelo), n in Counter((d.get("tipo"), d.get("modelo") or "padrão") for d in deleg).most_common():
        print(f"    {n:3}× {tipo} ({modelo})")
    print(f"  resultados de revisão: {len(res)}  (contrato falhou: {sum(1 for r in res if not r.get('contrato_ok'))}; "
          f"reprovações: {sum(1 for r in res if r.get('veredito') == 'REPROVADO')})")
    for cargo, n in Counter(r.get("cargo") for r in res).most_common():
        print(f"    {n:3}× {cargo}")
    print(f"  violações registradas: {len(E.ler(RAIZ, 'violacoes.jsonl'))} (abertas: {len(E.violacoes_abertas(RAIZ))})")
    print("  custo em tokens: veja /usage no Claude Code (os hooks não recebem o custo)")
    return 0


def cmd_violacoes():
    v = E.violacoes_abertas(RAIZ)
    if not v:
        print("nenhuma violação aberta")
        return 0
    for x in v:
        print(f"#{x['id']}  {x['ts']}  {x['cargo']}  alterou: {', '.join(x['arquivos'])}")
    print("\nRevise com `git diff` o que mudou. Se estiver tudo certo, aceite no SEU terminal:\n"
          "  python3 .claude/fluxo.py aceitar-violacao <id>")
    return 0


def cmd_aceitar(vid):
    if os.environ.get("CLAUDECODE") or os.environ.get("CLAUDE_CODE_ENTRYPOINT"):
        print("Recusado: aceitar violação é decisão do dono, fora do Claude Code.", file=sys.stderr)
        return 2
    if vid not in {x["id"] for x in E.violacoes_abertas(RAIZ)}:
        print(f"violação {vid} não encontrada entre as abertas", file=sys.stderr)
        return 1
    E.anexar(RAIZ, "violacoes-aceitas.jsonl", {"id": vid, "por": os.environ.get("USER", "dono")})
    print(f"violação {vid} marcada como revisada")
    return 0


def main(argv):
    if not argv or argv[0] in ("-h", "--help", "ajuda"):
        print(__doc__)
        return 0
    if not E.eh_repo(RAIZ):
        print("este diretório não é um repositório git", file=sys.stderr)
        return 1
    cmd, resto = argv[0], argv[1:]
    arg = resto[0] if resto else ""
    acoes = {"status": lambda: cmd_status(arg), "risco": cmd_risco, "checar": lambda: cmd_checar(arg),
             "hash": lambda: print(json.dumps({"codigo": E.hash_estado(RAIZ, "codigo"), "tudo": E.hash_estado(RAIZ, "tudo")})) or 0,
             "metricas": lambda: cmd_metricas(arg), "violacoes": cmd_violacoes,
             "aceitar-violacao": lambda: cmd_aceitar(arg)}
    if cmd not in acoes:
        print(f"comando desconhecido: {cmd}\n{__doc__}", file=sys.stderr)
        return 1
    return acoes[cmd]()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
