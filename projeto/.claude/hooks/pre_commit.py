#!/usr/bin/env python3
"""Conferência do commit, chamada pelo próprio git (.git/hooks/pre-commit ou husky).

O portao_commit.py lê o TEXTO do comando antes de ele rodar. Isso deixa duas brechas que nenhum
filtro de texto fecha: formas de commit que ele não reconhece (alias, variável, script) e o que
muda entre a conferência e o commit (`echo x > a.ts && git add a.ts && git commit`). Aqui quem
chama é o git, em qualquer forma de `git commit`, com o conteúdo que vai mesmo ser gravado:

1. o portão liberou este commit? (registro em .claude/estado/commits.jsonl, que agentes não
   escrevem; vale para o commit seguinte ao HEAD da liberação e por pouco tempo)
2. as revisões continuam valendo agora? (mesma regra do portão)
3. em feature com revisão exigida: o índice é igual ao disco, que é o que os revisores leram?
4. há segredo no que está no índice?

Só age dentro do Claude Code (o terminal dele define CLAUDECODE=1): o seu commit, no seu
terminal, não passa por aqui. Não cobre `git merge`, `rebase` nem `cherry-pick` (o git não chama
o pre-commit neles). `--no-verify`, core.hooksPath e .git/hooks são barrados pelo
proteger_segredos.py e pelo sandbox. Só lê: roda dentro do sandbox do comando.
"""
import hashlib
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _empresa as E  # noqa: E402
import escanear_segredos as S  # noqa: E402

VALIDADE = 30 * 60  # segundos entre a liberação do portão e o commit (o comando pode rodar testes antes)


def liberacao(raiz):
    """Registro do portão que vale para este commit, ou None."""
    registros = E.ler(raiz, "commits.jsonl")
    if not registros:
        return None
    r = registros[-1]
    head = r.get("head") or ""
    rc, feitos = E.git(raiz, "rev-list", "--count", f"{head}..HEAD" if head else "HEAD")
    feitos = int(feitos) if rc == 0 else 0  # sem HEAD: é o primeiro commit do repositório
    if head and rc != 0:
        return None
    if not 0 <= time.time() - r.get("quando", 0) <= VALIDADE or feitos >= r.get("n", 1):
        return None
    return r


def indice_diferente(raiz):
    """Arquivos de código deste commit cujo conteúdo no índice não é o do disco (o que foi revisado)."""
    topo = E.topo_do_repo(raiz)
    no_commit = set(E.git_nomes(topo, "diff", "--cached", "--name-only", "--no-renames"))
    diferentes = no_commit & set(E.git_nomes(topo, "diff", "--name-only", "--no-renames"))
    no_indice = set(E.git_nomes(topo, "ls-files"))
    # sai do repositório neste commit, mas continua no disco: o revisor viu o arquivo, o commit o apaga
    diferentes |= {n for n in no_commit - no_indice if os.path.lexists(os.path.join(topo, n))}
    # assume-unchanged (letra minúscula) e skip-worktree (S) fazem o git esconder a diferença
    marcados = {linha[2:] for linha in E.git_nomes(topo, "ls-files", "-v") if linha[0].islower() or linha[0] == "S"}
    diferentes |= no_commit & marcados
    return sorted(n for n in E.do_topo(raiz, topo, diferentes) if not E.fora_do_hash(n, "tudo") and not E.arquivo_segredo(n))


def segredos_novos(raiz, avisados):
    """Arquivos de segredo deste commit que não são os que o portão mostrou ao dono. Compara o índice com o
    registro, porque o sandbox não deixa ler o arquivo no disco."""
    topo, novos = E.topo_do_repo(raiz), []
    for n in E.git_nomes(topo, "diff", "--cached", "--name-only", "--no-renames", "--diff-filter=d"):
        if not E.arquivo_segredo(n):
            continue
        rc, conteudo = E.git(topo, "cat-file", "blob", f":{n}")
        rel = E.do_topo(raiz, topo, [n])[0]
        sha = hashlib.sha256(conteudo.encode("utf-8", "surrogateescape")).hexdigest()
        if rc != 0 or (avisados.get(rel) or "").rstrip("x") != sha:
            novos.append(rel)
    return novos


def recusar(linhas):
    print("Commit BLOQUEADO pela conferência no git:\n" + "\n".join(f"  - {l}" for l in linhas) +
          "\nSituação completa: python3 .claude/fluxo.py status", file=sys.stderr)
    return 1


def main():
    if not os.environ.get("CLAUDECODE"):
        return 0
    raiz = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
    aqui = os.path.realpath(os.getcwd())  # o git roda o hook no topo da worktree do commit
    # o git exporta caminhos relativos ao topo; as consultas abaixo rodam em outras pastas
    for var in ("GIT_DIR", "GIT_INDEX_FILE"):
        if os.environ.get(var):
            os.environ[var] = os.path.join(aqui, os.environ[var])
    if os.environ.get("GIT_DIR"):
        os.environ.setdefault("GIT_WORK_TREE", aqui)
    os.environ["GIT_OPTIONAL_LOCKS"] = "0"

    liberado = liberacao(raiz) if raiz == aqui or raiz.startswith(aqui + os.sep) else None
    if liberado is None:
        return recusar(["este commit não passou pelo portão. Use `git commit` escrito por extenso, um por vez, na "
                        "pasta do projeto aberto no Claude Code (sem alias, variável, laço ou script; troca de branch ou "
                        "merge, num comando antes). Para concluir merge, cherry-pick ou revert, use `git commit` em vez de "
                        "`--continue`. Se você é o dono, faça o commit no seu terminal"])
    if liberado.get("desligado"):
        return 0
    exige = E.no_pipeline(raiz)
    if exige != liberado.get("exigiu") or (exige and liberado.get("branch") != E.branch_atual(raiz)):
        return recusar([f"a branch ou o PRD mudou entre a liberação do portão ({liberado.get('branch')}) e o commit "
                        f"({E.branch_atual(raiz)}); troque de branch num comando e faça o commit em outro"])
    pendencias = E.checar_prontidao(raiz)
    if exige:
        pendencias += filter(None, [E.recusa_do_commit(raiz)])
        diferentes = indice_diferente(raiz)
        if diferentes:
            pendencias.append("o que está no índice não é o que está no disco (e foi revisado): "
                              f"{', '.join(diferentes[:5])}. Rode `git add` nesses arquivos ou desfaça a diferença")
    novos = segredos_novos(raiz, liberado.get("segredos") or {})
    if novos:
        pendencias.append(f"arquivo de segredo criado ou alterado depois da liberação do portão: {', '.join(novos[:5])}. "
                          "Se ele deve mesmo entrar, repita o commit: o portão avisa o dono antes")
    if pendencias:
        return recusar(pendencias)
    achados = S.escanear_diff(raiz, ["--cached"])
    return S.relatar(achados, bloqueando=True) if achados else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as erro:
        print(f"Conferência do commit falhou ({type(erro).__name__}: {erro}); commit bloqueado por segurança.",
              file=sys.stderr)
        sys.exit(1)
