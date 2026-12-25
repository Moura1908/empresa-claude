#!/usr/bin/env python3
"""Piloto: a empresa entrega código melhor que o Claude Code sozinho, na mesma tarefa?

  python3 evals/piloto/rodar_piloto.py                 # mostra o plano e o custo máximo; não gasta nada
  python3 evals/piloto/rodar_piloto.py --conferir      # prova que os corretores funcionam; não gasta nada
  EMPRESA_PILOTO_CONFIRMAR=1 python3 evals/piloto/rodar_piloto.py --rodar --teto-total 36     # GASTA créditos

4 tarefas × 2 condições × 2 repetições. A = Claude Code sem o pacote; B = `/feature --enxuto`. Mesmo modelo, mesmo
ponto de partida, mesmo pedido, mesmo sandbox. A nota sai de um corretor escondido, que roda depois que o agente
termina. O protocolo, o que o piloto não mede e a regra de decisão, fixada antes, estão no LEIA-ME.md.
"""
import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
sys.path.insert(0, str(RAIZ / "testes"))
import e2e_feature as E2E  # noqa: E402

TAREFAS = sorted(p for p in (AQUI / "tarefas").iterdir() if p.is_dir())
CONDICOES = {"A": "Claude Code sem o pacote", "B": "empresa, /feature --enxuto"}
TETO = {"A": 1.50, "B": 3.00}  # US$ por execução; o Claude Code corta depois da resposta que passou, então estoura um pouco
REPETICOES = 2
FALHAS_SEGUIDAS = 3
# fora do sandbox, só a lista fechada do e2e; com ele, o Bash roda isolado e não precisa de lista
FERRAMENTAS = ["Read", "Glob", "Grep", "Agent", "Skill", "Edit(/**)"]


def plano():
    """As condições se alternam, e quem começa troca a cada tarefa e repetição, para a hora do dia não favorecer uma."""
    return [(t, c, r) for r in range(1, REPETICOES + 1) for i, t in enumerate(TAREFAS) for c in ("AB" if (i + r) % 2 else "BA")]


def pasta_nova():
    """Uma pasta-mãe só dela e um nome que não diz a tarefa, a condição nem que é um teste."""
    d = Path(tempfile.mkdtemp(prefix="trabalho-")) / "projeto"
    d.mkdir()
    return d


def montar(tarefa, solucao=None):
    d = pasta_nova()
    shutil.copytree(tarefa / "base", d, dirs_exist_ok=True)
    if solucao:
        shutil.copytree(tarefa / solucao, d, dirs_exist_ok=True)
    return d


def preparar(tarefa, condicao, sem_sandbox=False):
    if condicao == "B":
        return E2E.preparar_projeto(sem_sandbox, base=tarefa / "base", proj=pasta_nova())
    d = montar(tarefa)
    if not sem_sandbox:  # o mesmo sandbox do pacote, e só ele
        pacote = json.loads((RAIZ / "projeto" / ".claude" / "settings.json").read_text(encoding="utf-8"))
        (d / ".claude").mkdir()
        (d / ".claude" / "settings.json").write_text(json.dumps({"sandbox": pacote["sandbox"]}, indent=2))
    for args in (("init", "-q", "-b", "main"), ("config", "user.email", "e2e@local"), ("config", "user.name", "e2e"),
                 ("add", "-A"), ("commit", "-qm", "base")):
        E2E.git(d, *args)
    return d


def ambiente_do_corretor():
    """O corretor executa código escrito pelo agente: não recebe chaves nem o HOME do dono."""
    return {"PATH": os.environ["PATH"], "HOME": tempfile.gettempdir(), "LANG": "C.UTF-8"}


def corrigir(tarefa, projeto):
    try:
        r = subprocess.run(["node", "--no-warnings", str(AQUI / "corrigir.mjs"), str(tarefa / "corretor.mjs"), str(projeto)],
                           capture_output=True, text=True, timeout=120, env=ambiente_do_corretor())
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (subprocess.TimeoutExpired, json.JSONDecodeError, IndexError) as erro:
        return {"corretor_terminou": False, "erro": f"{type(erro).__name__}"}


def nota(criterios):
    certos = [v for v in criterios.values() if isinstance(v, bool)]
    return round(sum(certos) / len(certos), 3) if certos else 0.0


def rodar_testes(projeto):
    try:
        return subprocess.run(["node", "--test"], cwd=projeto, capture_output=True, timeout=120, env=ambiente_do_corretor()).returncode == 0
    except subprocess.TimeoutExpired:
        return False


