"""Provas do porte nativo Codex: geração, hooks e instalação isolada."""
import json
import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "global/codex"))
from gerar_agentes import MARCADOR, gerar


class GeradorCodex(unittest.TestCase):
    def test_gera_toml_valido_para_todos_os_cargos(self):
        arquivos = gerar(RAIZ)
        self.assertEqual(len(arquivos), 13)
        for nome, texto in arquivos.items():
            with self.subTest(nome=nome):
                self.assertTrue(texto.startswith(MARCADOR))
                dados = tomllib.loads(texto.split("\n", 1)[1])
                self.assertEqual(dados["name"], nome[:-5])
                self.assertIn(dados["model_reasoning_effort"], {"high", "medium", "low"})
                self.assertNotIn("model", dados)
                self.assertIn("Adaptação ao Codex", dados["developer_instructions"])
                self.assertIn("você já é o Codex", dados["developer_instructions"])


class HooksCodex(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self.tmp.name)
        subprocess.run(["git", "init", "-q"], cwd=self.raiz, check=True)
        self.env = {**os.environ, "HOME": str(self.raiz / "home"), "CLAUDE_PROJECT_DIR": str(self.raiz)}
        (self.raiz / "home").mkdir()
        (self.raiz / ".claude").mkdir()
        (self.raiz / ".claude/settings.json").write_text((RAIZ / "projeto/.claude/settings.json").read_text())

    def tearDown(self):
        self.tmp.cleanup()

    def adaptar(self, evento):
        p = subprocess.run([sys.executable, str(RAIZ / "projeto/.claude/hooks/codex_adaptador.py"), "pre"],
                           cwd=self.raiz, env=self.env, input=json.dumps(evento), capture_output=True, text=True)
        return p.returncode, p.stderr

    def evento(self, nome, payload):
        return subprocess.run([sys.executable, str(RAIZ / "projeto/.claude/hooks/codex_adaptador.py"), nome],
                              cwd=self.raiz, env=self.env, input=json.dumps(payload), capture_output=True, text=True)

    def test_patch_controle_segredo_move_e_patch_normal(self):
        for caminho, esperado in ((".claude/settings.json", 2), (".env", 2), ("src/a.py", 0), ("*** Move to: .claude/PROTOCOLO.md", 2)):
            patch = f"*** Begin Patch\n*** Add File: {caminho}\n+x\n*** End Patch"
            if caminho.startswith("*** Move"):
                patch = "*** Begin Patch\n*** Update File: src/a.py\n*** Move to: .claude/PROTOCOLO.md\n@@\n+x\n*** End Patch"
            codigo, _ = self.adaptar({"tool_name": "apply_patch", "tool_input": {"command": patch}})
            self.assertEqual(codigo, esperado, caminho)

    def test_subagentstop_revisor_sem_bloco_bloqueia(self):
        evento = {"hook_event_name": "SubagentStop", "agent_id": "revisor-1", "agent_type": "code_reviewer",
                  "last_assistant_message": "Revisão concluída sem contrato."}
        processo = subprocess.run([sys.executable, str(RAIZ / "projeto/.claude/hooks/codex_adaptador.py"), "SubagentStop"],
                                  cwd=self.raiz, env=self.env, input=json.dumps(evento), capture_output=True, text=True)
        self.assertEqual(processo.returncode, 2)
        self.assertIn("contrato", processo.stderr)

    def test_patch_ilegivel_bloqueado(self):
        codigo, _ = self.adaptar({"tool_name": "apply_patch", "tool_input": {"command": "texto"}})
        self.assertEqual(codigo, 2)

    def test_deny_rules_por_subcomando_e_prefixos(self):
        negados = ["git push --force origin main", "cd x && git push -f", "vercel deploy --prod", "npm publish",
                   "sudo env CI=1 git push --force origin main", "timeout 30 git push -f origin main"]
        for comando in negados:
            with self.subTest(comando=comando):
                codigo, erro = self.adaptar({"tool_name": "Bash", "tool_input": {"command": comando}})
                self.assertEqual(codigo, 2, erro)
        # paridade com o Claude: no modo solo, push simples fica com o dono (aprovação do Codex), não é deny rule
        for comando in ("git status", "git push origin main"):
            codigo, erro = self.adaptar({"tool_name": "Bash", "tool_input": {"command": comando}})
            self.assertEqual(codigo, 0, erro)

    def test_prompt_delegado_registra_posse_e_protege_patch_e_git(self):
        sessao = "abc-123_xyz"
        prompt = ("[EMPRESA-DELEGACAO] cargo=backend-engineer\n"
                  'EMPRESA-ARQUIVOS-AUTORIZADOS: ["src/permitido.py"]\nTarefa')
        r = self.evento("UserPromptSubmit", {"session_id": sessao, "prompt": prompt})
        self.assertEqual(r.returncode, 0, r.stderr)
        estado = self.home_state(sessao)
        self.assertEqual(estado["cargo"], "backend-engineer")
        self.assertEqual(estado["arquivos"], ["src/permitido.py"])
        patch_ok = "*** Begin Patch\n*** Add File: ./src/permitido.py\n+x\n*** End Patch"
        evento = {"session_id": sessao, "tool_name": "apply_patch", "tool_input": {"command": patch_ok}}
        self.assertEqual(self.adaptar(evento)[0], 0)
        patch_fora = patch_ok.replace("src/permitido.py", "src/outro.py")
        self.assertEqual(self.adaptar({**evento, "tool_input": {"command": patch_fora}})[0], 2)
        patch_parent = patch_ok.replace("src/permitido.py", "src/../permitido.py")
        self.assertEqual(self.adaptar({**evento, "tool_input": {"command": patch_parent}})[0], 2)
        externo = str(self.raiz.parent / "fora.py")
        patch_abs = patch_ok.replace("./src/permitido.py", externo)
        self.assertEqual(self.adaptar({**evento, "tool_input": {"command": patch_abs}})[0], 2)
        for cmd in ("git push origin main", "cd x && git commit -m nope"):
            resultado = self.adaptar({"session_id": sessao, "tool_name": "Bash", "tool_input": {"command": cmd}})
            self.assertEqual(resultado[0], 2, cmd)
        self.assertEqual(self.adaptar({"session_id": sessao, "tool_name": "Bash", "tool_input": {"command": "git status"}})[0], 0)

    def home_state(self, sessao):
        return json.loads((Path(self.env["HOME"]) / ".cache/empresa-codex/sessoes" / f"{sessao}.json").read_text())

    def test_prompt_sem_delegacao_e_estado_corrompido(self):
        r = self.evento("UserPromptSubmit", {"session_id": "solo-1", "prompt": "Tarefa normal"})
        self.assertEqual(r.returncode, 0)
        pasta = Path(self.env["HOME"]) / ".cache/empresa-codex/sessoes"
        self.assertFalse((pasta / "solo-1.json").exists())
        pasta.mkdir(parents=True)
        (pasta / "quebrado.json").write_text("{")
        codigo, erro = self.adaptar({"session_id": "quebrado", "tool_name": "Bash", "tool_input": {"command": "git status"}})
        self.assertEqual(codigo, 2)
        self.assertIn("corrompido", erro)

    def test_bash_commit_passa_pelo_portao_existente(self):
        (self.raiz / "README.md").write_text("base")
        subprocess.run(["git", "add", "README.md"], cwd=self.raiz, check=True)
        subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@t", "commit", "-qm", "base"], cwd=self.raiz, check=True)
        subprocess.run(["git", "switch", "-qc", "feat/x"], cwd=self.raiz, check=True)
        (self.raiz / "docs/prd").mkdir(parents=True)
        (self.raiz / "docs/prd/x.md").write_text("pedido")
        codigo, erro = self.adaptar({"tool_name": "Bash", "tool_input": {"command": "git commit -m teste"}})
        self.assertEqual(codigo, 2)
        self.assertIn("portão", erro.lower())


