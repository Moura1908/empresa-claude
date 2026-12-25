"""Consolidação (T-11): contrato mais exigente, agente interrompido, instalador que registra o que instalou."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_empresa import FLUXO, RAIZ, E, bash, bloco, ferramenta, git, hook
from test_portao_confiavel import Feature, ambiente
import escanear_segredos as S


class Contrato(Feature):
    def problemas(self, cargo="code-reviewer", **troca):
        dados = {"veredito": "APROVADO", "abertos": {"critico": 0, "alto": 0, "medio": 0, "baixo": 0},
                 "evidencias": [{"comando": "npm test", "saida": 0}], "relatorio": "docs/reviews/x.md", **troca}
        return E.validar_resultado(cargo, dados)

    def test_contagem_e_comando_precisam_fazer_sentido(self):
        self.assertEqual(self.problemas(), [])
        base = {"critico": 0, "alto": 0, "medio": 0, "baixo": 0}
        for abertos in ({**base, "alto": -1}, {**base, "critico": False}, {**base, "baixo": "0"}):
            self.assertTrue(self.problemas(abertos=abertos, veredito="REPROVADO"), abertos)
        for ev in ({"comando": "", "saida": 0}, {"comando": "  ", "saida": 0}, {"comando": None, "saida": 0}, {"comando": "x", "saida": False}):
            self.assertTrue(self.problemas(evidencias=[ev]), ev)
        for dados in ([], "texto", 3):
            self.assertTrue(E.validar_resultado("qa-engineer", dados), dados)

    def test_relatorio_citado_precisa_existir(self):
        for rel in ("docs/reviews/nao-existe.md", "src/a.ts", "../fora.md", "docs/reviews"):
            with self.subTest(rel=rel):
                self.evento("SubagentStart", "code-reviewer", f"c-{rel}")
                rc, err = self.evento("SubagentStop", "code-reviewer", f"c-{rel}", bloco(rel=rel))
                self.assertEqual(rc, 2)
                self.assertIn("relatório", err)
        self.evento("SubagentStart", "code-reviewer", "ok")
        self.assertEqual(self.evento("SubagentStop", "code-reviewer", "ok", bloco(rel=str(self.p / "docs/reviews/x.md")))[0], 0)


class Violacoes(Feature):
    def ciclo(self, cargo, durante, sessao="s1"):
        base = {"agent_type": cargo, "agent_id": f"{cargo}-1", "session_id": sessao}
        hook("registrar_subagente.py", {**base, "hook_event_name": "SubagentStart"}, self.p)
        durante()
        return hook("registrar_subagente.py", {**base, "hook_event_name": "SubagentStop", "last_assistant_message": bloco()}, self.p)

    def abertas(self):
        return [a for v in E.violacoes_abertas(str(self.p)) for a in v["arquivos"]]

    def test_dev_de_outra_sessao_que_nunca_terminou_nao_encobre_o_revisor(self):
        hook("registrar_subagente.py", {"hook_event_name": "SubagentStart", "agent_type": "backend-engineer", "agent_id": "morto",
                                        "session_id": "s0"}, self.p)
        self.ciclo("code-reviewer", lambda: self.escrever("src/a.ts", "mexi\n"))
        self.assertEqual(self.abertas(), ["src/a.ts"])

    def test_dev_interrompido_na_mesma_sessao_vence_com_o_tempo(self):
        hook("registrar_subagente.py", {"hook_event_name": "SubagentStart", "agent_type": "backend-engineer", "agent_id": "morto",
                                        "session_id": "s1"}, self.p)
        reg = self.p / ".claude" / "estado" / "subagentes.jsonl"
        reg.write_text(re.sub(r'"ts": "[^"]+"', '"ts": "2026-01-01T00:00:00"', reg.read_text()))
        self.ciclo("code-reviewer", lambda: self.escrever("src/a.ts", "mexi\n"))
        self.assertEqual(self.abertas(), ["src/a.ts"])

    def test_dev_ativo_agora_continua_contando(self):
        hook("registrar_subagente.py", {"hook_event_name": "SubagentStart", "agent_type": "backend-engineer", "agent_id": "vivo",
                                        "session_id": "s1"}, self.p)
        self.ciclo("code-reviewer", lambda: self.escrever("src/a.ts", "mexi\n"))
        self.assertEqual(self.abertas(), [])

    def test_saida_de_teste_nao_e_violacao_mas_muda_a_impressao(self):
        antes = E.hash_estado(str(self.p))
        self.ciclo("code-reviewer", lambda: [self.escrever(r, "x\n") for r in (
            "coverage/lcov.info", "apps/web/test-results/a.xml", "playwright-report/index.html", ".nyc_output/x", "src/__pycache__/a.pyc")])
        self.assertEqual(self.abertas(), [])
        self.assertNotEqual(E.hash_estado(str(self.p)), antes, "código escondido em coverage/ continua invalidando a revisão")
        self.ciclo("appsec-reviewer", lambda: self.escrever("src/coverage.ts", "x\n"))
        self.assertEqual(self.abertas(), ["src/coverage.ts"])

    def test_commit_feito_por_revisor_e_violacao(self):
        self.ciclo("code-reviewer", lambda: git(self.p, "commit", "-qm", "x", "--allow-empty", "--no-verify"))
        self.assertEqual(self.abertas(), ["(commit novo na branch)"])


class Regras(Feature):
    def politica(self, d):
        return hook("politica_cargos.py", d, self.p)[0]

    def test_nenhum_cargo_altera_o_empresa_md(self):
        self.escrever(".claude/EMPRESA.md", "# regras\n")
        self.escrever("docs/EMPRESA.md", "# outro\n")
        for cargo in ("backend-engineer", "tech-writer"):
            self.assertEqual(self.politica(ferramenta("Edit", str(self.p / ".claude/EMPRESA.md"), cargo)), 2, cargo)
        self.assertEqual(self.politica(bash("sed -i s/a/b/ .claude/EMPRESA.md", "backend-engineer")), 2)
        self.assertEqual(self.politica(ferramenta("Edit", str(self.p / "docs/EMPRESA.md"), "tech-writer")), 0)
        self.assertEqual(self.politica(ferramenta("Edit", str(self.p / ".claude/EMPRESA.md"), "")), 0, "a sessão principal preenche no kickoff")

    def test_documentacao_so_conta_depois_que_o_tech_writer_termina(self):
        for pasta in ("design", "security"):
            self.escrever(f"docs/{pasta}/{self.slug}.md", "# x\n")
        self.aprovar("appsec-reviewer", "sre-reviewer")
        etapa = lambda: json.loads(subprocess.run([sys.executable, str(FLUXO), "proximo", "--json"], cwd=self.p, capture_output=True,
                                                  text=True, env=ambiente(self.p)).stdout)["etapa"]
        self.assertEqual(etapa(), "7-documentacao")
        hook("controlar_delegacao.py", {"tool_name": "Agent", "session_id": "s", "tool_input": {"subagent_type": "tech-writer"}}, self.p)
        self.evento("SubagentStart", "tech-writer", "t1")
        self.assertEqual(etapa(), "7-documentacao", "pedir não é entregar")
        self.evento("SubagentStop", "tech-writer", "t1", "pronto")
        self.assertEqual(etapa(), "8-entrega")

    def test_senha_de_url_de_banco_sai_mascarada(self):
        saida = S.mascarar_linha("DATABASE_URL=postgres://app:Tr0ub4dor&3@db.exemplo.com:5432/x")
        self.assertNotIn("Tr0ub4dor", saida)
        self.assertIn("postgres://app:****@db.exemplo.com", saida)

    def test_status_mostra_a_conferencia_em_qualquer_branch(self):
        git(self.p, "checkout", "-qb", "chore/x")
        r = subprocess.run([sys.executable, str(FLUXO), "status"], cwd=self.p, capture_output=True, text=True, env=ambiente(self.p))
        self.assertIn("conferência no git", r.stdout)


class InstaladorRegistra(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.t, True)
        self.home, self.p = self.t / "home", self.t / "p"
        self.home.mkdir()
        self.p.mkdir()

    def instalar(self, *extra):
        r = subprocess.run([sys.executable, str(RAIZ / "instalar.py"), "--home", str(self.home), "--projeto", str(self.p),
                            "--sem-skills-externas", *extra], capture_output=True, text=True, env=ambiente(self.p))
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def backups(self):
        return sorted(x.name.split(".bak-")[0] for x in self.p.iterdir() if ".bak-" in x.name)

    def test_claude_md_e_gitignore_ganham_backup(self):
        (self.p / "CLAUDE.md").write_text("# meu\n")
        (self.p / ".gitignore").write_text("node_modules\n")
        self.instalar()
        self.assertEqual(self.backups(), [".gitignore", "CLAUDE.md"])
        self.instalar()
        self.assertEqual(len(self.backups()), 2, "reinstalar sem mudança não gera backup")

    def test_sem_backup_se_o_git_ja_guarda_o_original(self):
        git(self.p, "init", "-q", "-b", "main")
        for k, v in (("user.email", "t@t"), ("user.name", "t")):
            git(self.p, "config", k, v)
        (self.p / "CLAUDE.md").write_text("# meu\n")
        (self.p / ".gitignore").write_text("node_modules\n")
        git(self.p, "add", "-A")
        git(self.p, "commit", "-qm", "x")
        (self.p / ".gitignore").write_text("node_modules\ndist\n")        # este tem mudança não commitada
        self.instalar()
        self.assertEqual(self.backups(), [".gitignore"])

    def test_versao_instalada_e_arquivo_aposentado(self):
        self.assertNotIn("aposentado", self.instalar())
        versao = (RAIZ / "VERSION").read_text().strip()
        registros = [self.p / ".claude" / "estado" / "instalacao.json", self.home / ".claude" / "hooks" / "empresa" / "instalacao.json"]
        for arq in registros:
            dados = json.loads(arq.read_text())
            self.assertEqual(dados["versao"], versao)
            velho = arq.parent.parent / "velho.md" if "estado" in str(arq) else self.home / ".claude" / "agents" / "velho.md"
            velho.write_text("x")
            sumido = "agents/apagado.md"
            dados["arquivos"] += [os.path.relpath(velho, self.p if "estado" in str(arq) else self.home), sumido]
            arq.write_text(json.dumps(dados))
        saida = self.instalar()
        self.assertEqual(saida.count("velho.md"), 2, saida)
        self.assertNotIn("apagado.md", saida, "o que já não existe não precisa de aviso")
        self.assertTrue((self.home / ".claude/agents/velho.md").exists(), "avisa, não apaga")
        self.assertIn("velho.md", self.instalar(), "continua avisando enquanto o arquivo existir")
        (self.home / ".claude/agents/velho.md").unlink()
        (self.p / ".claude/velho.md").unlink()
        self.assertNotIn("velho.md", self.instalar())
        git(self.p, "init", "-q", "-b", "main")
        r = subprocess.run([sys.executable, ".claude/fluxo.py", "status"], cwd=self.p, capture_output=True, text=True, env=ambiente(self.p))
        self.assertIn(f"empresa: {versao}", r.stdout)

    def test_simulacao_nao_grava_registro(self):
        self.instalar("--dry-run")
        self.assertEqual(list(self.p.iterdir()), [])
        self.assertEqual(list(self.home.iterdir()), [])


class Documentos(unittest.TestCase):
    def test_textos_sem_versao_velha_nem_promessa_forte(self):
        versoes = re.findall(r"\d+\.\d+\.\d+", (RAIZ / "docs/prompt-instalacao.md").read_text())
        self.assertEqual(set(versoes), {"2.1.314"}, "a versão do pacote envelhece ali; só a mínima do Claude Code é citada")
        self.assertNotIn("garantia forte", (RAIZ / "projeto/.claude/SEGURANCA.md").read_text())
        reviews = (RAIZ / "projeto/docs/reviews/README.md").read_text()
        self.assertRegex(reviews, r"MÉDIO\*\* do `appsec-reviewer`.*bloqueia")
        self.assertFalse((RAIZ / ".impeccable").exists())

    def test_versao_minima_e_a_mesma_em_todo_lugar(self):
        minimo = re.search(r"CLAUDE_MINIMO = \((\d+), (\d+), (\d+)\)", (RAIZ / "instalar.py").read_text()).groups()
        for doc in ("README.md", "docs/instalacao.md", "docs/prompt-instalacao.md"):
            self.assertIn(".".join(minimo), (RAIZ / doc).read_text(), doc)


if __name__ == "__main__":
    unittest.main()