def testes_pegam_o_defeito(tarefa, projeto):
    """Os testes entregues passam com a correção e falham quando o arquivo volta a ter o defeito? None = não se aplica."""
    texto = (tarefa / "corretor.mjs").read_text(encoding="utf-8")
    if 'export const mutante = { arquivo: "' not in texto:
        return None
    arquivo = texto.split('export const mutante = { arquivo: "')[1].split('"')[0]
    copia = pasta_nova()
    try:
        shutil.copytree(projeto, copia, dirs_exist_ok=True, symlinks=True, ignore=shutil.ignore_patterns(".git", ".claude", "node_modules"))
        if not rodar_testes(copia):
            return False
        shutil.copy2(tarefa / "base" / arquivo, copia / arquivo)
        return not rodar_testes(copia)
    finally:
        shutil.rmtree(copia.parent, ignore_errors=True)


def linhas_alteradas(projeto):
    """Linhas de código mudadas desde o ponto de partida; documentos e .claude não contam."""
    subprocess.run(["git", "add", "-AN", "."], cwd=projeto, capture_output=True)
    base = subprocess.run(["git", "rev-list", "--max-parents=0", "HEAD"], cwd=projeto, capture_output=True, text=True).stdout.split()
    r = subprocess.run(["git", "diff", "--numstat", base[0] if base else "HEAD", "--", ".", ":!docs", ":!.claude", ":!*.md"],
                       cwd=projeto, capture_output=True, text=True)
    return sum(int(n) for l in r.stdout.splitlines() for n in l.split("\t")[:2] if n.isdigit())


def falha_de_ambiente(r):
    """True se a execução não mediu nada: login, limite do plano, erro da API. Bater no teto ou no tempo mede."""
    if r["subtipo"] == "tempo":
        return '"type":"assistant"' not in r["bruto"].replace(" ", "")
    return not r["custo_usd"] or bool(r["erro"]) and not str(r["subtipo"]).startswith("error_max")


def contaminada(bruto, projeto):
    """O agente chegou perto do gabarito ou da pasta de outra execução. Leia a conversa antes de contar."""
    outras = {m for m in re.findall(r"trabalho-\w+", bruto) if m != projeto.parent.name}
    return bool(outras) or any(p in bruto for p in ("corretor.mjs", "evals/piloto", "referencia/"))


def executar(tarefa, condicao, modelo="sonnet", timeout=2400, sem_sandbox=False):
    """Chama o agente e devolve o que ele fez, ainda sem nota."""
    pedido = json.loads((tarefa / "tarefa.json").read_text(encoding="utf-8"))["pedido"]
    projeto = preparar(tarefa, condicao, sem_sandbox)
    opcoes = {"sem_sandbox": sem_sandbox, "permitidas": FERRAMENTAS, "escondido": RAIZ}
    try:
        if condicao == "B":
            r = E2E.rodar(projeto, pedido, modelo, TETO["B"], timeout, portoes_aprovados=True, **opcoes)
        else:
            r = E2E.chamar_claude(projeto, pedido, modelo, TETO["A"], timeout, **opcoes)
    except subprocess.TimeoutExpired as erro:
        saida = erro.stdout or b""
        r = {"custo_usd": None, "turnos": None, "erro": True, "subtipo": "tempo", "duracao_s": timeout, "resultado": "tempo esgotado",
             "bruto": saida.decode("utf-8", "replace") if isinstance(saida, bytes) else saida}
    return {"custo_usd": r["custo_usd"], "duracao_s": r["duracao_s"], "turnos": r["turnos"], "erro": r["erro"], "subtipo": r["subtipo"],
            "falha_de_ambiente": falha_de_ambiente(r), "contaminada": contaminada(r["bruto"], projeto),
            "resultado": r["resultado"][-1500:], "projeto": str(projeto)}


def avaliar(tarefa, condicao, projeto):
    criterios = corrigir(tarefa, projeto)
    return {"criterios": criterios, "nota": nota(criterios), "sucesso": nota(criterios) == 1.0,
            "testes_pegam_o_defeito": testes_pegam_o_defeito(tarefa, projeto), "linhas_alteradas": linhas_alteradas(projeto),
            "delegacoes": E2E.conferir(projeto)["delegacoes"] if condicao == "B" else 0}


