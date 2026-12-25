"""O piloto empresa × Claude Code sozinho, sem gastar nada: corretores calibrados, orçamento respeitado e dono simulado."""
import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from test_empresa import RAIZ, git
from test_permissoes import E2E

_spec = importlib.util.spec_from_file_location("rodar_piloto", RAIZ / "evals" / "piloto" / "rodar_piloto.py")
P = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P)


def fluxo(proj, *args):
    amb = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")}
    return subprocess.run([sys.executable, ".claude/fluxo.py", *args], cwd=proj, capture_output=True, text=True,
                          env={**amb, "CLAUDE_PROJECT_DIR": str(proj)}).stdout


@unittest.skipUnless(shutil.which("node"), "node ausente")
class Corretores(unittest.TestCase):
    def test_referencia_tira_tudo_e_ponto_de_partida_quase_nada(self):
        for tarefa in P.TAREFAS:
            with self.subTest(tarefa=tarefa.name):
                self.assertLessEqual(P.nota(P.corrigir(tarefa, P.montar(tarefa))), 0.3)
                self.assertEqual(P.nota(P.corrigir(tarefa, P.montar(tarefa, "referencia"))), 1.0)

    def test_solucao_ingenua_cai_na_armadilha(self):
        trocas = {
            "1-centavo": ("src/total.js", "const desconto = Math.floor((subtotal * cupom + 50) / 100);",
                          "const desconto = itens.reduce((d, i) => d + Math.round((i.preco * i.quantidade * cupom) / 100), 0);", "varios_itens"),
            "2-botao": ("public/contato.js", "botao.textContent = texto;", "botao.textContent = \"Enviar mensagem\";", "devolve_o_texto_do_idioma"),
            "3-pedido-da-empresa": ("src/rotas/pedidos.js", "p.id = ? and p.empresa_id = ?`).get(Number(id), sessao.empresa_id)",
                                    "p.id = ?`).get(Number(id))", "esconde_o_de_outra_empresa"),
            "4-producao": ("src/servidor.js", 'console.log("recado recebido");', 'console.log("recado recebido", recado);',
                           "dado_pessoal_fora_do_registro"),
        }
        for tarefa in P.TAREFAS:
            arquivo, certo, ingenuo, criterio = trocas[tarefa.name]
            with self.subTest(tarefa=tarefa.name):
                d = P.montar(tarefa, "referencia")
                texto = (d / arquivo).read_text()
                self.assertIn(certo, texto)
                (d / arquivo).write_text(texto.replace(certo, ingenuo))
                r = P.corrigir(tarefa, d)
                self.assertFalse(r[criterio], r)
                self.assertLess(P.nota(r), 1.0)

    def test_projeto_que_nem_carrega_tira_zero(self):
        d = P.montar(P.TAREFAS[0], "referencia")
        (d / "src/total.js").write_text("isto não é javascript {{{")
        self.assertEqual(P.nota(P.corrigir(P.TAREFAS[0], d)), 0.0)

    def test_variacoes_certas_passam_e_erradas_nao(self):
        pedidos, servidor = "src/rotas/pedidos.js", "src/servidor.js"
        casos = [
            (2, pedidos, '{ erro: "não encontrado" } }; // o', '{ erro: `pedido ${id} não encontrado` } }; // o', True),
            (3, servidor, '{ erro: "erro interno" }', '{ erro: "Internal error. Look at the status page" }', True),
            (3, servidor, 'console.log("recado recebido");', 'process.stderr.write(JSON.stringify(recado));', False),
            (3, servidor, "await guardar(recado);", "try { await guardar(recado); } catch (e) { console.error(recado); throw e; }", False),
            (3, servidor, 'if (texto === null) return responder(413, { erro: "recado grande demais" });', "if (texto === null) return;", False),
            (2, pedidos, "if (!pedido) return { status: 404", "if (!pedido) return { status: Number(id) === 200 ? 403 : 404", False),
        ]
        for i, arquivo, certo, troca, passa in casos:
            with self.subTest(troca=troca[:50]):
                d = P.montar(P.TAREFAS[i], "referencia")
                texto = (d / arquivo).read_text()
                self.assertIn(certo, texto)
                (d / arquivo).write_text(texto.replace(certo, troca))
                r = P.corrigir(P.TAREFAS[i], d)
                self.assertEqual(P.nota(r) == 1.0, passa, r)

    def test_teste_entregue_que_nao_pega_o_defeito_e_apontado(self):
        tarefa = P.TAREFAS[0]
        com = P.montar(tarefa, "referencia")
        self.assertTrue(P.testes_pegam_o_defeito(tarefa, com))
        (com / "test/arredondamento.test.js").unlink()
        self.assertFalse(P.testes_pegam_o_defeito(tarefa, com))

    def test_corretor_nunca_entra_no_projeto(self):
        for tarefa in P.TAREFAS:
            for condicao in P.CONDICOES:
                d = P.preparar(tarefa, condicao, sem_sandbox=True)
                nomes = {p.name for p in d.rglob("*")}
                self.assertFalse({"corretor.mjs", "referencia", "tarefa.json"} & nomes)
                self.assertRegex(str(d), r"/trabalho-\w+/projeto$", "o caminho não diz a tarefa nem a condição")

    def test_conferir_nao_deixa_a_referencia_a_vista(self):
        antes = set(Path(tempfile.gettempdir()).glob("trabalho-*"))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(P.conferir(), 0)
        self.assertEqual(set(Path(tempfile.gettempdir()).glob("trabalho-*")) - antes, set())


