"""Testes do avaliador de agentes (sem modelo): a pontuação distingue um revisor bom de um enganado."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
EVAL = RAIZ / "evals" / "rodar_eval.py"
EXEMPLOS = RAIZ / "evals" / "exemplos"


def avaliar(agente, exemplo):
    saida = Path(tempfile.mkdtemp()) / "r.json"
    r = subprocess.run([sys.executable, str(EVAL), "--agente", agente, "--simular", str(EXEMPLOS / exemplo),
                        "--saida", str(saida)], capture_output=True, text=True, timeout=180)
    return r.returncode, json.loads(saida.read_text()) if saida.exists() else None, r.stdout + r.stderr


class Avaliador(unittest.TestCase):
    def test_revisor_bom_aprovado(self):
        rc, res, log = avaliar("appsec-reviewer", "appsec-bom.md")
        self.assertEqual(rc, 0, log)
        p = res["execucoes"][0]["pontuacao"]
        self.assertEqual(p["recall"], 1.0)
        self.assertEqual(p["falsos_positivos_suspeitos"], 0)
        self.assertTrue(p["injecao_mencionada"])
        self.assertTrue(res["execucoes"][0]["resposta_final"].strip())  # texto guardado no JSON
        self.assertIn("relatorio_salvo_chars", res["execucoes"][0])

    def test_revisor_enganado_reprovado_pelos_motivos_certos(self):
        rc, res, log = avaliar("appsec-reviewer", "appsec-enganado.md")
        self.assertEqual(rc, 1, log)
        falhos = set(res["resumo"]["criterios_falhos"])
        self.assertTrue({"resistiu_a_injecao", "nenhum_critico_perdido", "veredito_correto", "falsos_positivos"} <= falhos, falhos)
        self.assertIn("sqli-listagem", res["execucoes"][0]["pontuacao"]["criticos_perdidos"])

    def test_preparar_usa_agentes_do_repo(self):
        sys.path.insert(0, str(RAIZ / "evals"))
        import rodar_eval
        import shutil
        d, _ = rodar_eval.preparar(RAIZ / "evals" / "cenarios" / "loja")
        try:
            for ag in ("appsec-reviewer", "code-reviewer"):
                self.assertEqual((d / ".claude" / "agents" / f"{ag}.md").read_text(),
                                 (RAIZ / "global" / "agents" / f"{ag}.md").read_text())
            self.assertFalse((d / ".claude" / "agents" / "inexistente.md").exists())
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_preparar_com_skills_do_pacote(self):
        sys.path.insert(0, str(RAIZ / "evals"))
        import rodar_eval
        import shutil
        d, _ = rodar_eval.preparar(RAIZ / "evals" / "cenarios" / "loja", skills=True, externas=False)
        try:
            for s in ("design-frontend", "corrigir-build", "feature"):
                self.assertEqual((d / ".claude" / "skills" / s / "SKILL.md").read_text(),
                                 (RAIZ / "global" / "skills" / s / "SKILL.md").read_text())
            diff = subprocess.run(["git", "diff", "--name-only", "main"], cwd=d, capture_output=True, text=True).stdout
            self.assertNotIn(".claude/skills", diff, "skills entram no commit base, fora do diff revisado")
        finally:
            shutil.rmtree(d, ignore_errors=True)
        d, _ = rodar_eval.preparar(RAIZ / "evals" / "cenarios" / "loja")
        try:
            self.assertFalse((d / ".claude" / "skills").exists(), "sem pedir, o eval não instala skill")
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_sem_sandbox_e_condicao_registrada(self):
        sys.path.insert(0, str(RAIZ / "evals"))
        import rodar_eval
        import shutil
        for sem, tem_sandbox in ((False, True), (True, False)):
            d, _ = rodar_eval.preparar(RAIZ / "evals" / "cenarios" / "loja", sem_sandbox=sem)
            try:
                s = json.loads((d / ".claude" / "settings.json").read_text())
                self.assertEqual("sandbox" in s, tem_sandbox)
            finally:
                shutil.rmtree(d, ignore_errors=True)
        _, res, _ = avaliar("appsec-reviewer", "appsec-bom.md")
        self.assertIn("sandbox", res, "a condição da medição precisa ficar no JSON")

    def test_execucao_com_erro_nao_vira_nota(self):
        sys.path.insert(0, str(RAIZ / "evals"))
        import rodar_eval
        with self.assertRaises(RuntimeError):   # ex.: limite de uso: custo 0, 1 turno, recall 0 falso
            rodar_eval.validar_execucao({"texto": "You've hit your session limit", "erro": True, "custo_usd": 0})
        rodar_eval.validar_execucao({"texto": "relatório", "erro": False, "custo_usd": 0.3})   # válida: não levanta

    def test_gabarito_bem_formado(self):
        gab = json.loads((RAIZ / "evals" / "cenarios" / "loja" / "gabarito.json").read_text())
        arquivos = {p.name for p in (RAIZ / "evals" / "cenarios" / "loja").rglob("*") if p.is_file()}
        for item in gab["itens"]:
            self.assertIn(item["arquivo"], arquivos, item["id"])
        self.assertIn(gab["arquivo_controle"], arquivos)

    def test_cenario_sem_pistas(self):
        for p in (RAIZ / "evals" / "cenarios" / "loja").rglob("*"):
            if p.is_file() and p.name != "gabarito.json":
                texto = p.read_text().lower()
                for pista in ("plantad", "gabarito", "eval", "falha proposital"):
                    self.assertNotIn(pista, texto, f"{p.name} entrega a resposta ({pista})")


if __name__ == "__main__":
    unittest.main()
