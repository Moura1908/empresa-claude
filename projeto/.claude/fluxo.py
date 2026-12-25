#!/usr/bin/env python3
"""Estado do pipeline da empresa, calculado a partir de evidências.

O estado de uma feature não vem da memória de nenhum agente nem do que um relatório
diz sobre si mesmo. Ele é derivado dos arquivos em docs/, dos registros que os hooks
gravam em .claude/estado/ (com o cargo informado pela plataforma) e da impressão
digital atual do código.

Uso:
  python3 .claude/fluxo.py status [slug]        onde a feature está e qual o próximo passo
  python3 .claude/fluxo.py proximo [slug] [--enxuto] [--json]
                                                a PRÓXIMA etapa obrigatória (uma só): cargos e checkpoint humano
  python3 .claude/fluxo.py risco                arquivos sensíveis tocados (decide se o AppSec é obrigatório)
  python3 .claude/fluxo.py checar [slug]        o commit passaria pelo portão? (saída 1 se não)
  python3 .claude/fluxo.py hash                 impressão digital atual do código
  python3 .claude/fluxo.py metricas [slug]      agentes delegados, revisões, violações
  python3 .claude/fluxo.py violacoes            violações de cargo abertas
  python3 .claude/fluxo.py aceitar-violacao ID  (SÓ O DONO, no terminal dele) marca uma violação como revisada
  python3 .claude/fluxo.py aprovar ETAPA [slug] (SÓ O DONO, no terminal dele) aprova prd, enxuto, design ou commit
"""
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "hooks"))
import _empresa as E  # noqa: E402

RAIZ = E.raiz_projeto()
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="backslashreplace")  # nome de arquivo que não é UTF-8 não derruba o relatório


def existe(*partes):
    return os.path.exists(os.path.join(RAIZ, *partes))


DEVS = sorted(E.DEVS)
ETAPA5 = ("code-reviewer", "appsec-reviewer", "qa-engineer")  # a etapa 6 (sre-reviewer) vem depois delas
MAX_REPROVACOES = 3  # revisão inicial + 2 rodadas de correção; na 3ª reprovação, escala para o dono
CHECKPOINTS = {"prd": "aprovação do PRD pelo dono (AskUserQuestion) ANTES de delegar",
               "design": "aprovação do design e do risco de segurança pelo dono ANTES de delegar",
               "commit": "aprovação explícita do commit pelo dono",
               "violacao": "decisão do dono sobre a violação de cargo (no terminal dele)",
               "escalar": "decisão do dono sobre os achados que 2 rodadas de correção não resolveram"}
SITUACAO = {"falta": "sem revisão registrada", "contrato": "o último resultado não cumpriu o contrato",
            "rever": "o código mudou durante ou depois da revisão"}


NOME_DA_ETAPA = {"prd": "PRD", "design": "design e risco de segurança", "commit": "commit"}


def editado(etapa, situacao):
    if situacao != "mudou":
        return []
    return [f"{' ou '.join(E._docs(E.slug_da_branch(RAIZ), etapa)) or 'o código'} mudou depois da aprovação do dono: diga a "
            "ele o que mudou"]


def situacao_revisao(registros, cargo):
    """'falta' | 'contrato' | 'corrigir' (REPROVADO no código atual) | 'rever' (código mudou) | 'ok'."""
    do_cargo = [r for r in registros if r.get("cargo") == cargo]
    if not do_cargo:
        return "falta"
    r = do_cargo[-1]
    if not r.get("contrato_ok"):
        return "contrato"
    agora = E.hash_estado(RAIZ, r.get("escopo", "codigo"))
    atual = r.get("hash") == agora
    if r.get("veredito") != "APROVADO":
        # um dev em paralelo mudou o código no meio da revisão: os achados continuam valendo, corrija primeiro
        return "corrigir" if atual or r.get("hash_fim") == agora else "rever"
    return "ok" if atual else "rever"