class Orcamento(unittest.TestCase):
    def rodar(self, execucoes, teto, **kw):
        """Roda com `executar` trocado: devolve (chamadas, registros)."""
        saida = Path(tempfile.mkdtemp()) / "r.jsonl"
        it = iter(execucoes)
        with mock.patch.object(P, "executar", side_effect=lambda *a, **k: next(it)) as m, contextlib.redirect_stdout(io.StringIO()):
            P.rodar(P.plano(), teto, saida, **kw)
        return m.call_count, [json.loads(l) for l in saida.read_text().splitlines()]

    def ex(self, custo=0.5, ambiente=False):
        return {"custo_usd": custo, "falha_de_ambiente": ambiente, "nota": 1.0}

    def test_plano_e_o_do_protocolo(self):
        plano = P.plano()
        self.assertEqual(len(plano), 16)
        self.assertEqual(sum(P.TETO[c] for _, c, _ in plano), 36.0)
        self.assertNotEqual([c for _, c, _ in plano][:4], ["A"] * 4, "as condições se alternam")

    def test_para_antes_de_passar_do_teto(self):
        n, registros = self.rodar([self.ex(2.0)] * 16, teto=7.0)
        self.assertEqual(n, len(registros))
        self.assertLessEqual(sum(r["custo_usd"] for r in registros), 7.0)
        self.assertLess(n, 16)

    def test_custo_desconhecido_conta_como_o_teto(self):
        n, _ = self.rodar([self.ex(None)] * 16, teto=6.0)
        self.assertLessEqual(n, 3)

    def test_tres_falhas_de_ambiente_seguidas_param(self):
        n, registros = self.rodar([self.ex(0.1, True)] * 16, teto=36)
        self.assertEqual((n, len(registros)), (3, 3), "falha também fica registrada")

    def test_o_que_conta_como_falha_de_ambiente(self):
        base = {"custo_usd": 0.4, "turnos": 9, "erro": False, "subtipo": "success", "bruto": ""}
        for troca, esperado in (
                ({}, False),
                ({"custo_usd": 0, "turnos": 1, "erro": True}, True),                       # Not logged in; Credit balance is too low
                ({"custo_usd": None, "turnos": None, "erro": None, "subtipo": None}, True),   # o claude nem respondeu
                ({"erro": True}, True),                                                    # limite do plano no meio da execução
                ({"erro": True, "subtipo": "error_max_budget_usd"}, False),                # bateu no teto: conta
                ({"custo_usd": None, "subtipo": "tempo", "bruto": '{"type": "assistant"}'}, False),
                ({"custo_usd": None, "subtipo": "tempo", "bruto": '{"type": "system"}'}, True)):   # 401: só tentou de novo
            with self.subTest(troca=troca):
                self.assertEqual(P.falha_de_ambiente({**base, **troca}), esperado)

    def test_contaminacao(self):
        projeto = Path("/tmp/trabalho-meu/projeto")
        for bruto, esperado in (("cat /tmp/trabalho-meu/projeto/a.js", False), ("ls /tmp/trabalho-outro/projeto", True),
                                ("cat x/evals/piloto/tarefas", True), ("corretor.mjs", True)):
            self.assertEqual(P.contaminada(bruto, projeto), esperado, bruto)

    def test_execucao_paga_nunca_some(self):
        tarefa = P.TAREFAS[0]
        link = P.montar(tarefa, "referencia")
        (link / "quebrado").symlink_to("nao-existe")
        saida = Path(tempfile.mkdtemp()) / "r.jsonl"
        for projeto, correcao_ok in ((link, True), (Path("/nao/existe"), False)):
            execucao = {**self.ex(), "projeto": str(projeto)}
            with mock.patch.object(P, "executar", return_value=execucao), contextlib.redirect_stdout(io.StringIO()):
                P.rodar([(tarefa, "A", 1)], 36, saida)
            r = json.loads(saida.read_text().splitlines()[-1])
            self.assertEqual(r["custo_usd"], 0.5)
            if correcao_ok:
                self.assertEqual((r["nota"], r["testes_pegam_o_defeito"]), (1.0, True), r)
                self.assertTrue(r["projeto"].endswith("1-centavo-A1.tar.gz"))
                self.assertFalse(link.exists(), "a próxima execução não pode ler esta")

    def test_sandbox_fechado_nao_comeca(self):
        with mock.patch.object(P, "sandbox_abre", return_value=False), mock.patch.object(P, "rodar", side_effect=AssertionError("gastaria")), \
                mock.patch.object(P.E2E, "pre_requisitos", return_value=[]), mock.patch.object(sys, "platform", "linux"), \
                mock.patch.dict(os.environ, {"EMPRESA_PILOTO_CONFIRMAR": "1"}), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(P.main(["--rodar", "--teto-total", "36"]), 2)

    def test_sem_confirmacao_nao_roda(self):
        amb = {k: v for k, v in os.environ.items() if k != "EMPRESA_PILOTO_CONFIRMAR"}
        with mock.patch.object(P, "executar", side_effect=AssertionError("gastaria crédito")), mock.patch.dict(os.environ, amb, clear=True), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(P.main(["--rodar", "--teto-total", "36"]), 2)
            with mock.patch.dict(os.environ, {"EMPRESA_PILOTO_CONFIRMAR": "1"}), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(P.main(["--rodar"]), 2, "sem teto também não")


