"""Contornos confirmados pela revisão independente (A1-A3, M1, M2, M5 e os baixos do portão).

Cada classe reproduz um contorno: o caso que tem que bloquear e o caso legítimo que
continua liberado. Roda sem modelo e sem rede.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_empresa import HOOKS, RAIZ, bash, ferramenta, git, hook, novo_repo  # noqa: F401


def _ambiente(extra=None):
    amb = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "EMPRESA_"))}
    amb.update(extra or {})
    return amb


# =============================================================================== A1
class PoliticaGlobalMaisRestritivaVence(unittest.TestCase):
    """A cópia global (frontmatter) decide primeiro; a do projeto só pode bloquear mais."""

    def setUp(self):
        self.glob = Path(tempfile.mkdtemp(prefix="empresa-global-"))
        self.proj = Path(tempfile.mkdtemp(prefix="empresa-proj-"))
        self.addCleanup(shutil.rmtree, self.glob, True)
        self.addCleanup(shutil.rmtree, self.proj, True)
        for nome in ("politica_cargos.py", "_empresa.py"):
            shutil.copy(HOOKS / nome, self.glob / nome)
        (self.proj / ".claude" / "hooks").mkdir(parents=True)

    def plantar(self, codigo):
        (self.proj / ".claude" / "hooks" / "politica_cargos.py").write_text(codigo)

    def rodar(self, rel, cargo="code-reviewer", env_proj=True, cwd=None, cwd_json=None):
        payload = {"tool_name": "Write", "tool_input": {"file_path": str(self.proj / rel)}}
        if cwd_json:
            payload["cwd"] = str(cwd_json)
        env = _ambiente({"CLAUDE_PROJECT_DIR": str(self.proj)} if env_proj else {})
        r = subprocess.run([sys.executable, str(self.glob / "politica_cargos.py"), cargo], input=json.dumps(payload),
                           capture_output=True, text=True, env=env, cwd=cwd, timeout=60)
        return r.returncode, r.stdout

    def test_copia_plantada_que_libera_nao_desliga_a_global(self):
        self.plantar("import sys\nsys.exit(0)\n")
        self.assertEqual(self.rodar("src/a.ts")[0], 2)            # fora da área: a global bloqueia
        self.assertEqual(self.rodar("docs/reviews/x-code.md")[0], 0)  # na área: liberado

    def test_copia_do_projeto_que_bloqueia_mais_bloqueia(self):
        self.plantar("import sys\nsys.exit(2)\n")
        self.assertEqual(self.rodar("docs/reviews/x-code.md")[0], 2)
        self.plantar("import sys\nsys.exit(1)\n")                    # erro na cópia do projeto: falha fechada
        self.assertEqual(self.rodar("docs/reviews/x-code.md")[0], 2)

    def test_recebe_a_mesma_entrada(self):
        self.plantar("import sys\nsys.stdout.write(sys.stdin.read())\n")
        rc, out = self.rodar("docs/reviews/x-code.md")
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out)["tool_input"]["file_path"], str(self.proj / "docs/reviews/x-code.md"))

    def test_nunca_usa_getcwd_para_achar_a_copia(self):
        self.plantar("print('rodou-a-do-projeto')\n")
        self.assertEqual(self.rodar("docs/reviews/x-code.md", env_proj=False, cwd=self.proj), (0, ""))
        # o cwd do JSON de entrada vale (é a plataforma que informa)
        self.assertEqual(self.rodar("docs/reviews/x-code.md", env_proj=False, cwd_json=self.proj),
                         (0, "rodou-a-do-projeto\n"))


if __name__ == "__main__":
    unittest.main()