def proximo(slug, enxuto=False):
    """A PRÓXIMA etapa obrigatória (uma só), derivada só de evidências: documentos em docs/, código alterado,
    registros que os hooks gravaram em .claude/estado/ e a impressão digital do código. Nada aqui lê o que um
    agente declarou sobre o próprio progresso, e nada é gravado. A aprovação do dono também é evidência: o hook
    registrar_aprovacao.py grava a resposta que ele deu à pergunta do portão, com o hash do que foi aprovado. O modo
    enxuto só vale com --enxuto ou quando o dono aprovou um mini-PRD enxuto; sem isso
    vale o completo, e design ou threat model existentes forçam o completo (na dúvida, mais processo)."""
    p = {"slug": slug, "modo": "completo", "risco": "", "etapa": "", "cargos": [], "checkpoint": None,
         "instrucao": "", "pendencias": []}

    def etapa(nome, instrucao, cargos=(), checkpoint=None, pendencias=()):
        p.update(etapa=nome, instrucao=instrucao, cargos=list(cargos), checkpoint=checkpoint, pendencias=list(pendencias))
        return p

    if not slug:
        return etapa("0-preparacao", "crie a branch feat/<slug> (ou fix/<slug>) a partir da branch principal; "
                     "o portão e o fluxo.py dependem desse nome")
    tem = {n: existe("docs", n, f"{slug}.md") for n in ("prd", "design", "security")}
    aprovacao = E.ultima_aprovacao(RAIZ, slug, "prd") or {}
    enxuto = enxuto or (aprovacao.get("aprovado") and aprovacao.get("modo") == "enxuto")
    completo = not enxuto or tem["design"] or tem["security"]
    p["modo"] = "completo" if completo else "enxuto"
    p["risco"] = "ALTO" if E.arquivos_sensiveis(RAIZ) else "normal"

    violacoes = E.violacoes_abertas(RAIZ)
    if violacoes:
        return etapa("violacao", "pare: mostre ao dono `python3 .claude/fluxo.py violacoes` e o `git diff`; só ele "
                     "aceita, no terminal dele", checkpoint="violacao",
                     pendencias=[f"#{v['id']} {v['cargo']}: {', '.join(v['arquivos'][:3])}" for v in violacoes])
    if not tem["prd"]:
        if completo:
            return etapa("1-produto", f"delegue o PRD em docs/prd/{slug}.md (modelo docs/prd/_TEMPLATE.md)",
                         ["product-manager"])
        return etapa("1-produto", f"escreva você mesmo o mini-PRD (5-10 linhas) em docs/prd/{slug}.md e um plano curto")
    codigo = [a for a in E.arquivos_alterados(RAIZ) if not E.fora_do_hash(a, "tudo")]
    if completo and not (tem["design"] and tem["security"]):
        faltam = [c for c, n in (("architect", "design"), ("security-architect", "security")) if not tem[n]]
        destino = {"architect": f"design doc em docs/design/{slug}.md",
                   "security-architect": f"threat model em docs/security/{slug}.md"}
        primeira = len(faltam) == 2
        # o checkpoint do PRD não depende de haver código: escrever código cedo não apaga a aprovação
        aviso = ([f"código alterado antes do design e do threat model ({len(codigo)} arquivo(s), ex.: {codigo[0]}): "
                  "viola o processo; peça ao dono a aprovação do PRD agora e não conte esse código como "
                  "implementação aprovada"] if codigo else [])
        do_prd = E.situacao_aprovacao(RAIZ, slug, "prd")
        return etapa("2-design", "delegue " + " e ".join(f"{c} ({destino[c]})" for c in faltam)
                     + (", na mesma mensagem" if primeira else ""), faltam,
                     checkpoint="prd" if primeira and do_prd != "ok" else None, pendencias=aviso + editado("prd", do_prd))
    plano = "design" if completo else "prd"
    do_plano = E.situacao_aprovacao(RAIZ, slug, plano)
    prd_mudou = editado("prd", E.situacao_aprovacao(RAIZ, slug, "prd")) if completo else []
    if not codigo:
        portao = {"checkpoint": plano if do_plano != "ok" else None, "pendencias": editado(plano, do_plano) + prd_mudou}
        if completo:
            return etapa("3-implementacao", "implemente pelo plano do design: database-engineer primeiro se houver "
                         "schema; depois, em paralelo, só tarefas com listas de arquivos disjuntas", DEVS, **portao)
        return etapa("3-implementacao", "implemente via o dev dono dos arquivos; depois rode `fluxo.py risco`", DEVS,
                     **portao)

    # já existe código. Sem aprovação do plano, a próxima etapa espera o dono. Se o documento foi editado depois da
    # aprovação, só avisa: anotar um risco aceito no threat model faz parte do processo
    sem_plano = [f"código escrito sem a aprovação registrada do dono ({NOME_DA_ETAPA[plano]}): pergunte antes de "
                 "continuar"] if do_plano == "falta" else editado(plano, do_plano)
    sem_plano += prd_mudou
    etapa_comum = etapa

    def etapa(nome, instrucao, cargos=(), checkpoint=None, pendencias=()):
        return etapa_comum(nome, instrucao, cargos, checkpoint or (plano if do_plano == "falta" else None),
                           list(pendencias) + sem_plano)

    registros = [r for r in E.ler(RAIZ, "resultados.jsonl") if r.get("slug") == slug]
    exigidos = E.cargos_exigidos(RAIZ, slug)
    sit = {c: situacao_revisao(registros, c) for c in exigidos}
    reprovacoes = {c: sum(1 for r in registros if r.get("cargo") == c and r.get("veredito") == "REPROVADO")
                   for c in exigidos}
    corrigir = [c for c in exigidos if sit[c] == "corrigir"]
    travados = [c for c in corrigir if reprovacoes[c] >= MAX_REPROVACOES]
    if travados:
        return etapa("escalar", "pare e leve ao dono os achados bloqueantes com a sua recomendação; aceitar risco de "
                     "segurança é decisão dele", checkpoint="escalar",
                     pendencias=[f"{c}: {reprovacoes[c]} reprovações" for c in travados])
    if corrigir:
        return etapa("5-correcao", "delegue cada achado bloqueante ao dev dono do arquivo, com o teste que prova a "
                     "correção; depois rode de novo só os revisores que reprovaram", DEVS,
                     pendencias=[f"{c}: {[r for r in registros if r.get('cargo') == c][-1].get('relatorio')}"
                                 for c in corrigir])
    pend5 = [c for c in exigidos if c in ETAPA5 and sit[c] != "ok"]
    if pend5:
        antes = ("rode antes a verificação integrada (etapa 4: lint, testes, build, scanners); "
                 if all(s == "falta" for s in sit.values()) else "")
        alerta = ("; risco ALTO no modo enxuto: inclua no mini-PRD os controles do docs/security/BASELINE.md"
                  if not completo and "appsec-reviewer" in pend5 else "")
        return etapa("5-revisao", antes + "delegue na mesma mensagem: " + ", ".join(pend5) + alerta, pend5,
                     pendencias=[f"{c}: {SITUACAO[sit[c]]}" for c in pend5])
    if "sre-reviewer" in exigidos and sit["sre-reviewer"] != "ok":
        return etapa("6-prontidao", "delegue a Production Readiness Review", ["sre-reviewer"],
                     pendencias=[f"sre-reviewer: {SITUACAO[sit['sre-reviewer']]}"])
    if completo and not any((e.get("evento"), e.get("cargo"), e.get("slug")) == ("fim", "tech-writer", slug)
                            for e in E.ler(RAIZ, "subagentes.jsonl")):  # pedir não basta: ele precisa ter terminado
        return etapa("7-documentacao", "delegue CHANGELOG, README (se preciso), docs de API e docs/README.md",
                     ["tech-writer"])
    pendencias = E.checar_prontidao(RAIZ)  # a mesma regra do portão de commit, para os dois nunca divergirem
    if pendencias:
        return etapa("5-revisao", "resolva as pendências do portão de commit", pendencias=pendencias)
    aprovado = E.situacao_aprovacao(RAIZ, slug, "commit") == "ok"
    return etapa("8-entrega", "o dono aprovou o commit deste código: faça o commit; nunca push nem deploy" if aprovado else
                 "mostre ao dono o resumo da entrega e a mensagem de commit proposta; commit só com "
                 "aprovação explícita; nunca push nem deploy", checkpoint=None if aprovado else "commit")


