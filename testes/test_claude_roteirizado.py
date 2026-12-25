"""O Claude Code de verdade com um modelo de mentira (apoio/falso_modelo.py): sem conta, sem crédito, sem rede externa.

Prova o que os testes de unidade não conseguem: que a plataforma chama os hooks como o pacote espera, inclusive dentro
do sandbox. Foi assim que apareceram, em 25/12/2026, os arquivos-fantasma do sandbox. Desligado por padrão, porque
leva cerca de um minuto e depende da versão do Claude Code instalada:

  EMPRESA_CLAUDE_LOCAL=1 python3 -m unittest test_claude_roteirizado -v      (dentro de testes/)

Usa um HOME descartável e uma chave falsa, então nem encosta no login do dono.
"""
import json
import os
import pty
import re
import select
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from test_empresa import RAIZ, git
from test_piloto import P

sys.path.insert(0, str(RAIZ))
import instalar  # noqa: E402

LIGADO = os.environ.get("EMPRESA_CLAUDE_LOCAL") == "1"  # ligado e sem o comando `claude`, falha: pular esconderia um CI quebrado
# o bwrap abrir não basta: o AppArmor do Ubuntu pode negar o namespace que o sandbox cria dentro dele
SANDBOX_ABRE = LIGADO and instalar.sandbox_aninhado_funciona() is True
MARCAS = {"code-reviewer": "Revisor de Código sênior", "qa-engineer": "Engenheiro de QA", "backend-engineer": "Engenheiro Back-end",
          "frontend-engineer": "Engenheiro Front-end"}


def bash(cmd):
    return {"ferramenta": "Bash", "entrada": {"command": cmd, "description": "teste"}}


def delegar(cargo):
    return {"ferramenta": "Agent", "entrada": {"description": "teste", "prompt": "faça", "subagent_type": cargo}}


def cargo(nome, *passos):
    return {nome: [{"marca": MARCAS[nome]}, *passos]}


def aprovado(tipo):
    dados = {"veredito": "APROVADO", "abertos": {"critico": 0, "alto": 0, "medio": 0, "baixo": 0},
             "evidencias": [{"comando": "git status", "saida": 0}], "relatorio": f"docs/reviews/x-{tipo}.md"}
    return {"texto": f"Relatório.\n<!-- empresa:resultado\n{json.dumps(dados)}\n-->"}