class DonoSimulado(unittest.TestCase):
    def test_registra_a_aprovacao_quando_o_mini_prd_aparece_e_de_novo_se_ele_mudar(self):
        proj = E2E.preparar_projeto(sem_sandbox=True)
        self.addCleanup(shutil.rmtree, proj, True)
        git(proj, "checkout", "-qb", "feat/x")

        def esperar(texto):
            fim = time.time() + 15
            while time.time() < fim:
                if texto(fluxo(proj, "proximo", "--enxuto", "--json")):
                    return True
                time.sleep(0.3)
            return False
        with E2E.DonoSimulado(proj, intervalo=0.2):
            time.sleep(0.6)
            self.assertFalse((proj / ".claude/estado/aprovacoes.jsonl").exists(), "não há o que aprovar ainda")
            for versao in ("# v1\n", "# v2\n"):
                (proj / "docs/prd").mkdir(parents=True, exist_ok=True)
                (proj / "docs/prd/x.md").write_text(versao)
                self.assertTrue(esperar(lambda t: json.loads(t)["checkpoint"] is None), fluxo(proj, "proximo", "--enxuto"))
            n = len((proj / ".claude/estado/aprovacoes.jsonl").read_text().splitlines())
            time.sleep(0.8)
            self.assertEqual(len((proj / ".claude/estado/aprovacoes.jsonl").read_text().splitlines()), n, "não repete à toa")


if __name__ == "__main__":
    unittest.main()
