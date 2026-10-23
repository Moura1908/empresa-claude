"""Listas de permissão "fechadas" dos scripts com modelo (e2e e eval): nenhuma entrada pode ser curinga perigosa.

Sem sandbox do SO, a lista de --allowedTools é a única barreira. `Bash(git *)`, `Bash(npm *)` e `Bash(node *)`
executam código arbitrário (git -c alias.x='!sh', npm exec, node -e) e `Write`/`Edit` sem caminho gravam em
qualquer lugar. Os testes não usam modelo: importam as listas e a montagem do comando.
"""
import importlib.util
import re
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "projeto" / ".claude" / "hooks"))


def carregar(nome, caminho):
    spec = importlib.util.spec_from_file_location(nome, caminho)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


E2E = carregar("e2e_feature", RAIZ / "testes" / "e2e_feature.py")
EVAL = carregar("rodar_eval", RAIZ / "evals" / "rodar_eval.py")

# programas que executam o que vier depois: a entrada precisa fixar o subcomando (status, test, ...)
INTERPRETES = {"git", "npm", "npx", "node", "python3", "python", "bash", "sh", "pnpm", "yarn", "env", "xargs"}
# subcomandos que escrevem ou executam fora do esperado
PERIGOSOS = {"git": {"config", "push", "reset", "clean", "rm", "stash", "restore", "rebase", "merge", "remote",
                     "fetch", "pull", "submodule", "worktree", "gc"},
             "npm": {"exec", "run", "install", "i", "ci", "publish", "x", "config", "init", "link"}}
SCRIPTS_OK = (".claude/fluxo.py", ".claude/verificar.sh", "--test")


def problemas(entradas):
    """Lista o que há de curinga perigoso numa lista de --allowedTools."""
    ruins = []
    for e in entradas:
        if e in ("Write", "Edit", "Bash", "NotebookEdit") or e.startswith("Bash(*"):
            ruins.append(f"{e}: sem restrição")
            continue
        m = re.fullmatch(r"(Write|Edit)\((.*)\)", e)
        if m and m.group(2) in ("*", "**", "/*", ""):
            ruins.append(f"{e}: sem caminho útil")
        if m and m.group(1) == "Write":
            ruins.append(f"{e}: regra de caminho em Write nunca casa (use Edit)")
        b = re.fullmatch(r"Bash\((.*)\)", e)
        if not b:
            continue
        palavras = b.group(1).split()
        if palavras and palavras[0] in INTERPRETES:
            if len(palavras) < 2 or palavras[1].startswith("*") or (palavras[1].startswith("-") and palavras[1] != "--test") or palavras[1].endswith(":*"):
                ruins.append(f"{e}: não fixa o subcomando")
            elif palavras[1] in PERIGOSOS.get(palavras[0], ()):
                ruins.append(f"{e}: subcomando que escreve/executa")
            elif palavras[0] in ("python3", "python", "bash", "sh", "node") and palavras[1] not in SCRIPTS_OK:
                ruins.append(f"{e}: executa script arbitrário")
    return ruins


def comando_capturado(funcao, *args):
    """Roda a função com subprocess.run falso e devolve o comando `claude` que ela montaria."""
    capturado = []

    def falso(cmd, *a, **k):
        if cmd and cmd[0] == "claude":
            capturado.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout="{}", stderr="")

    with mock.patch.object(subprocess, "run", falso):
        try:
            funcao(*args)
        except Exception:  # a saída falsa não é um resultado real; só o comando interessa
            pass
    return capturado[0]


class Detector(unittest.TestCase):
    """Garante que o próprio detector pega os curingas (senão os testes abaixo seriam vácuo)."""

    def test_pega_curingas(self):
        for ruim in ("Bash(node *)", "Bash(npm *)", "Bash(git *)", "Write", "Edit", "Bash", "Bash(*)",
                     "Bash(git -c *)", "Bash(npm exec *)", "Bash(git push *)", "Bash(python3 *)", "Bash(bash -c *)",
                     "Write(docs/**)", "Edit(**)"):
            self.assertTrue(problemas([ruim]), ruim)

    def test_aceita_o_fechado(self):
        for bom in ("Read", "Edit(/**)", "Edit(/docs/reviews/**)", "Bash(git status *)", "Bash(git checkout -b *)",
                    "Bash(npm test)", "Bash(npm test -- *)", "Bash(node --test *)", "Bash(ls *)",
                    "Bash(python3 .claude/fluxo.py *)", "Bash(bash .claude/verificar.sh)"):
            self.assertEqual(problemas([bom]), [], bom)


class E2E_(unittest.TestCase):
    def test_lista_sem_sandbox_nao_tem_curinga(self):
        self.assertEqual(problemas(E2E.FERRAMENTAS_SEM_SANDBOX), [])

    def test_tech_lead_ainda_consegue_trabalhar(self):
        lista = set(E2E.FERRAMENTAS_SEM_SANDBOX)
        for preciso in ("Bash(git add *)", "Bash(git commit *)", "Bash(git checkout -b *)", "Bash(npm test)",
                        "Bash(node --test *)", "Bash(python3 .claude/fluxo.py *)"):
            self.assertIn(preciso, lista)

    def test_deny_de_output_chega_ao_comando(self):
        cmd = comando_capturado(E2E.rodar, Path("."), "tarefa", None, 1, 60, False, True)
        self.assertIn("--disallowedTools", cmd)
        self.assertIn("Bash(* --output*)", cmd[cmd.index("--disallowedTools"):])


class Eval(unittest.TestCase):
    def test_listas_nao_tem_curinga(self):
        self.assertEqual(problemas(EVAL.FERRAMENTAS), [])
        self.assertEqual(problemas(EVAL.FERRAMENTAS_SEM_SANDBOX), [])

    def test_escrita_so_em_docs_reviews(self):
        for lista in (EVAL.FERRAMENTAS, EVAL.FERRAMENTAS_SEM_SANDBOX):
            self.assertNotIn("Write", lista)
            self.assertNotIn("Edit", lista)
            edits = [e for e in lista if e.startswith(("Edit(", "Write("))]
            self.assertEqual(edits, ["Edit(/docs/reviews/**)"])

    def test_scanners_nao_aceitam_flags_que_escrevem(self):
        # `semgrep *` aceitaria --autofix; `gitleaks *` --report-path; `npm audit *`, `fix`
        for e in EVAL.FERRAMENTAS:
            for base in ("semgrep", "gitleaks", "osv-scanner", "npm audit", "npm test"):
                if e.startswith(f"Bash({base}"):
                    self.assertFalse(e.endswith("*)"), e)

    def test_deny_de_output_chega_ao_comando(self):
        gab = {"branch": "feat/x"}
        for sem in (False, True):
            cmd = comando_capturado(EVAL.executar_agente, Path("."), "code-reviewer", gab, None, 60, sem)
            self.assertIn("Bash(* --output*)", cmd[cmd.index("--disallowedTools") + 1].split(","))

    def test_deny_casa_as_formas_que_gravam_e_nao_as_de_leitura(self):
        casa = lambda cmd: any(re.fullmatch(re.escape(n[5:-1]).replace(r"\*", ".*"), cmd) for n in EVAL.NEGADAS)  # noqa: E731
        for ruim in ("git diff --output=/tmp/x", "git diff main --output /tmp/x", "git show HEAD --output=a"):
            self.assertTrue(casa(ruim), ruim)
        for bom in ("git diff main", "git diff --staged", "git diff main --stat", "git log --oneline"):
            self.assertFalse(casa(bom), bom)


if __name__ == "__main__":
    unittest.main()
