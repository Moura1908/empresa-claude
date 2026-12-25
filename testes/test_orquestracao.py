"""Orquestração determinística do /feature: `fluxo.py proximo`.

A próxima etapa é derivada só de evidências (docs/, código alterado, registros dos hooks e
impressão digital do código). Os testes montam cada estado com os hooks reais, sem modelo e
sem rede, e conferem a etapa, os cargos e o checkpoint humano, inclusive na retomada.
"""
import json
import os
import subprocess
import sys
import unittest

from test_empresa import FLUXO, bloco, git, hook, novo_repo

DEVS = ["backend-engineer", "database-engineer", "devops-engineer", "frontend-engineer", "observability-engineer"]
TIPO = {"code-reviewer": "code", "appsec-reviewer": "appsec", "qa-engineer": "qa", "sre-reviewer": "prr"}


class Base(unittest.TestCase):
    slug = "carrinho"

    def setUp(self):
        self.p = novo_repo()
        git(self.p, "checkout", "-qb", f"feat/{self.slug}")

    def proximo(self, *args):
        amb = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "EMPRESA_"))}
        r = subprocess.run([sys.executable, str(FLUXO), "proximo", *args, "--json"], cwd=self.p, capture_output=True,
                           text=True, env={**amb, "CLAUDE_PROJECT_DIR": str(self.p)})
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def doc(self, pasta, texto="# doc\n"):
        (self.p / "docs" / pasta).mkdir(parents=True, exist_ok=True)
        (self.p / "docs" / pasta / f"{self.slug}.md").write_text(texto)

    def aprovar(self, etapa):
        """O dono responde "Aprovar" à pergunta do portão."""
        texto = f"Aprova? [aprovar:{etapa}:{self.slug}]"
        corpo = {"questions": [{"question": texto, "options": [{"label": "Aprovar"}, {"label": "Recusar"}]}],
                 "answers": {texto: "Aprovar"}}
        rc, err = hook("registrar_aprovacao.py", {"tool_name": "AskUserQuestion", "tool_response": corpo}, self.p)
        self.assertEqual(rc, 0, err)

    def plano_aprovado(self):
        for pasta in ("prd", "design", "security"):
            self.doc(pasta)
        self.aprovar("prd")
        self.aprovar("design")

    def codigo(self, rel="src/carrinho.ts", texto="export const a = 1;\n"):
        (self.p / rel).parent.mkdir(parents=True, exist_ok=True)
        (self.p / rel).write_text(texto)

    def revisar(self, cargo, veredito="APROVADO", texto=None, ativo=False):
        hook("registrar_subagente.py", {"hook_event_name": "SubagentStart", "agent_type": cargo,
                                        "agent_id": f"{cargo}-{veredito}"}, self.p)
        rel = f"docs/reviews/{self.slug}-{TIPO[cargo]}.md"
        self.codigo(rel, "# relatório\n")
        rc, err = hook("registrar_subagente.py", {
            "hook_event_name": "SubagentStop", "agent_type": cargo, "agent_id": f"{cargo}-{veredito}",
            "last_assistant_message": texto if texto is not None else bloco(
                veredito, alto=1 if veredito == "REPROVADO" else 0, rel=rel),
            "stop_hook_active": ativo}, self.p)
        self.assertEqual(rc, 0, err)

    def delegar(self, tipo):
        rc, err = hook("controlar_delegacao.py", {"tool_name": "Agent", "session_id": "s1",
                                                  "tool_input": {"subagent_type": tipo, "prompt": "x"}}, self.p)
        self.assertEqual(rc, 0, err)

    def tech_writer(self):
        for evento in ("SubagentStart", "SubagentStop"):
            hook("registrar_subagente.py", {"hook_event_name": evento, "agent_type": "tech-writer", "agent_id": "t1"}, self.p)

    def etapa(self, esperado, cargos=None, checkpoint="qualquer", *args):
        p = self.proximo(*args)
        self.assertEqual(p["etapa"], esperado, p)
        if cargos is not None:
            self.assertEqual(p["cargos"], cargos, p)
        if checkpoint != "qualquer":
            self.assertEqual(p["checkpoint"], checkpoint, p)
        return p


