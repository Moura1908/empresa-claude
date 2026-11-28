"""Testes determinísticos do encaminhador, sem plugin, rede ou modelo."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SCRIPT = RAIZ / "projeto/.claude/codex_delegar.py"


class CodexDelegar(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        (self.home / ".codex/agents").mkdir(parents=True)
        (self.home / ".codex/agents/backend_engineer.toml").write_text('developer_instructions = "Instrução exclusiva do cargo"')
        (self.home / ".claude/agents").mkdir(parents=True)
        self.projeto = self.home / "projeto"
        self.projeto.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=self.projeto, check=True)
        subprocess.run(["git", "config", "user.email", "t@t"], cwd=self.projeto, check=True)
        subprocess.run(["git", "config", "user.name", "T"], cwd=self.projeto, check=True)
        (self.projeto / "test_example.py").write_text("base")
        (self.projeto / ".claude/estado").mkdir(parents=True)
        subprocess.run(["git", "add", "-f", "test_example.py"], cwd=self.projeto, check=True)
        subprocess.run(["git", "commit", "-qm", "base"], cwd=self.projeto, check=True)
        self.fake = self.home / "fake.py"
        self.fake.write_text('''import json,sys,pathlib,os\na=sys.argv[1:]\nif a[0]=="task":\n p=pathlib.Path(a[a.index("--prompt-file")+1]); print(json.dumps({"jobId":"j1","status":"queued"}))\nelif a[0]=="status": print(json.dumps({"job":{"id":"j1","status":os.environ.get("FAKE_STATUS","completed")}}))\nelse: print(json.dumps({"job":{"id":"j1"},"storedJob":{"result":"dado interno","rendered":"relatorio final","request":{"prompt":"SEGREDO_PROMPT"}}}))\n''')
        self.env = os.environ.copy()
        self.env.update({"TMPDIR": str(self.home), "HOME": str(self.home), "CLAUDE_PROJECT_DIR": str(self.projeto), "EMPRESA_CODEX_CMD": f"{sys.executable} {self.fake}"})

    def tearDown(self):
        self.tmp.cleanup()

    def rodar(self, *args, env=None):
        return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=self.projeto, env=env or self.env, capture_output=True, text=True)

    def test_recusa_cargo_invalido_e_arquivo_qa_nao_teste(self):
        self.assertEqual(self.rodar("--cargo", "outro", "--arquivos", "x", "--tarefa", "x").returncode, 2)
        self.assertEqual(self.rodar("--cargo", "qa-engineer", "--arquivos", "src/a.py", "--tarefa", "x").returncode, 2)

    def test_prompt_contém_cargo_instrucoes_e_arquivos(self):
        r = self.rodar("--cargo", "backend-engineer", "--arquivos", "test_example.py", "--tarefa", "Tarefa integral")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertIn("relatorio final", r.stdout)
        self.assertFalse(list(self.home.glob("empresa-codex-*")))
        self.assertNotIn("SEGREDO_PROMPT", r.stdout)

    def test_controle_ignorado_gera_codigo_quatro(self):
        self.fake.write_text(self.fake.read_text().replace('p=pathlib.Path(a[a.index("--prompt-file")+1]);', 'p=pathlib.Path(a[a.index("--prompt-file")+1]); pathlib.Path(".claude/estado/resultados.jsonl").write_text("falso");'))
        r=self.rodar("--cargo", "backend-engineer", "--arquivos", "test_example.py", "--tarefa", "x")
        self.assertEqual(r.returncode, 4, r.stdout+r.stderr)

    def test_job_pendente_e_falha(self):
        r=self.rodar("--cargo", "backend-engineer", "--arquivos", "test_example.py", "--tarefa", "x", env={**self.env,"FAKE_STATUS":"running"})
        self.assertEqual(r.returncode,75)
        r=self.rodar("--aguardar-job", "j1", env={**self.env,"FAKE_STATUS":"failed"})
        self.assertEqual(r.returncode,5)

    def test_fora_da_lista_e_arquivo_rastreado_apagado(self):
        self.fake.write_text(self.fake.read_text().replace('p=pathlib.Path(a[a.index("--prompt-file")+1]);', 'p=pathlib.Path(a[a.index("--prompt-file")+1]); pathlib.Path("other.txt").write_text("fora"); pathlib.Path("test_example.py").unlink();'))
        r=self.rodar("--cargo", "backend-engineer", "--arquivos", "test_example.py", "--tarefa", "x")
        self.assertEqual(r.returncode,3, r.stdout+r.stderr)
        self.assertIn("FORA DA LISTA: other.txt",r.stdout)
        self.assertIn("test_example.py",r.stdout)

    def test_renomeacao_e_tarefa_apenas_em_docs_tarefas(self):
        (self.projeto / "docs/tarefas/t1").mkdir(parents=True)
        tarefa=self.projeto / "docs/tarefas/t1/01-backend-engineer.md"
        tarefa.write_text("Tarefa documentada")
        outside=self.projeto / "outside.md"
        outside.write_text("x")
        r=self.rodar("--cargo","backend-engineer","--arquivos","test_example.py","--tarefa-arquivo","outside.md")
        self.assertEqual(r.returncode,2)
        self.fake.write_text(self.fake.read_text().replace('p=pathlib.Path(a[a.index("--prompt-file")+1]);', 'p=pathlib.Path(a[a.index("--prompt-file")+1]); pathlib.Path("test_example.py").rename("renamed.py");'))
        r=self.rodar("--cargo","backend-engineer","--arquivos","test_example.py","--tarefa-arquivo",str(tarefa.relative_to(self.projeto)))
        self.assertEqual(r.returncode,3,r.stdout+r.stderr)
        self.assertIn("renamed.py",r.stdout)

    def test_companion_texto_inesperado_e_caminho_invalido(self):
        self.fake.write_text('print("job started")')
        r=self.rodar("--cargo", "backend-engineer", "--arquivos", "test_example.py", "--tarefa", "x")
        self.assertEqual(r.returncode,2)
        self.assertIn("Resposta inesperada", r.stderr)
        self.assertEqual(self.rodar("--cargo", "backend-engineer", "--arquivos", "../fora", "--tarefa", "x").returncode,2)


if __name__ == "__main__":
    unittest.main()