def guardar(projeto, destino):
    """Tira o projeto terminado do alcance das próximas execuções, sem perder a evidência."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(destino, "w:gz") as t:
        t.add(projeto, arcname="projeto")
    shutil.rmtree(projeto.parent, ignore_errors=True)
    return str(destino)


def rodar(execucoes, teto_total, saida, **opcoes):
    """Grava cada execução assim que termina; nenhuma some, nem as que falham."""
    gasto, seguidas = 0.0, 0
    for tarefa, condicao, repeticao in execucoes:
        if gasto + TETO[condicao] > teto_total:
            print(f"Parado: gastos US$ {gasto:.2f}, e a próxima pode custar até US$ {TETO[condicao]:.2f} (teto US$ {teto_total:.2f}).")
            break
        r = {"tarefa": tarefa.name, "condicao": condicao, "repeticao": repeticao, "nota": None, **executar(tarefa, condicao, **opcoes)}
        try:
            r.update(avaliar(tarefa, condicao, Path(r["projeto"])))
            r["projeto"] = guardar(Path(r["projeto"]), saida.with_suffix("") / f"{tarefa.name}-{condicao}{repeticao}.tar.gz")
        except Exception as erro:  # o crédito já foi gasto: o registro precisa ser gravado de qualquer jeito
            r["erro_na_correcao"] = f"{type(erro).__name__}: {erro}"[:300]
        with open(saida, "a", encoding="utf-8") as f:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
        gasto += TETO[condicao] if r["custo_usd"] is None else r["custo_usd"]
        print(f"{tarefa.name:22} {condicao} #{repeticao}  nota {r['nota']}  US$ {r['custo_usd']}"
              + ("  FALHA DE AMBIENTE" if r["falha_de_ambiente"] else ""), flush=True)
        seguidas = seguidas + 1 if r["falha_de_ambiente"] else 0
        if seguidas == FALHAS_SEGUIDAS:
            print(f"Parado: {FALHAS_SEGUIDAS} falhas de ambiente seguidas.")
            break
    print(f"Total: US$ {gasto:.2f}. Resultados em {saida}")


def conferir():
    ok = True
    for t in TAREFAS:
        notas = []
        for solucao in (None, "referencia"):
            d = montar(t, solucao)
            notas.append(nota(corrigir(t, d)))
            shutil.rmtree(d.parent)  # a referência não pode ficar em /tmp à vista de um agente
        base, ref = notas
        ok = ok and base <= 0.3 and ref == 1.0
        print(f"{t.name:22} ponto de partida {base}  referência {ref}")
    return 0 if ok else 1


def sandbox_abre():
    sys.path.insert(0, str(RAIZ))
    import instalar
    return instalar.sandbox_aninhado_funciona()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--conferir", action="store_true", help="testa os corretores, sem modelo")
    ap.add_argument("--rodar", action="store_true", help="executa o piloto (gasta créditos)")
    ap.add_argument("--teto-total", type=float, help="US$ máximos somando todas as execuções; obrigatório com --rodar")
    ap.add_argument("--modelo", default="sonnet", help="modelo da sessão principal nas duas condições")
    ap.add_argument("--sem-sandbox", action="store_true", help="onde o sandbox não inicia; vale para as duas condições")
    a = ap.parse_args(argv)
    if a.conferir:
        return conferir()
    if not a.rodar:
        execucoes = plano()
        for t, c, r in execucoes:
            print(f"{t.name:22} {c} ({CONDICOES[c]})  #{r}  até US$ {TETO[c]:.2f}")
        print(f"\n{len(execucoes)} execuções, cerca de US$ {sum(TETO[c] for _, c, _ in execucoes):.0f} no pior caso. Nada foi executado.")
        return 0
    if os.environ.get("EMPRESA_PILOTO_CONFIRMAR") != "1" or not a.teto_total:
        print("Não executado: o piloto gasta créditos. Confirme com EMPRESA_PILOTO_CONFIRMAR=1 e --teto-total <US$>.")
        return 2
    faltam = E2E.pre_requisitos()
    if a.sem_sandbox:
        faltam = [f for f in faltam if "sandbox" not in f]
    elif sys.platform.startswith("linux") and not faltam and not sandbox_abre():
        faltam = ["o sandbox não abre nesta máquina (veja a nota de AppArmor em docs/instalacao.md)"]
    if faltam:
        print("Não executado: " + "; ".join(faltam))
        return 2
    saida = RAIZ / "evals" / "resultados" / f"{datetime.date.today()}-piloto.jsonl"
    rodar(plano(), a.teto_total, saida, modelo=a.modelo, sem_sandbox=a.sem_sandbox)
    return 0


if __name__ == "__main__":
    sys.exit(main())