class FeatureCompleta(Base):
    def test_sequencia_completa_por_evidencias(self):
        git(self.p, "checkout", "-q", "main")
        self.etapa("0-preparacao", [], None)
        git(self.p, "checkout", "-q", f"feat/{self.slug}")
        self.etapa("1-produto", ["product-manager"], None)
        self.doc("prd")
        self.etapa("2-design", ["architect", "security-architect"], "prd")       # PRD sem design: aprovar PRD antes
        self.doc("design")
        self.etapa("2-design", ["security-architect"], None)                      # metade feita: só o que falta
        self.doc("security")
        self.etapa("3-implementacao", DEVS, "design")
        self.aprovar("design")
        self.etapa("3-implementacao", DEVS, None)
        self.codigo()
        p = self.etapa("5-revisao", ["code-reviewer", "qa-engineer", "appsec-reviewer"], None)
        self.assertIn("etapa 4", p["instrucao"])                                 # verificação integrada antes
        for cargo in ("code-reviewer", "appsec-reviewer", "qa-engineer"):
            self.revisar(cargo)
        self.etapa("6-prontidao", ["sre-reviewer"], None)
        self.revisar("sre-reviewer")
        self.etapa("7-documentacao", ["tech-writer"], None)
        self.delegar("tech-writer")
        self.etapa("7-documentacao", ["tech-writer"], None)                       # pediu, ainda não terminou
        self.tech_writer()
        self.etapa("8-entrega", [], "commit")
        amb = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "EMPRESA_"))}
        checar = subprocess.run([sys.executable, str(FLUXO), "checar"], cwd=self.p, capture_output=True, text=True,
                                env={**amb, "CLAUDE_PROJECT_DIR": str(self.p)})
        self.assertEqual(checar.returncode, 0, checar.stdout)                     # entrega ⇔ portão aceitaria

    def test_mudanca_depois_da_revisao_pede_re_revisao(self):
        self.plano_aprovado()
        self.codigo()
        for cargo in ("code-reviewer", "appsec-reviewer", "qa-engineer", "sre-reviewer"):
            self.revisar(cargo)
        self.tech_writer()
        self.etapa("8-entrega")
        (self.p / "docs" / "api.md").write_text("doc não invalida revisão\n")
        self.etapa("8-entrega")
        self.codigo(texto="export const a = 2;\n")
        p = self.etapa("5-revisao", ["code-reviewer", "qa-engineer", "appsec-reviewer"], None)
        self.assertTrue(all("mudou" in x for x in p["pendencias"]), p)

    def test_reprovado_correcao_re_revisao_e_escalada(self):
        self.plano_aprovado()
        self.codigo()
        for cargo in ("appsec-reviewer", "qa-engineer"):
            self.revisar(cargo)
        self.revisar("code-reviewer", "REPROVADO")
        p = self.etapa("5-correcao", DEVS, None)
        self.assertIn("docs/reviews/carrinho-code.md", p["pendencias"][0])
        self.codigo(texto="export const a = 2;\n")                               # o dev corrigiu
        self.etapa("5-revisao", ["code-reviewer", "qa-engineer", "appsec-reviewer"])
        self.revisar("code-reviewer", "REPROVADO")
        self.etapa("5-correcao")
        self.revisar("code-reviewer", "REPROVADO")                              # 3ª reprovação: 2 rodadas gastas
        self.etapa("escalar", [], "escalar")

    def test_contrato_descumprido_e_violacao(self):
        self.plano_aprovado()
        self.codigo()
        self.revisar("code-reviewer", texto="aprovado, confia", ativo=True)     # 2ª tentativa sem bloco: registra
        p = self.proximo()
        self.assertIn("code-reviewer", p["cargos"])
        self.assertTrue(any("contrato" in x for x in p["pendencias"]), p)
        hook("registrar_subagente.py", {"hook_event_name": "SubagentStart", "agent_type": "qa-engineer",
                                        "agent_id": "q9"}, self.p)
        self.codigo(texto="export const a = 9; // QA mexeu no código\n")
        hook("registrar_subagente.py", {"hook_event_name": "SubagentStop", "agent_type": "qa-engineer",
                                        "agent_id": "q9", "last_assistant_message": bloco()}, self.p)
        self.etapa("violacao", [], "violacao")


