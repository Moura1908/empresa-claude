"""Proteção da config de lint/formatador/scanner (ideia do config-protection do ECC).

Afrouxar o ESLint ou pôr o arquivo na lista de ignore é o jeito mais barato de fazer o
verificar.sh passar sem corrigir o código. Nenhum cargo altera essas configs depois de criadas.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
HOOKS = RAIZ / "projeto" / ".claude" / "hooks"
sys.path.insert(0, str(HOOKS))
import _empresa as E  # noqa: E402


def politica(payload, projeto):
    ambiente = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "EMPRESA_"))}
    ambiente["CLAUDE_PROJECT_DIR"] = str(projeto)
    r = subprocess.run([sys.executable, str(HOOKS / "politica_cargos.py")], input=json.dumps(payload),
                       capture_output=True, text=True, env=ambiente, timeout=60)
    return r.returncode


class ConfigQualidade(unittest.TestCase):
    def setUp(self):
        self.p = Path(tempfile.mkdtemp(prefix="empresa-cfg-"))
        self.addCleanup(shutil.rmtree, self.p, True)

    def editar(self, rel, cargo, ferramenta="Edit"):
        return politica({"tool_name": ferramenta, "tool_input": {"file_path": str(self.p / rel)}, "agent_type": cargo}, self.p)

    def test_reconhece_as_configs(self):
        for nome in (".eslintrc", ".eslintrc.json", "eslint.config.mjs", "eslint.config.base.mjs", ".prettierrc",
                     "prettier.config.cjs", "biome.json", ".biome.jsonc", "ruff.toml", ".ruff.toml", "stylelint.config.ts",
                     ".markdownlint.yaml", ".markdownlint-cli2.jsonc", ".eslintignore", ".prettierignore",
                     ".semgrepignore", ".gitleaksignore", ".gitleaks.toml", "apps/web/ESLINT.CONFIG.JS"):
            with self.subTest(nome=nome):
                self.assertTrue(E.eh_config_qualidade(nome))
        for nome in ("package.json", "tsconfig.json", "vite.config.ts", "vitest.config.ts", "eslint.md",
                     "src/prettier.ts", "pyproject.toml", "biome.ts"):
            with self.subTest(nome=nome):
                self.assertFalse(E.eh_config_qualidade(nome))

    def test_criar_pode_alterar_nao(self):
        for cargo in ("frontend-engineer", "backend-engineer", "devops-engineer", "qa-engineer"):
            with self.subTest(cargo=cargo, caso="criar"):
                self.assertEqual(self.editar("eslint.config.js", cargo, "Write"), 0 if cargo != "qa-engineer" else 2)
        (self.p / "eslint.config.js").write_text("export default []\n")
        (self.p / ".eslintignore").write_text("dist\n")
        for cargo in ("frontend-engineer", "backend-engineer", "devops-engineer"):
            for rel in ("eslint.config.js", ".eslintignore"):
                for f in ("Edit", "Write", "MultiEdit"):
                    with self.subTest(cargo=cargo, rel=rel, f=f):
                        self.assertEqual(self.editar(rel, cargo, f), 2)

    def test_terminal(self):
        (self.p / ".prettierrc").write_text("{}\n")
        for cmd in ("echo 'src/' >> .eslintignore", "sed -i 's/error/off/' eslint.config.mjs", "rm .prettierrc",
                    "cp /tmp/x .eslintrc.json", "tee -a .semgrepignore < lista"):
            with self.subTest(cmd=cmd):
                self.assertEqual(politica({"tool_name": "Bash", "tool_input": {"command": cmd},
                                           "agent_type": "frontend-engineer"}, self.p), 2)
        for cmd in ("cat .eslintrc.json", "npx eslint . --max-warnings 0", "npx prettier --check src"):
            with self.subTest(cmd=cmd):
                self.assertEqual(politica({"tool_name": "Bash", "tool_input": {"command": cmd},
                                           "agent_type": "frontend-engineer"}, self.p), 0)

    def test_sessao_principal_e_codigo_comum_seguem_livres(self):
        (self.p / "eslint.config.js").write_text("export default []\n")
        self.assertEqual(politica({"tool_name": "Edit", "tool_input": {"file_path": str(self.p / "eslint.config.js")}},
                                  self.p), 0, "o dono, na sessão principal, decide a config")
        (self.p / "src").mkdir()
        (self.p / "src" / "a.ts").write_text("x\n")
        self.assertEqual(self.editar("src/a.ts", "frontend-engineer"), 0)


if __name__ == "__main__":
    unittest.main()
