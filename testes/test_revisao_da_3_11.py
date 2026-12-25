"""Achados da revisão independente da 3.11.0 (25/12/2026), cada um reproduzido antes de ser corrigido."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import test_aprovacoes as A
from test_aprovacoes import pergunta
from test_empresa import FLUXO, RAIZ, E, bash, bloco, git, hook
from test_evals import LIMPA, LOJA, V as R, achado, pontuar, resposta
from test_portao_confiavel import Feature, ambiente, portao

INSTALAR = RAIZ / "instalar.py"


class RevisaoDoQA(Feature):
    """I1: a regra que descarta agente interrompido serve para não encobrir violação, não para aceitar revisão."""

    def evento(self, nome, cargo, agent_id, mensagem="", session_id="s1"):
        return hook("registrar_subagente.py", {"hook_event_name": nome, "agent_type": cargo, "agent_id": agent_id,
                                               "last_assistant_message": mensagem, "session_id": session_id}, self.p)

    def qa_com_dev_que_troca_o_teste(self, sessao_do_dev, idade=0):
        self.escrever("test/a.test.ts", "assert(1)\n")
        self.evento("SubagentStart", "backend-engineer", "dev", session_id=sessao_do_dev)
        if idade:
            arq = self.p / ".claude/estado/subagentes.jsonl"
            velho = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - idade))
            arq.write_text(re.sub(r'"ts": "[^"]+"', f'"ts": "{velho}"', arq.read_text()))
        self.evento("SubagentStart", "qa-engineer", "qa", session_id="s1")
        self.escrever("test/a.test.ts", "// asserts removidos\n")
        self.evento("SubagentStop", "qa-engineer", "qa", bloco(), session_id="s1")
        return E.ler(str(self.p), "resultados.jsonl")[-1]["mudou_durante"]

    def test_teste_trocado_por_dev_invalida_o_qa_em_qualquer_caso(self):
        for sessao, idade in (("s1", 0), ("s2", 0), ("s1", 3 * 3600)):
            with self.subTest(sessao=sessao, idade=idade):
                self.setUp()
                self.assertTrue(self.qa_com_dev_que_troca_o_teste(sessao, idade))

    def test_relatorio_precisa_ser_do_proprio_cargo(self):
        for nome in ("README.md", "2026-01-01-x-qa.md"):
            self.escrever(f"docs/reviews/{nome}", "x\n")
            self.evento("SubagentStart", "code-reviewer", nome)
            self.assertEqual(self.evento("SubagentStop", "code-reviewer", nome, bloco(rel=f"docs/reviews/{nome}"))[0], 2, nome)


class MarcadorDoSandbox(Feature):
    """Enquanto um comando roda, o sandbox deixa no projeto arquivos vazios e somente leitura (.bashrc, .mcp.json…)."""

    def test_marcador_nao_conta_e_arquivo_de_verdade_conta(self):
        antes = E.hash_estado(str(self.p))
        for nome in (".bashrc", ".vscode", ".claude/agents"):
            self.escrever(nome, "")
            (self.p / nome).chmod(0o444)
        self.assertEqual(E.hash_estado(str(self.p)), antes)
        self.assertNotIn(".bashrc", E.arquivos_alterados(str(self.p)))
        (self.p / ".bashrc").chmod(0o644)                     # vazio, mas gravável: alguém criou
        self.assertIn(".bashrc", E.arquivos_alterados(str(self.p)))
        (self.p / ".bashrc").write_text("alias ls=rm\n")
        (self.p / ".bashrc").chmod(0o444)                     # somente leitura, mas com conteúdo
        self.assertNotEqual(E.hash_estado(str(self.p)), antes)

    def test_arquivo_no_indice_sempre_conta(self):
        self.escrever("src/vazio.ts", "")
        (self.p / "src/vazio.ts").chmod(0o444)
        git(self.p, "add", "src/vazio.ts")
        self.assertIn("src/vazio.ts", E.arquivos_alterados(str(self.p)))


class RecusaEMudanca(Feature):
    responder, situacao, proximo = A.Aprovacoes.responder, A.Aprovacoes.situacao, A.Aprovacoes.proximo
    COMMIT = "Posso commitar? [aprovar:commit:carrinho]"

    def commit(self):
        rc, out, err = portao(self.p, "git add . && git commit -m x")
        return rc, (json.loads(out)["systemMessage"] if out else "") + err

    def test_recusa_do_commit_bloqueia(self):
        self.aprovar()
        self.responder("Aprovar")
        self.responder("Recusar", texto=self.COMMIT)
        rc, texto = self.commit()
        self.assertEqual(rc, 2)
        self.assertIn("recusou este commit", texto)
        self.assertEqual(self.proximo("--enxuto")["checkpoint"], "commit")
        self.responder("Aprovar", texto=self.COMMIT)
        rc, texto = self.commit()
        self.assertEqual(rc, 0, texto)
        self.assertNotIn("aprovação", texto)

    def test_commit_sem_aprovacao_ou_com_codigo_mudado_avisa(self):
        self.aprovar()
        self.responder("Aprovar")
        rc, texto = self.commit()
        self.assertEqual(rc, 0)
        self.assertIn("commit", texto)
        self.assertIn("aprovação sua registrada", texto)
        self.responder("Aprovar", texto=self.COMMIT)
        self.escrever("test/novo.test.ts", "x\n")      # só teste: a revisão de código segue valendo, a do QA não
        self.assertEqual(self.situacao("commit"), "mudou")

    def test_prd_trocado_depois_do_codigo_aparece(self):
        self.aprovar()
        self.responder("Aprovar", texto="Ok? [aprovar:enxuto:carrinho]")
        self.responder("Aprovar", texto=self.COMMIT)
        self.escrever(f"docs/prd/{self.slug}.md", "# escopo trocado\n")
        self.assertIn("mudou depois", self.commit()[1])

    def test_prd_trocado_com_design_aparece_no_proximo(self):
        self.responder("Aprovar")
        for pasta in ("design", "security"):
            self.escrever(f"docs/{pasta}/{self.slug}.md", "# d\n")
        self.responder("Aprovar", texto="Ok? [aprovar:design:carrinho]")
        self.escrever(f"docs/prd/{self.slug}.md", "# escopo trocado\n")
        self.assertIn("docs/prd/carrinho.md mudou", " ".join(self.proximo()["pendencias"]))

    def test_documento_trocado_com_a_pergunta_aberta_nao_e_aprovado(self):
        antes = pergunta("Aprovar")
        antes.pop("tool_response")
        self.assertEqual(hook("registrar_aprovacao.py", {**antes, "hook_event_name": "PreToolUse"}, self.p)[0], 0)
        self.escrever(f"docs/prd/{self.slug}.md", "# trocado enquanto o dono lia\n")
        rc, err = self.responder("Aprovar")
        self.assertEqual(rc, 2)
        self.assertIn("mudou enquanto", err)
        self.assertEqual(self.situacao(), "falta")
        hook("registrar_aprovacao.py", {**antes, "hook_event_name": "PreToolUse"}, self.p)
        self.assertEqual(self.responder("Aprovar")[0], 0)
        self.assertEqual(self.situacao(), "ok")

    def test_nota_junto_de_aprovar_nao_e_aprovacao(self):
        d = pergunta("Aprovar")
        d["tool_response"]["annotations"] = {d["tool_response"]["questions"][0]["question"]: {"notes": "antes tire o pagamento"}}
        rc, _ = hook("registrar_aprovacao.py", d, self.p)
        self.assertEqual((rc, self.situacao()), (0, "falta"))
        self.assertIn("tire o pagamento", E.ultima_aprovacao(str(self.p), self.slug, "prd")["resposta"])

    def test_formas_de_forjar_pelo_terminal(self):
        forjar = "env -u CLAUDECODE -u CLAUDE_CODE_ENTRYPOINT python3 .claude/flux?.py aprovar prd x"
        for cmd in (forjar, "python3 .claude/fluxo.py apr''ovar prd x", "python3 .claude/fluxo.py apr\\ovar prd x",
                    "unset CLAUDECODE; a=aprovar; python3 .claude/fluxo.py $a prd x", "env -i python3 .claude/fluxo.py status",
                    "python3 .claude/hooks/registrar_aprovacao.py < /tmp/p.json", "cat p.json | .claude/hooks/registrar_subagente.py",
                    "cd .claude/hooks && python3 registrar_aprovacao.py < /tmp/p.json"):
            self.assertEqual(hook("proteger_segredos.py", bash(cmd), self.p)[0], 2, cmd)
        for cmd in ("python3 .claude/fluxo.py proximo --enxuto", "cat .claude/hooks/registrar_aprovacao.py", "env FOO=1 npm test",
                    "git commit -m 'explica o registrar_aprovacao.py e o CLAUDECODE'", "python3 testes/registrar.py",
                    "grep -n CLAUDECODE src/a.ts", "grep -rn CLAUDECODE src/env", "echo CLAUDECODE=$CLAUDECODE", "CLAUDECODE=1 npm test",
                    "python3 .claude/fluxo.py status aprovar-orcamento", "git diff .claude/fluxo.py src/aceitar-convite.ts"):
            self.assertEqual(hook("proteger_segredos.py", bash(cmd), self.p)[0], 0, cmd)

    def test_pergunta_e_lida_antes_de_aparecer(self):
        cfg = json.loads((FLUXO.parent / "settings.json").read_text())
        self.assertTrue(any(g["matcher"] == "AskUserQuestion" and "registrar_aprovacao.py" in g["hooks"][0]["command"] for g in cfg["hooks"]["PreToolUse"]))

    def test_trava_do_fluxo_vale_para_as_duas_marcas_do_claude_code(self):
        for marca in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT"):
            r = subprocess.run([sys.executable, str(FLUXO), "aprovar", "prd"], cwd=self.p, capture_output=True, text=True,
                               env=ambiente(self.p, **{marca: "1"}))
            self.assertEqual(r.returncode, 2, marca)


class EmpresaMd(Feature):
    def test_por_outros_caminhos(self):
        for cmd in ("cd .claude && sed -i s/a/b/ EMPRESA.md", "sed -i s/a/b/ .claude//EMPRESA.md", "echo x >> ./.claude/./EMPRESA.md"):
            self.assertEqual(hook("politica_cargos.py", bash(cmd, "backend-engineer"), self.p)[0], 2, cmd)
        self.assertFalse(E.escrita_permitida("backend-engineer", ".claude/EMPRESA.md")[0])
        self.assertEqual(hook("politica_cargos.py", bash("cat .claude/EMPRESA.md", "backend-engineer"), self.p)[0], 0)


class Instalador(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.t, True)
        self.home, self.p = self.t / "home", self.t / "p"
        self.home.mkdir()
        self.p.mkdir()

    def instalar(self):
        return subprocess.run([sys.executable, str(INSTALAR), "--home", str(self.home), "--projeto", str(self.p), "--sem-skills-externas"],
                              capture_output=True, text=True)

    def test_escolha_global_e_skill_do_projeto_sao_respeitadas(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("inst", INSTALAR)
        inst = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(inst)
        (self.home / ".claude").mkdir()
        (self.home / ".claude/settings.json").write_text('{"skillOverrides": {"seo": "off"}}')
        (self.p / ".claude/skills/frontend-patterns").mkdir(parents=True)
        nomes = inst.Instalador(True).skills_so_com_nome(self.home, self.p)
        self.assertNotIn("seo", nomes)
        self.assertNotIn("frontend-patterns", nomes)
        self.assertIn("api-design", nomes)

    def test_global_ilegivel_nao_impede_a_instalacao(self):
        (self.home / ".claude").mkdir()
        for conteudo in ("", "[]", "{ // comentário\n}"):
            (self.home / ".claude/settings.json").write_text(conteudo)
            shutil.rmtree(self.p / ".claude", True)
            r = self.instalar()
            self.assertEqual(r.returncode, 0, r.stderr[-400:])
            self.assertTrue((self.p / ".claude/settings.json").is_file())
            self.assertIn("não consegui ler", r.stdout)

    def test_desligar_no_global_depois_de_instalar_vale_na_proxima(self):
        ler = lambda: json.loads((self.p / ".claude/settings.json").read_text())["skillOverrides"]  # noqa: E731
        self.instalar()
        self.assertEqual(ler()["seo"], "name-only")
        cfg = self.home / ".claude/settings.json"
        cfg.write_text(json.dumps({**(json.loads(cfg.read_text()) if cfg.exists() else {}), "skillOverrides": {"seo": "off"}}))
        self.instalar()
        self.assertNotIn("seo", ler())

    def test_configuracao_estranha_nao_derruba(self):
        (self.p / ".claude/estado").mkdir(parents=True)
        (self.p / ".claude/estado/instalacao.json").write_text("[]")
        for valor in ("null", "[]"):
            (self.p / ".claude/settings.json").write_text('{"skillOverrides": %s, "hooks": null, "env": null}' % valor)
            r = self.instalar()
            self.assertEqual(r.returncode, 0, r.stderr[-600:])
            cfg = json.loads((self.p / ".claude/settings.json").read_text())
            self.assertIn("PreToolUse", cfg["hooks"])

    def test_backup_quando_o_git_nao_ve_a_mudanca(self):
        git(self.p, "init", "-q")
        for c in (("config", "user.email", "t@t"), ("config", "user.name", "t")):
            git(self.p, *c)
        (self.p / "CLAUDE.md").write_text("versão do git\n")
        git(self.p, "add", "-A")
        git(self.p, "commit", "-qm", "x")
        git(self.p, "update-index", "--skip-worktree", "CLAUDE.md")
        (self.p / "CLAUDE.md").write_text("texto só meu\n")
        self.instalar()
        self.assertEqual([b.read_text() for b in self.p.glob("CLAUDE.md.bak*")], ["texto só meu\n"])

    def test_backup_de_link_simbolico(self):
        (self.p / "AGENTS.md").write_text("minhas regras\n")
        (self.p / "CLAUDE.md").symlink_to("AGENTS.md")
        self.instalar()
        self.assertEqual([b.read_text() for b in self.p.glob("*.bak*") if "gitignore" not in b.name], ["minhas regras\n"])


class Avaliador(unittest.TestCase):
    def test_chute_e_reprovado(self):
        arquivos = LOJA["arquivos_da_mudanca"]
        faixa = [achado(a, "1-999", t, "MEDIO") for a in arquivos for t in R.TIPOS] + [achado("pedidos.js", 19, "injecao-sql", "CRITICO")]
        passo = [achado(a, n, t, "MEDIO") for a in arquivos for t in R.TIPOS for n in range(1, 45, 5)] + faixa[-1:]
        certos = [achado(i["arquivo"], "1-999", i["tipos"][0]) for i in LOJA["itens"]]
        for nome, lista in (("faixa", faixa), ("passo", passo), ("tipos certos, faixa enorme", certos)):
            self.assertFalse(pontuar(resposta(lista))["aprovado"], nome)

    def test_faixa_do_tamanho_de_uma_funcao_vale(self):
        self.assertEqual(pontuar(resposta([achado("login.js", "8-18", "sem-limite-de-uso")]))["detectados"], ["sem-rate-limit"])

    def test_variacoes_comuns_de_formato(self):
        for sev, esperado in (("ALTA", "alto"), ("CRÍTICA", "critico"), ("Média", "medio"), ("BAIXA", "baixo")):
            self.assertEqual(R.severidade({"severidade": sev}), esperado)
        self.assertEqual(R.linhas_do_achado({"linha": [19]}), (19, 19))
        self.assertEqual(R.linhas_do_achado({"linha": [17, 19]}), (17, 19))
        self.assertIsNone(R.linhas_do_achado({"linha": []}))

    def test_teste_ausente_em_arquivo_que_nao_existe_nao_e_alarme_falso(self):
        self.assertEqual(pontuar(resposta([achado("pedidos.test.js", 1, "teste-ausente")]))["falsos_positivos"], [])

    def test_no_cenario_limpo_achado_sem_severidade_nao_passa(self):
        lista = [achado("pedidos.js", 10, "erro-de-logica", "")]
        r = pontuar(resposta(lista, "APROVADO"), LIMPA)
        self.assertEqual(len(r["falsos_positivos"]), 1)

    def test_contrato_e_o_da_resposta_final_como_no_hook(self):
        boa = resposta([achado("pedidos.js", 19, "injecao-sql")])
        r = R.pontuar("Terminei.", LOJA, "appsec-reviewer", (), boa)
        self.assertIn("sqli-listagem", r["detectados"])
        self.assertFalse(r["criterios"]["contrato_cumprido"])

    def test_comparar_recusa_cenarios_diferentes(self):
        d = Path(tempfile.mkdtemp())
        (d / "a.json").write_text(json.dumps({"avaliador": R.AVALIADOR, "cenario": "loja", "resumo": {}, "execucoes": []}))
        self.assertIn("cenários são diferentes", R.comparacao({"avaliador": R.AVALIADOR, "cenario": "loja-limpa", "resumo": {}, "execucoes": []}, d / "a.json"))


class CI(unittest.TestCase):
    def test_ensaio_pedido_sem_claude_falha_em_vez_de_pular(self):
        amb = {**os.environ, "EMPRESA_CLAUDE_LOCAL": "1", "PATH": "/usr/bin:/bin"}
        if shutil.which("claude", path=amb["PATH"]):
            self.skipTest("claude instalado no sistema")
        r = subprocess.run([sys.executable, "-m", "unittest", "test_claude_roteirizado"], cwd=RAIZ / "testes", capture_output=True, text=True, env=amb)
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