class AprovacaoDoPRD(Base):
    """M3: o checkpoint do PRD não some porque já existe código; só a resposta do dono, registrada pelo hook, o tira."""

    def test_so_prd_pede_checkpoint(self):
        p = self.etapa("1-produto")
        self.doc("prd")
        p = self.etapa("2-design", ["architect", "security-architect"], "prd")
        self.assertEqual(p["pendencias"], [])

    def test_prd_mais_codigo_continua_pedindo_checkpoint_e_avisa(self):
        self.doc("prd")
        self.codigo("src/a.py", "x = 1\n")
        p = self.etapa("2-design", ["architect", "security-architect"], "prd")
        self.assertEqual(len(p["pendencias"]), 1, p)
        self.assertIn("viola o processo", p["pendencias"][0])
        self.assertIn("src/a.py", p["pendencias"][0])

    def test_codigo_com_metade_do_design_avisa_sem_novo_checkpoint(self):
        self.doc("prd")
        self.doc("design")
        self.codigo()
        p = self.etapa("2-design", ["security-architect"], None)                # PRD já passou pelo dono
        self.assertIn("viola o processo", p["pendencias"][0])


class Retomada(Base):
    """Interrupção no meio: uma sessão nova só tem as evidências, e proximo devolve exatamente o que falta."""

    def test_retoma_com_qa_faltando(self):
        self.plano_aprovado()
        self.codigo()
        self.revisar("code-reviewer")
        self.revisar("appsec-reviewer")
        # sessão interrompida aqui; outra sessão retoma
        p = self.etapa("5-revisao", ["qa-engineer"], None)
        self.assertEqual(p["pendencias"], ["qa-engineer: sem revisão registrada"])
        self.assertNotIn("etapa 4", p["instrucao"])                              # não refaz a verificação inicial
        self.assertEqual(self.proximo(), p)                                      # determinístico: mesma resposta

    def test_retoma_no_meio_do_design_sem_repetir_aprovacao(self):
        self.doc("prd")
        self.doc("security")
        self.etapa("2-design", ["architect"], None)


class Enxuto(Base):
    slug = "ajuste"

    def test_sequencia_enxuta(self):
        self.etapa("1-produto", [], None, "--enxuto")                            # o Tech Lead escreve o mini-PRD
        self.doc("prd")
        p = self.etapa("3-implementacao", DEVS, "prd", "--enxuto")               # aprovação única
        self.assertEqual(p["modo"], "enxuto")
        self.etapa("2-design", checkpoint="prd")                                 # sem a flag: completo (fail-safe)
        self.aprovar("enxuto")
        self.etapa("3-implementacao", DEVS, None)                                # aprovado como enxuto: lembra o modo
        self.codigo("src/botao.ts")
        self.etapa("5-revisao", ["code-reviewer", "qa-engineer"], None, "--enxuto")
        self.revisar("code-reviewer")
        self.etapa("5-revisao", ["qa-engineer"], None, "--enxuto")               # retomada no enxuto
        self.revisar("qa-engineer")
        self.etapa("8-entrega", [], "commit", "--enxuto")                        # sem SRE nem tech-writer

    def test_risco_alto_exige_appsec(self):
        self.doc("prd")
        self.aprovar("enxuto")
        self.codigo("src/auth/login.ts")
        p = self.etapa("5-revisao", ["code-reviewer", "qa-engineer", "appsec-reviewer"], None, "--enxuto")
        self.assertEqual(p["risco"], "ALTO")
        self.assertIn("BASELINE", p["instrucao"])
        self.revisar("code-reviewer")
        self.revisar("qa-engineer")
        self.etapa("5-revisao", ["appsec-reviewer"], None, "--enxuto")

    def test_design_existente_forca_modo_completo(self):
        self.doc("prd")
        self.doc("design")
        p = self.etapa("2-design", ["security-architect"], None, "--enxuto")
        self.assertEqual(p["modo"], "completo")


class Saida(Base):
    def test_json_e_texto(self):
        self.doc("prd")
        p = self.proximo()
        self.assertEqual(set(p), {"slug", "modo", "risco", "etapa", "cargos", "checkpoint", "instrucao", "pendencias"})
        self.assertEqual((p["slug"], p["modo"], p["risco"]), ("carrinho", "completo", "normal"))
        amb = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "EMPRESA_"))}
        rodar = lambda *a: subprocess.run([sys.executable, str(FLUXO), *a], cwd=self.p, capture_output=True,  # noqa: E731
                                          text=True, env={**amb, "CLAUDE_PROJECT_DIR": str(self.p)}).stdout
        texto = rodar("proximo")
        self.assertIn("próxima etapa: 2-design", texto)
        self.assertIn("🚦 checkpoint: aprovação do PRD", texto)
        self.assertIn("delegar: architect, security-architect", texto)
        self.assertIn("fase: 2-design", rodar("status"))                         # status usa a mesma regra
        self.assertFalse((self.p / ".claude" / "estado").exists())               # proximo não grava nada


if __name__ == "__main__":
    unittest.main()