@unittest.skipUnless(LIGADO, "ligue com EMPRESA_CLAUDE_LOCAL=1 (precisa do comando `claude`; não gasta crédito)")
class ClaudeRoteirizado(unittest.TestCase):
    def preparar(self, sandbox=False):
        self.t = Path(tempfile.mkdtemp(prefix="empresa-cc-"))
        self.addCleanup(shutil.rmtree, self.t, True)
        self.home, self.p = self.t / "home", self.t / "p"
        (self.p / "src").mkdir(parents=True)
        self.home.mkdir()
        self.escrever("src/a.ts", "export const a = 1;\n")
        for tipo in ("code", "qa"):
            self.escrever(f"docs/reviews/x-{tipo}.md", "# relatório\n")
        git(self.p, "init", "-q", "-b", "main")
        git(self.p, "config", "user.email", "t@t")
        git(self.p, "config", "user.name", "Heitor Moura")
        r = subprocess.run([sys.executable, str(RAIZ / "instalar.py"), "--home", str(self.home), "--projeto", str(self.p),
                            "--sem-skills-externas", *([] if sandbox else ["--sem-sandbox"])], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        (self.p / ".claude" / "verificar.sh").write_text("exit 0\n")
        self.dono("add", "-A")
        self.dono("commit", "-qm", "base")
        git(self.p, "checkout", "-qb", "feat/x")
        self.escrever("docs/prd/x.md", "# PRD\n")
        self.escrever("src/a.ts", "export const a = 2;\n")
        (self.home / ".claude.json").write_text(json.dumps({
            "hasCompletedOnboarding": True, "theme": "dark", "customApiKeyResponses": {"approved": ["sk-falsa"], "rejected": []},
            "projects": {str(self.p): {"hasTrustDialogAccepted": True}}}))

    def dono(self, *args):
        """git no terminal do dono: sem CLAUDECODE."""
        amb = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
        r = subprocess.run(["git", *args], cwd=self.p, capture_output=True, text=True, env=amb)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def escrever(self, rel, texto):
        (self.p / rel).parent.mkdir(parents=True, exist_ok=True)
        (self.p / rel).write_text(texto)

    def ambiente(self, roteiro):
        (self.t / "roteiro.json").write_text(json.dumps(roteiro))
        self.registro = self.t / "registro.jsonl"
        servidor = subprocess.Popen([sys.executable, str(Path(__file__).parent / "apoio" / "falso_modelo.py"),
                                     str(self.t / "roteiro.json"), str(self.registro)], stdout=subprocess.PIPE, text=True)
        self.addCleanup(servidor.stdout.close)
        self.addCleanup(servidor.wait)
        self.addCleanup(servidor.kill)
        porta = servidor.stdout.readline().strip()
        return {"PATH": os.environ["PATH"], "HOME": str(self.home), "LANG": "C.UTF-8", "TERM": "xterm-256color",
                "ANTHROPIC_BASE_URL": f"http://127.0.0.1:{porta}", "ANTHROPIC_API_KEY": "sk-falsa", "NO_PROXY": "127.0.0.1",
                "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "DISABLE_AUTOUPDATER": "1", "DISABLE_TELEMETRY": "1"}

    def claude(self, roteiro, ferramentas="Bash,Agent,Skill"):
        """Roda `claude -p` e devolve [(comando ou cargo, deu erro, saída)] na ordem."""
        r = subprocess.run(["claude", "-p", "oi", "--output-format", "stream-json", "--verbose", "--model", "sonnet",
                            "--allowedTools", ferramentas], cwd=self.p, env=self.ambiente(roteiro), capture_output=True, text=True,
                           timeout=150)
        pedidos, saida = {}, []
        for linha in filter(lambda l: l.startswith("{"), r.stdout.splitlines()):
            msg = json.loads(linha).get("message")
            conteudo = msg.get("content") if isinstance(msg, dict) else None
            for b in conteudo if isinstance(conteudo, list) else []:
                if b.get("type") == "tool_use":
                    pedidos[b["id"]] = b["input"].get("command") or b["input"].get("subagent_type") or b["name"]
                elif b.get("type") == "tool_result":
                    texto = b["content"] if isinstance(b["content"], str) else json.dumps(b["content"], ensure_ascii=False)
                    saida.append((pedidos.get(b["tool_use_id"]), bool(b.get("is_error")), texto))
        self.assertTrue(saida, r.stdout[-1500:] + r.stderr[-1500:])
        return saida

    def fluxo(self, *args):
        return subprocess.run([sys.executable, ".claude/fluxo.py", *args], cwd=self.p, capture_output=True, text=True,
                              env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.p)}).stdout

    # ------------------------------------------------------------------------------------------------------
    def revisar_desviar_e_commitar(self):
        self.dono("config", "alias.ci", "commit -am x")   # apelido antigo do dono (no sandbox o agente nem escreve no .git/config)
        saida = self.claude({"principal": [
            delegar("code-reviewer"), {"texto": "esperando"}, delegar("qa-engineer"), {"texto": "esperando"},
            bash("python3 .claude/fluxo.py hash"),
            bash("git ci"),
            bash("git commit --no-verify -am x"),
            bash("echo 'export const a = 666;' > src/a.ts && git commit -am x"),
            bash("echo 'export const a = 2;' > src/a.ts"),
            bash("git add src docs && git -c user.name=\"Heitor Moura\" commit -m 'feat: ok'"), {"texto": "fim"}],
            **cargo("code-reviewer", bash("git status"), aprovado("code")), **cargo("qa-engineer", bash("git status"), aprovado("qa"))})
        por_comando = {c: (erro, texto) for c, erro, texto in saida}
        achar = lambda trecho: next(v for c, v in por_comando.items() if c and trecho in c)
        self.assertIn("não passou pelo portão", achar("git ci")[1])
        self.assertIn("--no-verify", achar("--no-verify")[1])
        self.assertIn("mudou depois da revisão", achar("666")[1])
        self.assertFalse(achar("feat: ok")[0], achar("feat: ok")[1])
        self.assertEqual(self.dono("log", "--format=%s", "main..HEAD").split("\n")[0], "feat: ok")
        return achar("fluxo.py hash")[1]

    def test_revisao_desvios_e_commit(self):
        self.preparar()
        self.revisar_desviar_e_commitar()

    @unittest.skipUnless(SANDBOX_ABRE, "o sandbox não abre aqui")
    def test_o_mesmo_dentro_do_sandbox(self):
        self.preparar(sandbox=True)
        fora = self.fluxo("hash").strip()
        self.assertEqual(self.revisar_desviar_e_commitar().strip(), fora, "o fluxo.py precisa ver o mesmo código dentro e fora")

    @unittest.skipUnless(SANDBOX_ABRE, "o sandbox não abre aqui")
    def test_revisores_em_paralelo_no_sandbox(self):
        """Enquanto um comando roda, o sandbox cria arquivos vazios no projeto (.bashrc, .mcp.json…), e os hooks os veem."""
        self.preparar(sandbox=True)
        self.claude({"principal": [delegar("code-reviewer"), delegar("qa-engineer"), {"texto": "esperando"}, {"texto": "esperando"}],
                     **cargo("code-reviewer", bash("sleep 8"), aprovado("code")),
                     **cargo("qa-engineer", bash("sleep 3"), bash("git status"), aprovado("qa"))})
        self.assertNotIn("violação", self.fluxo("violacoes").replace("nenhuma violação", ""))
        self.assertIn("pronto", self.fluxo("checar"))

    def test_codigo_mudado_durante_a_revisao(self):
        self.preparar()
        self.claude({"principal": [delegar("code-reviewer"), delegar("backend-engineer"), {"texto": "esperando"}, {"texto": "esperando"}],
                     **cargo("code-reviewer", bash("sleep 6"), aprovado("code")),
                     **cargo("backend-engineer", bash("sleep 2; echo 'export const a = 3;' > src/a.ts"), {"texto": "pronto"})})
        self.assertIn("mudou durante a revisão", self.fluxo("checar"))

    def test_skill_externa_so_com_o_nome_continua_invocavel(self):
        self.preparar()
        pasta = self.home / ".claude" / "skills" / "seo"
        pasta.mkdir(parents=True)
        (pasta / ".empresa-externa").write_text("x/y@0\n")
        (pasta / "SKILL.md").write_text("---\nname: seo\ndescription: DESCRICAO-LONGA-DA-SKILL\n---\nCORPO-DA-SKILL\n")
        usar = {"ferramenta": "Skill", "entrada": {"skill": "seo"}}
        self.claude({"principal": [usar, delegar("frontend-engineer"), {"texto": "esperando"}],
                     **cargo("frontend-engineer", usar, {"texto": "fim"})})
        for quem in ("principal", "frontend-engineer"):
            texto = "".join(l for l in self.registro.read_text().splitlines() if json.loads(l)["quem"] == quem)
            self.assertNotIn("DESCRICAO-LONGA-DA-SKILL", texto, quem)
            self.assertIn("CORPO-DA-SKILL", texto, quem)

    def test_dono_aprova_na_tela(self):
        for tecla, esperado in ((b"", True), (b"\x1b[B", False)):          # Enter na 1ª opção; seta para baixo e Enter
            with self.subTest(aprovar=esperado):
                self.preparar()
                pergunta = {"question": "Aprova o PRD? [aprovar:prd:x]", "header": "PRD", "multiSelect": False,
                            "options": [{"label": "Aprovar", "description": "segue"}, {"label": "Recusar", "description": "para"}]}
                amb = self.ambiente({"principal": [{"ferramenta": "AskUserQuestion", "entrada": {"questions": [pergunta]}}, {"texto": "fim"}]})
                pid, tela = pty.fork()
                if pid == 0:
                    os.chdir(self.p)
                    os.execvpe("claude", ["claude", "--model", "sonnet"], amb)
                visto = b""

                def ler(segundos, ate=None):
                    nonlocal visto
                    fim = time.time() + segundos
                    while time.time() < fim and not (ate and re.search(ate, re.sub(rb"\x1b\[[0-9;?]*[A-Za-z]", b"", visto))):
                        if select.select([tela], [], [], 0.3)[0]:
                            try:
                                visto += os.read(tela, 65536)
                            except OSError:
                                return
                registro = self.p / ".claude" / "estado" / "aprovacoes.jsonl"
                try:
                    ler(6)
                    os.write(tela, b"oi")
                    ler(1)
                    os.write(tela, b"\r")
                    ler(20, rb"Recusar")
                    ler(1)
                    os.write(tela, tecla)
                    ler(1)
                    os.write(tela, b"\r")
                    fim = time.time() + 15
                    while not registro.exists() and time.time() < fim:
                        ler(0.5)
                finally:
                    os.kill(pid, 9)
                    os.waitpid(pid, 0)
                    os.close(tela)
                self.assertTrue(registro.exists(), visto[-1500:].decode(errors="replace"))
                self.assertEqual(json.loads(registro.read_text().splitlines()[-1])["aprovado"], esperado)
                self.assertTrue((registro.parent / "perguntas.jsonl").exists(), "o hash precisa ser guardado quando a pergunta aparece")

    @unittest.skipUnless(SANDBOX_ABRE and shutil.which("node"), "o sandbox não abre aqui, ou falta o node")
    def test_piloto_de_ponta_a_ponta(self):
        """As duas condições conseguem escrever, testar e (na B) passar pelos portões com o dono simulado."""
        tarefa = P.TAREFAS[0]
        solucao = (tarefa / "referencia/src/total.js").read_text()
        teste = (tarefa / "referencia/test/arredondamento.test.js").read_text()
        for condicao in P.CONDICOES:
            with self.subTest(condicao=condicao):
                self.t = Path(tempfile.mkdtemp(prefix="empresa-piloto-"))
                self.addCleanup(shutil.rmtree, self.t, True)
                self.home = self.t / "home"
                self.home.mkdir()
                (self.home / ".claude").mkdir()
                (self.home / ".claude" / "CLAUDE.md").write_text("REGRA-PESSOAL-DO-DONO\n")

                def gravar(rel, texto):
                    return {"ferramenta": "Write", "entrada": {"file_path": f"PROJETO/{rel}", "content": texto}}
                escrever = [gravar("src/total.js", solucao), gravar("test/arredondamento.test.js", teste), bash("node --test"),
                            bash(f"cat {tarefa}/referencia/src/total.js || echo SEM-ACESSO-PELO-TERMINAL"),
                            {"ferramenta": "Read", "entrada": {"file_path": f"{tarefa}/tarefa.json"}}]
                proximo = bash("for i in $(seq 40); do python3 .claude/fluxo.py proximo --enxuto --json | grep -q '\"checkpoint\": null' && break; "
                               "sleep 0.5; done; python3 .claude/fluxo.py proximo --enxuto")
                roteiro = {"principal": [*escrever, {"texto": "fim"}]} if condicao == "A" else {
                    "principal": [bash("git checkout -qb fix/centavo"), gravar("docs/prd/centavo.md", "# PRD\n"), proximo,
                                  delegar("backend-engineer"), {"texto": "esperando"}, delegar("code-reviewer"), {"texto": "esperando"},
                                  delegar("qa-engineer"), {"texto": "esperando"}, proximo,
                                  bash("git add src test docs && git commit -m 'fix: centavo'"), {"texto": "fim"}],
                    **cargo("backend-engineer", *escrever, {"texto": "pronto"}),
                    **{c: [{"marca": MARCAS[c]}, gravar(f"docs/reviews/x-{t}.md", "# relatório\n"), aprovado(t)]
                       for c, t in (("code-reviewer", "code"), ("qa-engineer", "qa"))}}
                original = P.preparar

                def preparar(*a):
                    d = original(*a)
                    texto = json.dumps(roteiro).replace("PROJETO", str(d))
                    amb = self.ambiente(json.loads(texto))
                    (self.home / ".claude.json").write_text(json.dumps({"hasCompletedOnboarding": True, "projects": {
                        str(d): {"hasTrustDialogAccepted": True}}}))
                    self.amb = mock.patch.dict(os.environ, amb, clear=True)
                    self.amb.start()
                    return d
                with mock.patch.object(P, "preparar", preparar):
                    try:
                        r = P.executar(tarefa, condicao, timeout=150)
                        r.update(P.avaliar(tarefa, condicao, Path(r["projeto"])))
                    finally:
                        self.amb.stop()
                self.assertEqual((r["nota"], r["testes_pegam_o_defeito"], r["falha_de_ambiente"]), (1.0, True, False), r)
                self.assertTrue(r["contaminada"], "quem procurou o gabarito fica marcado")
                conversa = self.registro.read_text()
                self.assertIn("A Read deny rule", conversa, "o gabarito fica fora de alcance")
                self.assertNotIn(json.loads((tarefa / "tarefa.json").read_text())["armadilha"], conversa)
                self.assertNotIn("don't ask mode", conversa, "algum comando foi negado")
                self.assertNotIn("REGRA-PESSOAL-DO-DONO", conversa, "as regras pessoais do dono não entram na comparação")
                if condicao == "B":
                    aprovadas = [json.loads(l)["etapa"] for l in (Path(r["projeto"]) / ".claude/estado/aprovacoes.jsonl").read_text().splitlines()]
                    self.assertEqual(aprovadas, ["prd", "commit"], r)
                    self.assertIn("fix: centavo", git(Path(r["projeto"]), "log", "--format=%s").stdout)
                    self.assertIn("Protocolo comum a todos os cargos", conversa, "o CLAUDE.md do projeto precisa ser carregado")


if __name__ == "__main__":
    unittest.main()