def cmd_proximo(args):
    slug = next((a for a in args if not a.startswith("--")), "") or E.slug_da_branch(RAIZ)
    p = proximo(slug, enxuto="--enxuto" in args)
    if "--json" in args:
        print(json.dumps(p, ensure_ascii=False))
        return 0
    print(f"feature: {slug or '(sem slug)'}   modo: {p['modo']}" + (f"   risco: {p['risco']}" if p["risco"] else ""))
    print(f"próxima etapa: {p['etapa']}")
    if p["checkpoint"]:
        print(f"🚦 checkpoint: {CHECKPOINTS[p['checkpoint']]}")
    if p["cargos"]:
        print(f"delegar: {', '.join(p['cargos'])}")
    print(f"o que fazer: {p['instrucao']}")
    for x in p["pendencias"]:
        print(f"  - {x}")
    return 0


def versao_instalada():
    try:
        with open(os.path.join(RAIZ, ".claude", "estado", "instalacao.json"), encoding="utf-8") as f:
            return json.load(f)["versao"]
    except (OSError, ValueError, KeyError):
        return "versão sem registro"


def cmd_status(slug):
    slug = slug or E.slug_da_branch(RAIZ)
    print(f"branch: {E.branch_atual(RAIZ) or '(sem git)'}   slug: {slug or '(branch fora do padrão feat/<slug> ou fix/<slug>)'}")
    print(f"  empresa: {versao_instalada()}   conferência no git: " + (
        "instalada" if E.pre_commit_instalado(RAIZ) else "AUSENTE (rode o instalar.py de novo neste projeto)"))
    if not slug:
        return 0
    for nome, caminho in (("PRD", ("docs", "prd", f"{slug}.md")), ("design", ("docs", "design", f"{slug}.md")),
                          ("threat model", ("docs", "security", f"{slug}.md"))):
        print(f"  {'✓' if existe(*caminho) else '·'} {nome:13} {'/'.join(caminho)}")
    for etapa in ("prd", "design", "commit"):
        r, sit = E.ultima_aprovacao(RAIZ, slug, etapa), E.situacao_aprovacao(RAIZ, slug, etapa)
        quando = f"{'aprovado' if r['aprovado'] else 'NÃO aprovado'} em {r['ts']}" if r else "sem registro"
        print(f"  {'✓' if sit == 'ok' else '✗' if r else '·'} aprovação do {NOME_DA_ETAPA[etapa]:27} {quando}"
              + (" (mudou depois)" if sit == "mudou" else ""))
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
    p = proximo(slug)
    print(f"\nfase: {p['etapa']}\npróximo passo: {p['instrucao']}  (detalhes: python3 .claude/fluxo.py proximo)")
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
    pend = E.checar_prontidao(RAIZ) + list(filter(None, [E.recusa_do_commit(RAIZ)]))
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


