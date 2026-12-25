"""Aprovação do dono registrada pela plataforma: o hook lê a resposta da pergunta, não o que o agente diz dela."""
import json
import os
import subprocess
import sys
import unittest

from test_empresa import FLUXO, E, bash, git, hook
from test_portao_confiavel import Feature, ambiente, portao


def pergunta(resposta, texto="Aprova o PRD? [aprovar:prd:carrinho]", opcoes=("Aprovar", "Recusar"), **extra):
    p = {"question": texto, "header": "PRD", "multiSelect": False, "options": [{"label": o, "description": ""} for o in opcoes]}
    corpo = {"questions": [p], "answers": {texto: resposta}, "annotations": {}}
    return {"hook_event_name": "PostToolUse", "tool_name": "AskUserQuestion", "tool_input": corpo, "tool_response": corpo, **extra}


class Aprovacoes(Feature):
    def responder(self, *args, **kw):
        return hook("registrar_aprovacao.py", pergunta(*args, **kw), self.p)

    def situacao(self, etapa="prd"):
        return E.situacao_aprovacao(str(self.p), self.slug, etapa)

    def proximo(self, *args):
        r = subprocess.run([sys.executable, str(FLUXO), "proximo", "--json", *args], cwd=self.p, capture_output=True, text=True,
                           env=ambiente(self.p))
        return json.loads(r.stdout)

    # ------------------------------------------------------------- o que conta como aprovação
    def test_so_a_opcao_aprovar_aprova(self):
        for resposta, esperado in (("Recusar", "falta"), ("aprovo, mas troque o título", "falta"), ("", "falta"),
                                   ("Aprovar com ajustes", "falta"), ("Aprovar", "ok")):
            with self.subTest(resposta=resposta):
                self.assertEqual(self.responder(resposta)[0], 0)
                self.assertEqual(self.situacao(), esperado)

    def test_recusa_depois_de_aprovar_vale(self):
        self.responder("Aprovar")
        self.responder("Recusar")
        self.assertEqual(self.situacao(), "falta")

    def test_pergunta_sem_marca_ou_de_subagente_e_ignorada(self):
        self.responder("Aprovar", texto="Aprova o PRD?")
        self.responder("Aprovar", agent_type="backend-engineer")
        self.assertEqual(self.situacao(), "falta")
        self.assertFalse((self.p / ".claude" / "estado" / "aprovacoes.jsonl").exists())

    def test_opcao_aprovar_precisa_ter_sido_oferecida(self):
        self.responder("Aprovar", opcoes=("Sim", "Não"))      # texto livre digitado: a pergunta não era a combinada
        self.assertEqual(self.situacao(), "falta")

    def test_documento_editado_depois(self):
        self.responder("Aprovar")
        self.escrever(f"docs/prd/{self.slug}.md", "# PRD\nescopo novo\n")
        self.assertEqual(self.situacao(), "mudou")

    def test_documento_que_nao_existe_nao_pode_ser_aprovado(self):
        rc, err = self.responder("Aprovar", texto="Aprova? [aprovar:design:carrinho]")
        self.assertEqual(rc, 2)
        self.assertIn("docs/design/carrinho.md", err)
        self.assertEqual(self.situacao("design"), "falta")

    def test_a_resposta_vem_da_plataforma_e_nao_da_entrada(self):
        d = pergunta("Recusar")
        d["tool_input"] = pergunta("Aprovar")["tool_input"]
        hook("registrar_aprovacao.py", d, self.p)
        self.assertEqual(self.situacao(), "falta")

    def test_varias_perguntas_juntas(self):
        self.escrever(f"docs/design/{self.slug}.md", "# d\n")
        self.escrever(f"docs/security/{self.slug}.md", "# s\n")
        a, b = pergunta("Aprovar"), pergunta("Recusar", texto="E o design? [aprovar:design:carrinho]")
        for lado in ("tool_input", "tool_response"):
            a[lado]["questions"] += b[lado]["questions"]
            a[lado]["answers"].update(b[lado]["answers"])
        hook("registrar_aprovacao.py", a, self.p)
        self.assertEqual((self.situacao(), self.situacao("design")), ("ok", "falta"))

    # ------------------------------------------------------------- efeito no fluxo
    def test_proximo_so_libera_o_design_depois_da_aprovacao(self):
        (self.p / "src" / "a.ts").unlink()
        self.assertEqual(self.proximo()["checkpoint"], "prd")
        self.responder("Aprovar")
        p = self.proximo()
        self.assertEqual((p["etapa"], p["checkpoint"]), ("2-design", None))
        self.escrever(f"docs/prd/{self.slug}.md", "# outro escopo\n")
        p = self.proximo()
        self.assertEqual(p["checkpoint"], "prd")
        self.assertIn("mudou depois da aprovação", " ".join(p["pendencias"]))

    def test_codigo_sem_aprovacao_do_design_nao_passa_em_silencio(self):
        self.escrever(f"docs/design/{self.slug}.md", "# d\n")
        self.escrever(f"docs/security/{self.slug}.md", "# s\n")
        p = self.proximo()
        self.assertEqual((p["etapa"], p["checkpoint"]), ("5-revisao", "design"))
        self.assertIn("sem a aprovação registrada", " ".join(p["pendencias"]))
        self.responder("Aprovar", texto="Aprova? [aprovar:design:carrinho]")
        self.assertIsNone(self.proximo()["checkpoint"])
        # registrar um risco aceito no threat model é parte do processo: avisa, sem pedir tudo de novo
        self.escrever(f"docs/security/{self.slug}.md", "# s\n| risco aceito |\n")
        p = self.proximo()
        self.assertIsNone(p["checkpoint"])
        self.assertIn("mudou depois da aprovação", " ".join(p["pendencias"]))

    def test_modo_enxuto_fica_registrado(self):
        self.assertEqual(self.proximo()["modo"], "completo")
        self.responder("Aprovar", texto="Aprova o mini-PRD? [aprovar:enxuto:carrinho]")
        p = self.proximo()                                  # sessão nova, sem a flag
        self.assertEqual((p["modo"], p["etapa"], p["checkpoint"]), ("enxuto", "5-revisao", None))
        self.escrever(f"docs/design/{self.slug}.md", "# d\n")
        self.assertEqual(self.proximo()["modo"], "completo")

    def test_status_mostra_as_aprovacoes(self):
        r = lambda: subprocess.run([sys.executable, str(FLUXO), "status"], cwd=self.p, capture_output=True, text=True,
                                   env=ambiente(self.p)).stdout
        self.assertRegex(r(), r"· aprovação do PRD\s+sem registro")
        self.responder("Aprovar")
        self.assertRegex(r(), r"✓ aprovação do PRD")

    def test_dono_aprova_pelo_terminal_e_o_claude_nao(self):
        def rodar(**env):
            return subprocess.run([sys.executable, str(FLUXO), "aprovar", "prd"], cwd=self.p, capture_output=True, text=True,
                                  env=ambiente(self.p, **env))
        self.assertEqual(rodar(CLAUDECODE="1").returncode, 2)
        self.assertEqual(self.situacao(), "falta")
        self.assertEqual(hook("proteger_segredos.py", bash("python3 .claude/fluxo.py aprovar prd"), self.p)[0], 2)
        self.assertEqual(rodar().returncode, 0)
        self.assertEqual(self.situacao(), "ok")

    def test_portao_avisa_o_dono_e_nao_bloqueia(self):
        self.aprovar()                                      # revisões
        rc, out, err = portao(self.p, "git add . && git commit -m x")
        self.assertEqual(rc, 0, err)
        self.assertIn("para: PRD, commit", json.loads(out)["systemMessage"])
        self.responder("Aprovar")
        self.responder("Aprovar", texto="Posso commitar? [aprovar:commit:carrinho]")
        out = portao(self.p, "git add . && git commit -m x")[1]
        self.assertNotIn("aprovação sua registrada", json.loads(out)["systemMessage"] if out else "")

    def test_aprovacao_do_commit_vale_para_aquele_codigo(self):
        self.responder("Aprovar", texto="Posso commitar? [aprovar:commit:carrinho]")
        self.assertEqual(self.situacao("commit"), "ok")
        self.escrever("src/a.ts", "outro\n")
        self.assertEqual(self.situacao("commit"), "mudou")

    # ------------------------------------------------------------- instalação e skills
    def test_hook_ligado_no_settings(self):
        cfg = json.loads((FLUXO.parent / "settings.json").read_text())
        ligados = [h["command"] for g in cfg["hooks"]["PostToolUse"] if g["matcher"] == "AskUserQuestion" for h in g["hooks"]]
        self.assertTrue(any("registrar_aprovacao.py" in c for c in ligados))

    def test_skills_usam_a_marca_e_criam_branch_com_revisao(self):
        skills = FLUXO.parent.parent.parent / "global" / "skills"
        texto = lambda n: (skills / n / "SKILL.md").read_text()
        for marca in ("[aprovar:prd:<slug>]", "[aprovar:design:<slug>]", "[aprovar:enxuto:<slug>]", "[aprovar:commit:<slug>]"):
            self.assertIn(marca, texto("feature"))
        for n in ("investigar-bug", "corrigir-build"):
            self.assertIn("fix/<slug>", texto(n), n)
            self.assertIn("docs/prd/<slug>.md", texto(n), n)
            self.assertIn("[aprovar:enxuto:<slug>]", texto(n), n)
        self.assertIn("feat/mvp", texto("kickoff"))
        self.assertIn("[aprovar:prd:mvp]", texto("kickoff"))


if __name__ == "__main__":
    unittest.main()