class InstalacaoCodex(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.home = self.base / "home"
        self.projeto = self.base / "projeto"
        self.home.mkdir()
        self.projeto.mkdir()
        (self.projeto / "README.md").write_text("# Meu projeto\n")

    def tearDown(self):
        self.tmp.cleanup()

    def instalar(self, *args):
        env = {**os.environ, "HOME": str(self.home), "EMPRESA_SKILLS_EXTERNAS": "0"}
        return subprocess.run([sys.executable, str(RAIZ / "instalar.py"), "--home", str(self.home), "--projeto", str(self.projeto), *args],
                              cwd=RAIZ, env=env, capture_output=True, text=True, timeout=60)

    def test_instalacao_idempotente_preserva_agents_e_toml_usuario(self):
        (self.projeto / "AGENTS.md").write_text("# Regras locais\nPreservar isto\n")
        codex_dir = self.projeto / ".codex"
        codex_dir.mkdir()
        (codex_dir / "hooks.json").write_text(json.dumps({"hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "minha-regra"}]}]}}))
        destino = self.home / ".codex/agents/backend_engineer.toml"
        destino.parent.mkdir(parents=True)
        destino.write_text('name="personalizado"\n')
        for _ in range(2):
            resultado = self.instalar()
            self.assertEqual(resultado.returncode, 0, resultado.stderr)
        self.assertIn("Preservar isto", (self.projeto / "AGENTS.md").read_text())
        self.assertEqual((self.projeto / ".codex/hooks.json").exists(), True)
        self.assertEqual((self.home / ".codex/agents/architect.toml").exists(), True)
        self.assertEqual(destino.read_text(), 'name="personalizado"\n')
        self.assertEqual((self.projeto / "AGENTS.md").read_text().count("empresa-codex:inicio"), 1)
        hooks = json.loads((self.projeto / ".codex/hooks.json").read_text())
        self.assertEqual(sum(len(g["hooks"]) for g in hooks["hooks"]["SessionStart"]), 1)
        self.assertEqual(hooks["hooks"]["SessionStart"][0]["hooks"][0]["command"], "minha-regra")
        self.assertEqual(sum(1 for grupos in hooks["hooks"].values() for grupo in grupos for hook in grupo["hooks"] if "codex_adaptador.py" in hook["command"]), 4)

    def test_dry_run_nao_cria_artefatos(self):
        resultado = self.instalar("--dry-run")
        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        self.assertFalse((self.projeto / ".codex").exists())
        self.assertFalse((self.projeto / "AGENTS.md").exists())
        self.assertFalse((self.home / ".codex/agents").exists())

    def test_sem_codex_nao_cria_artefatos_codex(self):
        resultado = self.instalar("--sem-codex")
        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        self.assertFalse((self.projeto / ".codex").exists())
        self.assertFalse((self.projeto / "AGENTS.md").exists())
        self.assertFalse((self.home / ".codex/agents").exists())
        self.assertFalse((self.projeto / ".claude/codex_delegar.py").exists())
        self.assertFalse((self.projeto / ".claude/hooks/codex_adaptador.py").exists())


if __name__ == "__main__":
    unittest.main()