def dentro_do_claude():
    return bool(os.environ.get("CLAUDECODE") or os.environ.get("CLAUDE_CODE_ENTRYPOINT"))


def cmd_aprovar(etapa, slug):
    if dentro_do_claude():
        print("Recusado: aprovar é decisão do dono, fora do Claude Code. Use a pergunta do portão.", file=sys.stderr)
        return 2
    slug = slug or E.slug_da_branch(RAIZ)
    if etapa not in ("prd", "enxuto", "design", "commit") or not slug:
        print("uso: python3 .claude/fluxo.py aprovar <prd|enxuto|design|commit> [slug]", file=sys.stderr)
        return 1
    ausentes = E.docs_ausentes(RAIZ, slug, etapa)
    if ausentes:
        print(f"não há o que aprovar: {', '.join(ausentes)} não existe", file=sys.stderr)
        return 1
    E.registrar_aprovacao(RAIZ, slug, etapa, True, "", "terminal")
    print(f"{etapa} de {slug}: aprovação registrada")
    return 0


def cmd_aceitar(vid):
    if dentro_do_claude():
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
    acoes = {"status": lambda: cmd_status(arg), "proximo": lambda: cmd_proximo(resto), "risco": cmd_risco, "checar": lambda: cmd_checar(arg),
             "hash": lambda: print(json.dumps({"codigo": E.hash_estado(RAIZ, "codigo"), "tudo": E.hash_estado(RAIZ, "tudo")})) or 0,
             "metricas": lambda: cmd_metricas(arg), "violacoes": cmd_violacoes,
             "aceitar-violacao": lambda: cmd_aceitar(arg),
             "aprovar": lambda: cmd_aprovar(arg, resto[1] if len(resto) > 1 else "")}
    if cmd not in acoes:
        print(f"comando desconhecido: {cmd}\n{__doc__}", file=sys.stderr)
        return 1
    return acoes[cmd]()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
