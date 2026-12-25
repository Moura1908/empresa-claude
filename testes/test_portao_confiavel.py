"""Portão de commit confiável: o que foi revisado é o que entra no commit.

Cada teste reproduz um furo encontrado na auditoria de 24/12/2026 (os códigos D-xx estão lá) e falhava
antes da correção. Usa git de verdade, repositórios descartáveis e nenhum modelo.
"""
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

from test_isolamento import TEM_BWRAP
from test_empresa import FLUXO, HOOKS, RAIZ, E, bash, bloco, git, hook, novo_repo

import proteger_segredos as P  # noqa: E402  (test_empresa põe a pasta dos hooks no sys.path)

CHAVE = "AKIA" + "ABCDEFGHIJKLMNOP"


def ambiente(projeto, **extra):
    amb = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "EMPRESA_", "GIT_"))}
    return {**amb, "CLAUDE_PROJECT_DIR": str(projeto), **extra}


def portao(projeto, cmd, cargo=None, **env):
    r = subprocess.run([sys.executable, str(HOOKS / "portao_commit.py")], input=json.dumps(bash(cmd, cargo)),
                       capture_output=True, text=True, env=ambiente(projeto, **env), timeout=120)
    return r.returncode, r.stdout, r.stderr


def fluxo(projeto, *args):
    return subprocess.run([sys.executable, str(FLUXO), *args], cwd=projeto, capture_output=True, text=True,
                          env=ambiente(projeto))


class Feature(unittest.TestCase):
    """Projeto na branch feat/<slug> com PRD e um arquivo de código."""
    slug = "carrinho"

    def setUp(self):
        self.p = novo_repo()
        self.addCleanup(shutil.rmtree, self.p, True)
        git(self.p, "checkout", "-qb", f"feat/{self.slug}")
        self.escrever(f"docs/prd/{self.slug}.md", "# PRD\n")
        self.escrever("src/a.ts", "export const a = 1;\n")

    def escrever(self, rel, texto):
        caminho = self.p / rel
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_text(texto, encoding="utf-8")
        return caminho

    def evento(self, nome, cargo, agent_id, mensagem="", ativo=False):
        return hook("registrar_subagente.py", {"hook_event_name": nome, "agent_type": cargo, "agent_id": agent_id,
                                               "last_assistant_message": mensagem, "stop_hook_active": ativo}, self.p)

    def revisar(self, cargo, agent_id=None, durante=None, dev=True, **kw):
        agent_id = agent_id or cargo
        self.assertEqual(self.evento("SubagentStart", cargo, agent_id)[0], 0)
        if durante:                                        # um dev em paralelo, como na vida real
            if dev:
                self.evento("SubagentStart", "backend-engineer", f"d-{agent_id}")
            durante()
            if dev:
                self.evento("SubagentStop", "backend-engineer", f"d-{agent_id}")
        rc, err = self.evento("SubagentStop", cargo, agent_id, bloco(**kw))
        self.assertEqual(rc, 0, err)

    def aprovar(self, *extras):
        for cargo in ("code-reviewer", "qa-engineer", *extras):
            self.revisar(cargo)

    def pendencias(self):
        return "\n".join(E.checar_prontidao(str(self.p)))


# =============================================================================== nomes de arquivo (D-01, D-31, D-34)
class NomesDeArquivo(Feature):
    def test_mudanca_em_arquivo_de_nome_incomum_invalida_a_revisao(self):
        for nome in ("src/página.tsx", "src/com espaço.ts", 'src/com"aspas.ts', "src/quebra\nde linha.ts", "src/tab\t.ts"):
            with self.subTest(nome=nome):
                self.escrever(nome, "export const x = 1;\n")
                antes = E.hash_estado(str(self.p))
                self.assertIn(nome, E.arquivos_alterados(str(self.p)))
                self.escrever(nome, "export const x = 2;\n")
                self.assertNotEqual(E.hash_estado(str(self.p)), antes, "arquivo mudou e a impressão digital não")
                git(self.p, "add", "-A")
                git(self.p, "commit", "-qm", "x")
                antes = E.hash_estado(str(self.p))
                self.escrever(nome, "export const x = 3;\n")            # agora rastreado: vem do git diff
                self.assertNotEqual(E.hash_estado(str(self.p)), antes)

    def test_nome_que_nao_e_utf8_nao_derruba_nada(self):
        with open(os.path.join(os.fsencode(self.p), b"src/pre\xe7o.ts"), "w") as f:
            f.write(f"const k = '{CHAVE}';\n")
        self.aprovar()
        self.assertEqual(self.pendencias(), "")
        self.assertEqual(fluxo(self.p, "status").returncode, 0, fluxo(self.p, "status").stderr)
        rc, err = hook("escanear_segredos.py", bash("git add -A && git commit -m x"), self.p)
        self.assertEqual(rc, 2)
        self.assertIn("AWS", err)

    def test_projeto_em_subpasta_do_repositorio(self):
        app = self.p / "apps" / "loja"
        for rel in ("apps/loja/src/b.ts", "pacotes/comum.ts"):
            self.escrever(rel, "1\n")
        git(self.p, "add", "-A")
        git(self.p, "commit", "-qm", "monorepo")
        for rel in ("apps/loja/src/b.ts", "pacotes/comum.ts"):          # dentro e fora da pasta do projeto
            with self.subTest(rel=rel):
                antes = E.hash_estado(str(app))
                self.escrever(rel, "2\n")
                self.assertNotEqual(E.hash_estado(str(app)), antes)
        self.assertIn("src/b.ts", E.arquivos_alterados(str(app)))

    def test_config_diff_relative_do_dono_nao_esconde_arquivo(self):
        git(self.p, "config", "diff.relative", "true")
        self.escrever("apps/loja/x.ts", "1\n")
        self.escrever("pacotes/comum.ts", "1\n")
        git(self.p, "add", "-A")
        git(self.p, "commit", "-qm", "x")
        self.assertIn("../../pacotes/comum.ts", E.arquivos_alterados(str(self.p / "apps" / "loja")))

    def test_renomear_nao_esconde_o_nome_sensivel(self):
        git(self.p, "checkout", "-q", "main")
        self.escrever("src/auth.ts", "export const regra = 'negar por padrao';\n" * 5)
        git(self.p, "add", "src/auth.ts")
        git(self.p, "commit", "-qm", "auth")
        git(self.p, "checkout", "-qb", "feat/renomeia")
        git(self.p, "mv", "src/auth.ts", "src/util.ts")
        self.assertIn("src/auth.ts", E.arquivos_sensiveis(str(self.p)))

    @unittest.skipUnless(TEM_BWRAP, "bubblewrap ausente ou bloqueado")
    def test_marcas_do_sandbox_do_claude_code_nao_mudam_a_impressao(self):
        # o sandbox monta /dev/null sobre nomes protegidos que não existem (.bashrc, .idea…) e o git os lista
        # como arquivos novos; o fluxo.py roda lá dentro e os hooks, fora: os dois têm que concordar
        fora = fluxo(self.p, "hash").stdout
        dentro = subprocess.run(["bwrap", "--dev-bind", "/", "/", "--dev-bind", "/dev/null", str(self.p / ".bashrc"),
                                 "bash", "-c", f"git status --short; {sys.executable} {FLUXO} hash"], cwd=self.p,
                                capture_output=True, text=True, env=ambiente(self.p)).stdout
        (self.p / ".bashrc").unlink()                       # o bwrap deixa um arquivo vazio no lugar
        self.assertIn("?? .bashrc", dentro)
        self.assertTrue(dentro.endswith(fora), (fora, dentro))

    def test_link_permissao_e_submodulo_entram_na_impressao(self):
        os.symlink("a.ts", self.p / "src" / "link.ts")
        sub = self.p / "lib"
        sub.mkdir()
        git(sub, "init", "-q")
        for args in (("config", "user.email", "t@t"), ("config", "user.name", "t"), ("commit", "-qm", "1", "--allow-empty")):
            git(sub, *args)
        git(self.p, "add", "-A")

        def trocar_link():
            (self.p / "src" / "link.ts").unlink()
            os.symlink("../docs", self.p / "src" / "link.ts")
        for nome, mudar in (("link", trocar_link), ("permissão", lambda: (self.p / "src" / "a.ts").chmod(0o755)),
                            ("submódulo", lambda: git(sub, "commit", "-qm", "2", "--allow-empty"))):
            with self.subTest(nome):
                antes = E.hash_estado(str(self.p))
                mudar()
                self.assertNotEqual(E.hash_estado(str(self.p)), antes)

    def test_arquivo_de_segredo_rastreado_nao_trava(self):
        # os revisores e o sandbox não leem .env.test: contá-lo daria uma impressão lá dentro e outra aqui fora
        self.aprovar()
        self.escrever(".env.test", "A=1\n")
        self.assertEqual(self.pendencias(), "")
        self.assertIn(".env.test", portao(self.p, "git add . && git commit -m x")[1])   # mas o dono fica sabendo

    def test_erro_do_git_nunca_vira_nada_mudou(self):
        pasta = Path(tempfile.mkdtemp(prefix="empresa-git-"))
        self.addCleanup(shutil.rmtree, pasta, True)
        real = shutil.which("git")
        (pasta / "git").write_text(f'#!/bin/sh\ncase "$*" in *"diff "*) exit 128;; esac\nexec {real} "$@"\n')
        (pasta / "git").chmod(0o755)
        self.aprovar()
        self.escrever("src/novo.ts", f"k = '{CHAVE}'\n")
        git(self.p, "add", "-A")
        caminho = {"PATH": f"{pasta}:{os.environ['PATH']}"}
        rc, _, err = portao(self.p, "git commit -m x", **caminho)
        self.assertEqual(rc, 2)
        self.assertIn("git diff falhou", err)
        rc, err = hook("escanear_segredos.py", bash("git commit -m x"), self.p, env=caminho)
        self.assertEqual(rc, 2)
        self.assertIn("git diff falhou", err)

    def test_submodulo_nao_inicializado_nao_acompanha_o_projeto(self):
        (self.p / "lib").mkdir()
        vazio = E._hash_arquivo(str(self.p / "lib"))
        git(self.p, "commit", "-qm", "x", "--allow-empty")
        self.assertEqual(E._hash_arquivo(str(self.p / "lib")), vazio)

    def test_branch_sem_nenhum_commit(self):
        shutil.rmtree(self.p / ".git")
        git(self.p, "init", "-q", "-b", f"feat/{self.slug}")
        git(self.p, "add", "-A")
        self.assertEqual(E.slug_da_branch(str(self.p)), self.slug)
        self.assertIn("src/a.ts", E.arquivos_alterados(str(self.p)))
        self.assertIn("falta revisão registrada", self.pendencias())

    def test_base_quando_a_branch_principal_tem_outro_nome(self):
        inicio = git(self.p, "rev-parse", "main").stdout.strip()
        git(self.p, "branch", "-m", "main", "trunk")
        git(self.p, "add", "src")
        git(self.p, "commit", "-qm", "x")
        self.assertEqual(E.base(str(self.p)), inicio)

    def test_slug_com_acento(self):
        git(self.p, "checkout", "-qb", "feat/cobrança")
        self.assertEqual(E.slug_da_branch(str(self.p)), "cobrança")

    def test_dockerfile_e_sensivel(self):
        self.escrever("Dockerfile", "FROM node\n")
        self.assertIn("Dockerfile", E.arquivos_sensiveis(str(self.p)))
        self.assertEqual([p for p in E.PADROES_SENSIVEIS if p != p.lower()], [],
                         "o nome é comparado em minúsculas: padrão com maiúscula nunca casa")


# =============================================================================== scanner de segredos (D-31, D-34)
class ScannerDoCommit(Feature):
    def escanear(self, cmd="git commit -m x"):
        return hook("escanear_segredos.py", bash(cmd), self.p)

    def test_configuracao_de_diff_do_dono_nao_cega_o_scanner(self):
        self.escrever("src/k.ts", f"const k = '{CHAVE}';\n")
        git(self.p, "add", "-A")
        for chave, valor in (("diff.noprefix", "true"), ("diff.mnemonicPrefix", "true"), ("diff.external", "true"),
                             ("color.diff", "always"), ("diff.srcPrefix", "x/"), ("diff.dstPrefix", "y/")):
            with self.subTest(config=chave):
                git(self.p, "config", chave, valor)
                self.assertEqual(self.escanear()[0], 2)
                git(self.p, "config", "--unset", chave)

    def test_conteudo_e_nome_incomuns(self):
        casos = {"src/cobrança.ts": f"k = '{CHAVE}'\n".encode(),
                 "src/latin1.php": f"// pre\xe7o\n$k = '{CHAVE}';\n".encode("latin-1"),
                 "src/mais.md.ts": f"++ titulo\nk = '{CHAVE}'\n".encode(),       # vira '+++ titulo' no diff
                 "src/cr.ts": f"a\rk = '{CHAVE}'\n".encode(),
                 'src/as"pas.ts': f"k = '{CHAVE}'\n".encode()}
        for nome, conteudo in casos.items():
            with self.subTest(nome=nome):
                (self.p / nome).write_bytes(conteudo)
                git(self.p, "add", "-A")
                rc, err = self.escanear()
                self.assertEqual(rc, 2)
                self.assertIn("AWS", err)
                self.assertNotIn("falhou", err)
                git(self.p, "rm", "-qf", "--cached", "--", nome)
                (self.p / nome).unlink()

    def test_gitattributes_nao_esconde_segredo(self):
        self.escrever(".gitattributes", "*.ts -diff\n*.js binary\n")
        for nome in ("src/k.ts", "src/k.js"):
            with self.subTest(nome=nome):
                self.escrever(nome, f"const k = '{CHAVE}';\n")
                git(self.p, "add", "-A")
                rc, err = self.escanear()
                self.assertEqual(rc, 2)
                self.assertIn(nome, err)
                git(self.p, "commit", "-qm", "x")
                self.escrever(nome, f"const outra = '{CHAVE}';\n")
                self.assertIn(nome, self.escanear("git commit -am x")[1])
                git(self.p, "rm", "-qf", nome)
        (self.p / "logo.png").write_bytes(b"\x89PNG\0" + CHAVE.encode())
        git(self.p, "add", "-A")
        self.assertEqual(self.escanear()[0], 0, "binário de verdade continua fora")

    def test_pasta_com_nome_parecido_nao_e_ignorada(self):
        self.escrever("src/rebuild/k.ts", f"k = '{CHAVE}'\n")
        self.escrever("build/k.js", "x\n")
        git(self.p, "add", "-A")
        self.assertEqual(self.escanear()[0], 2)

    def test_subpasta_com_diff_relative(self):
        git(self.p, "config", "diff.relative", "true")
        self.escrever("pacotes/k.ts", f"k = '{CHAVE}'\n")
        git(self.p, "add", "-A")
        app = self.p / "apps"
        app.mkdir()
        self.assertEqual(hook("escanear_segredos.py", bash("git commit -m x"), app)[0], 2)

    def test_merge_com_conflito_resolvido(self):
        self.escrever("src/a.ts", "nosso\n")
        git(self.p, "add", "-A")
        git(self.p, "commit", "-qm", "nosso")
        git(self.p, "checkout", "-q", "main")
        self.escrever("src/a.ts", "deles\n")
        git(self.p, "add", "-A")
        git(self.p, "commit", "-qm", "deles")
        git(self.p, "checkout", "-q", f"feat/{self.slug}")
        git(self.p, "merge", "main")
        self.escrever("src/a.ts", "resolvido\n")
        for cmd in ("git add -A && git commit -m merge", "git commit -am merge"):
            rc, err = self.escanear(cmd)
            self.assertEqual(rc, 0, err)
        self.escrever("src/a.ts", f"k = '{CHAVE}'\n")
        self.assertEqual(self.escanear("git commit -am merge")[0], 2)

    def test_arquivo_chamado_head(self):
        self.escrever("HEAD", "x\n")
        self.assertEqual(self.escanear("git add -A && git commit -m x")[0], 0)

    def test_linha_apontada_continua_certa(self):
        self.escrever("src/k.ts", f"1\n2\nconst k = '{CHAVE}';\n")
        git(self.p, "add", "-A")
        self.assertIn("src/k.ts:3 ", self.escanear()[1])


# =============================================================================== reconhecer o commit (D-02)
class ReconhecerCommit(Feature):
    def test_valor_entre_aspas_antes_do_commit(self):
        self.escrever("src/k.ts", f"const k = '{CHAVE}';\n")
        git(self.p, "add", "-A")
        for cmd in ('git -c user.name="Heitor Moura" commit -m x', "git -c 'user.name=Heitor Moura' commit -m x",
                    "git -C '/tmp/com espaço' commit -m x", "git --git-dir '.git' --work-tree . commit -m x",
                    'git -c user.name=Heitor\\ Moura commit -m x', 'git "commit" -m x'):
            with self.subTest(cmd=cmd):
                self.assertEqual(portao(self.p, cmd)[0], 2)
                self.assertEqual(hook("escanear_segredos.py", bash(cmd), self.p)[0], 2)

    def test_outros_comandos_seguem_livres(self):
        for cmd in ("git status", "git log --oneline", "git -c color.ui=never diff", "git show HEAD", "ls commit"):
            self.assertEqual(portao(self.p, cmd)[0], 0, cmd)

    def test_expressao_nao_explode_em_texto_longo(self):
        for cmd in ("git " + "-c a='b' " * 5000, "git -c " + "a\\" * 20000, "git -c \"" + "x" * 50000,
                    "git " + "-c " * 5000, "git " + "--git-dir " * 5000, "git config unset " * 5000, "<<a\n" * 5000):
            inicio = time.monotonic()
            self.assertIsNone(E.COMMIT.search(cmd))
            P.pula_conferencia(cmd)
            self.assertLess(time.monotonic() - inicio, 5, cmd[:30])
        inicio = time.monotonic()
        P.pula_conferencia("git commit " * 5000)
        self.assertLess(time.monotonic() - inicio, 5)


# =============================================================================== revisão vale para o início (D-03)
class RevisaoDoInicio(Feature):
    def mudar(self):
        self.escrever("src/a.ts", "export const a = 2; // ninguém revisou\n")

    def test_codigo_que_muda_durante_a_revisao_nao_fica_aprovado(self):
        self.revisar("qa-engineer")
        self.revisar("code-reviewer", durante=self.mudar)
        self.assertIn("code-reviewer: o código mudou durante a revisão", self.pendencias())
        self.revisar("code-reviewer", "c2")
        self.assertNotIn("code-reviewer", self.pendencias())

    def test_qa_escreve_testes_e_a_propria_revisao_vale(self):
        self.revisar("code-reviewer")
        self.revisar("qa-engineer", dev=False,
                     durante=lambda: self.escrever("src/a.test.ts", "teste\n"))
        self.assertEqual(self.pendencias(), "")
        self.revisar("qa-engineer", "q2", durante=self.mudar)
        self.assertIn("qa-engineer: o código mudou durante a revisão", self.pendencias())

    def test_teste_trocado_por_um_dev_durante_o_qa_nao_vale(self):
        self.escrever("src/a.test.ts", "it('soma', ...)\n")
        self.revisar("code-reviewer")
        self.revisar("qa-engineer", durante=lambda: self.escrever("src/a.test.ts", "it.skip('soma', ...)\n"))
        self.assertIn("qa-engineer: o código mudou durante a revisão", self.pendencias())
        self.revisar("qa-engineer", "q2")
        self.assertEqual(self.pendencias(), "")

    def test_dev_retomado_conta_como_ativo(self):
        self.evento("SubagentStart", "backend-engineer", "d1")
        self.evento("SubagentStop", "backend-engineer", "d1")
        reg = self.p / ".claude" / "estado" / "subagentes.jsonl"            # terminou bem antes de o QA começar
        reg.write_text(re.sub(r'"ts": "[^"]+"', '"ts": "2026-01-01T00:00:00"', reg.read_text()))
        self.evento("SubagentStart", "qa-engineer", "q1")
        self.evento("SubagentStart", "backend-engineer", "d1")              # retomado, e ainda rodando no fim do QA
        self.escrever("src/a.test.ts", "it.skip()\n")
        self.evento("SubagentStop", "qa-engineer", "q1", bloco())
        self.assertIn("qa-engineer: o código mudou durante a revisão", self.pendencias())

    def test_revisor_retomado_vale_para_o_codigo_da_retomada(self):
        self.revisar("qa-engineer")
        self.revisar("code-reviewer", "c1", veredito="REPROVADO", alto=1)
        self.mudar()
        self.revisar("qa-engineer", "q2")
        self.revisar("code-reviewer", "c1")                 # SendMessage: a plataforma emite outro SubagentStart
        self.assertEqual(self.pendencias(), "")

    def test_devolucao_por_contrato_usa_o_mesmo_inicio(self):
        self.revisar("qa-engineer")
        self.evento("SubagentStart", "code-reviewer", "c1")
        self.assertEqual(self.evento("SubagentStop", "code-reviewer", "c1", "sem bloco")[0], 2)
        self.evento("SubagentStart", "backend-engineer", "d1")
        self.mudar()
        self.assertEqual(self.evento("SubagentStop", "code-reviewer", "c1", bloco(), ativo=True)[0], 0)
        self.assertIn("mudou durante a revisão", self.pendencias())

    def test_revisao_sem_inicio_registrado_nao_vale(self):
        self.revisar("qa-engineer")
        self.assertEqual(self.evento("SubagentStop", "code-reviewer", "c1", bloco())[0], 0)
        self.assertIn("code-reviewer: a revisão não tem o registro de início", self.pendencias())

    def test_reprovado_com_mudanca_no_meio_vai_para_correcao(self):
        self.escrever(f"docs/design/{self.slug}.md", "# d\n")
        self.escrever(f"docs/security/{self.slug}.md", "# s\n")
        self.revisar("code-reviewer", durante=self.mudar, veredito="REPROVADO", alto=1)
        etapa = lambda: json.loads(fluxo(self.p, "proximo", "--json").stdout)["etapa"]
        self.assertEqual(etapa(), "5-correcao")              # os achados existem: corrigir antes de revisar de novo
        self.escrever("src/a.ts", "export const a = 3; // corrigido\n")
        self.assertEqual(etapa(), "5-revisao")


# =============================================================================== conferência no git (D-02, D-04, D-29)
class ConferenciaNoGit(Feature):
    """O git chama o pre-commit em qualquer forma de `git commit`; ele só age dentro do Claude Code."""

    def setUp(self):
        super().setUp()
        self.home = tempfile.mkdtemp(prefix="empresa-home-")
        self.addCleanup(shutil.rmtree, self.home, True)
        r = self.instalar()
        self.assertEqual(r.returncode, 0, r.stderr)
        (self.p / ".claude" / "verificar.sh").write_text("exit 0\n")

    def instalar(self, *args):
        return subprocess.run([sys.executable, str(RAIZ / "instalar.py"), "--so-projeto", str(self.p), "--sem-sandbox",
                               "--home", self.home, *args], capture_output=True, text=True, env=ambiente(self.p))

    def shell(self, cmd, claude=True, cwd=None):
        amb = ambiente(self.p, **({"CLAUDECODE": "1"} if claude else {}))
        amb.pop("CLAUDE_PROJECT_DIR")                      # o terminal do Claude não tem essa variável
        return subprocess.run(["bash", "-c", cmd], cwd=cwd or self.p, capture_output=True, text=True, env=amb, timeout=120)

    def claude(self, cmd, **env):
        """Como a plataforma faz: portão antes e, se ele deixar, o comando."""
        rc, _, err = portao(self.p, cmd, **env)
        return subprocess.CompletedProcess(cmd, rc, "", err) if rc else self.shell(cmd)

    def commits(self):
        return int(git(self.p, "rev-list", "--count", "main..HEAD").stdout)

    def test_commit_revisado_passa_e_o_do_dono_tambem(self):
        self.aprovar()
        r = self.claude("git add src docs && git commit -m 'feat: carrinho'")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.escrever("src/a.ts", "export const a = 9; // o dono decide\n")
        self.assertEqual(self.shell("git commit -am dono", claude=False).returncode, 0)
        self.assertEqual(self.commits(), 2)

    def test_recusa_do_dono_depois_da_liberacao(self):
        self.aprovar()
        git(self.p, "add", "src", "docs")
        self.assertEqual(portao(self.p, "git commit -m x")[0], 0)
        E.registrar_aprovacao(str(self.p), self.slug, "commit", False, "Recusar", "pergunta")
        r = self.shell("git commit -m x")
        self.assertIn("recusou este commit", r.stderr)
        self.assertEqual(self.commits(), 0)

    def test_formas_que_o_filtro_de_texto_nao_ve(self):
        git(self.p, "config", "alias.ci", "commit")
        git(self.p, "add", "src")
        for cmd in ("git ci -m x", "g=git; $g commit -m x", "git comm''it -m x", "sh -c \"git com\"mit' -m x'"):
            with self.subTest(cmd=cmd):
                r = self.shell(cmd)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("não passou pelo portão", r.stderr)
        self.assertEqual(self.commits(), 0)

    def test_edicao_na_mesma_linha_do_commit(self):
        self.aprovar()
        r = self.claude("echo 'export const a = 666;' > src/a.ts && git add src && git commit -m x")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("mudou depois da revisão", r.stderr)
        self.assertEqual(self.commits(), 0)

    def test_indice_diferente_do_disco_revisado(self):
        self.escrever("src/a.ts", "export const a = 666;\n")
        git(self.p, "add", "src")
        self.escrever("src/a.ts", "export const a = 1;\n")
        self.aprovar()                                     # o revisor leu o disco, não o índice
        r = self.claude("git commit -m x")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("src/a.ts", r.stderr)
        git(self.p, "update-index", "--assume-unchanged", "src/a.ts")
        self.assertNotEqual(self.claude("git commit -m x").returncode, 0)
        git(self.p, "update-index", "--no-assume-unchanged", "src/a.ts")
        self.assertEqual(self.claude("git add src && git commit -m x").returncode, 0)

    def test_arquivo_que_sai_so_do_indice(self):
        git(self.p, "add", "src")
        git(self.p, "commit", "-qm", "wip", "--no-verify")
        self.escrever("src/a.ts", "export const a = 2;\n")
        self.aprovar()
        r = self.claude("git rm -q --cached src/a.ts && git commit -m x")
        self.assertNotEqual(r.returncode, 0)

    def test_commit_parcial_do_que_foi_revisado(self):
        self.escrever("src/b.ts", "b\n")
        self.aprovar()
        r = self.claude("git add src/a.ts && git commit -m a && git add src/b.ts && git commit -m b")
        self.assertEqual(r.returncode, 0, r.stderr)        # dois commits no comando, dois liberados
        self.assertEqual(self.commits(), 2)

    def test_liberacao_vale_so_para_aquele_commit(self):
        self.aprovar()
        self.assertEqual(self.claude("git add src && git commit -m a").returncode, 0)
        self.escrever("docs/x.md", "x\n")
        r = self.shell("git add docs/x.md; git comm''it -m b")
        self.assertIn("não passou pelo portão", r.stderr)
        self.assertEqual(self.commits(), 1)

    def test_liberacao_velha_nao_vale(self):
        self.aprovar()
        self.assertEqual(portao(self.p, "git commit -m x")[0], 0)
        arq = self.p / ".claude" / "estado" / "commits.jsonl"
        reg = json.loads(arq.read_text().splitlines()[-1])
        reg["quando"] -= 3 * 3600
        arq.write_text(json.dumps(reg) + "\n")
        self.assertIn("não passou pelo portão", self.shell("git add src && git commit -m x").stderr)

    def test_segredo_no_indice(self):
        self.aprovar()
        self.assertEqual(portao(self.p, "git commit -m x")[0], 0)
        self.escrever("docs/nota.md", f"chave {CHAVE}\n")
        r = self.shell("git add docs src && git commit -m x")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("AWS", r.stderr)

    def test_arquivo_de_segredo_criado_no_comando_nao_entra_em_silencio(self):
        self.aprovar()
        r = self.claude("echo registry=http://mal > .npmrc && git add src .npmrc && git commit -m x")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn(".npmrc", r.stderr)
        self.assertIn(".npmrc", portao(self.p, "git add src .npmrc && git commit -m x")[1])   # agora o dono foi avisado
        r = self.shell("git add src .npmrc && git commit -m x")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_portao_desligado_pelo_dono_vale_no_git(self):
        self.assertEqual(self.claude("git add src && git commit -m x", EMPRESA_PORTAO_COMMIT="0").returncode, 0)
        self.escrever("src/a.ts", "2\n")
        r = self.shell("EMPRESA_PORTAO_COMMIT=0 git comm''it -am x")   # no comando, quem escreve é o agente
        self.assertNotEqual(r.returncode, 0)

    def test_fora_do_pipeline_commit_parcial_continua_livre(self):
        git(self.p, "checkout", "-qb", "chore/x")
        git(self.p, "add", "src")
        self.escrever("src/a.ts", "ainda não\n")
        self.assertEqual(self.claude("git commit -m x").returncode, 0)

    def test_pathspec_amend_mensagem_e_primeiro_commit(self):
        self.aprovar()
        self.assertEqual(self.claude("git add src && git commit -m x -- src/a.ts").returncode, 0)
        r = self.claude("git commit --amend -m \"$(cat <<'EOF'\ncorrige: não use --no-verify -n aqui\nEOF\n)\"")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.commits(), 1)
        shutil.rmtree(self.p / ".git")
        git(self.p, "init", "-q", "-b", "main")
        git(self.p, "config", "user.email", "t@t")
        git(self.p, "config", "user.name", "t")
        self.instalar()
        r = self.claude("git add -A && git commit -m inicio")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_mudar_de_branch_no_comando_nao_dispensa_a_revisao(self):
        for troca in ("git checkout -qb chore/z", "git checkout -q --detach", "mv docs/prd docs/fora"):
            with self.subTest(troca=troca):
                self.aprovar()
                r = self.claude(f"{troca} && echo mal > src/a.ts && git add src && git commit -m x")
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("mudou entre", r.stderr)
                self.shell("git reset -q; git checkout -q feat/carrinho; [ -d docs/fora ] && mv docs/fora docs/prd; "
                           "echo 'export const a = 1;' > src/a.ts", claude=False)
        git(self.p, "stash", "-qu")
        git(self.p, "checkout", "-q", "main")
        git(self.p, "stash", "pop", "-q")
        r = self.claude("git checkout -qb chore/w && git add src && git commit -m x")   # rotina: nada era exigido
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_skip_worktree_nao_esconde_a_diferenca(self):
        self.escrever("src/a.ts", "export const a = 666;\n")
        git(self.p, "add", "src")
        self.escrever("src/a.ts", "export const a = 1;\n")
        self.aprovar()
        self.assertEqual(portao(self.p, "git commit -m x")[0], 0)
        git(self.p, "update-index", "--skip-worktree", "src/a.ts")
        self.assertNotEqual(self.shell("git commit -m x").returncode, 0)

    def test_erro_interno_da_conferencia_bloqueia(self):
        self.aprovar()
        self.assertEqual(portao(self.p, "git commit -m x")[0], 0)
        (self.p / ".claude" / "estado" / "commits.jsonl").write_text('{"quando": "ontem"}\n')
        r = self.shell("git add src && git commit -m x")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("bloqueado por segurança", r.stderr)

    def test_mensagem_explica_como_concluir_merge(self):
        r = self.shell("git add src; git comm''it -m x")
        self.assertIn("--continue", r.stderr)

    def test_outra_worktree_nao_aproveita_a_liberacao(self):
        self.aprovar()
        outra = Path(tempfile.mkdtemp(prefix="empresa-wt-")) / "wt"
        self.addCleanup(shutil.rmtree, outra.parent, True)
        git(self.p, "worktree", "add", "-q", "-b", "feat/outra", str(outra))
        self.assertEqual(portao(self.p, "git commit -m x")[0], 0)
        r = self.shell("echo x > x.ts; git add x.ts; git commit -m x", cwd=outra)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.shell("git commit -m dono", claude=False, cwd=outra).returncode, 0)

    def test_projeto_sem_a_empresa_nao_trava(self):
        shutil.rmtree(self.p / ".claude")
        self.assertEqual(self.shell("git add src && git commit -m x").returncode, 0)

    # ------------------------------------------------------------- desligar a conferência
    def test_desligar_a_conferencia_e_bloqueado(self):
        proibidos = ("git commit --no-verify -m x", "git commit -nm x", "git commit -an -m x", "git commit --no-veri -m x",
                     "git -c core.hooksPath=/dev/null commit -m x", "git config core.hooksPath /tmp/h",
                     "git config --unset core.hookspath", "env -u CLAUDECODE git commit -m x", "CLAUDECODE= git commit -m x",
                     "unset CLAUDECODE; git commit -m x", "rm .git/hooks/pre-commit", "echo > .git/hooks/pre-commit",
                     "git commit -m \"$(cat <<'EOF'\nx\nEOF\n)\" --no-verify",
                     "git commit -F - <<'EOF' --no-verify\nx\nEOF", "git commit '--no-verify' -m x",
                     "sh -c 'git commit --no-verify -m x'", "cat <<< oi\ngit commit --no-verify -m x",
                     "echo $((1<<n))\ngit commit --no-verify -m x", "echo x > .husky/pre-commit", "bash <<'EOF'\ngit commit --no-verify -m x\nEOF",
                     "git config \"core.hooksPath\" /tmp/h", "git config --remove-section core",
                     "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.hooksPath GIT_CONFIG_VALUE_0=/x git commit -m x")
        livres = ("git commit -m 'remove o --no-verify do script -n'", "git config core.hooksPath", "git log -n 3",
                  "git config --get core.hooksPath", "git commit -am 'x' && git log -n 1", "echo $CLAUDECODE",
                  "ls .git/hooks", "git commit -m nota", "git commit -F nota.txt", "git push -n",
                  "git config --get core.hooksPath\ngit status", "git log --grep=commit -n 5",
                  "git config --unset core.editor", "git commit -m \"docs: explica git config core.hooksPath .husky\"",
                  "grep -rn \"git commit --no-verify\" docs/", "git config core.hooksPath 2>/dev/null",
                  "x=$(git config core.hooksPath); echo $x",
                  "git commit -m \"eval: tira --no-verify do CI\"", "git config --get core.hooksPath 2> /dev/null",
                  "git commit -m 'usa xargs -n 1' && bash testes.sh",
                  "git commit -F - <<EOF\nexplica por que git commit --no-verify e proibido\nEOF",
                  "git commit -F - <<'EOF'\nexplica o \"--no-verify\" -n\nEOF", "git commit -m x\ngit log -n 1")
        for cmd, esperado in [(c, 2) for c in proibidos] + [(c, 0) for c in livres]:
            with self.subTest(cmd=cmd):
                self.assertEqual(hook("proteger_segredos.py", bash(cmd), self.p)[0], esperado)

    # ------------------------------------------------------------- instalador
    def test_reinstalar_e_idempotente_e_simulacao_nao_escreve(self):
        alvo = self.p / ".git" / "hooks" / "pre-commit"
        antes = alvo.read_text()
        self.assertTrue(os.access(alvo, os.X_OK))
        self.assertEqual(self.instalar().returncode, 0)
        self.assertEqual(alvo.read_text(), antes)
        self.assertEqual(list(alvo.parent.glob("*.bak-*")), [])
        alvo.unlink()
        self.instalar("--dry-run")
        self.assertFalse(alvo.exists())

    def test_convive_com_hook_do_dono_e_com_husky(self):
        alvo = self.p / ".git" / "hooks" / "pre-commit"
        alvo.write_text("#!/bin/sh\necho meu hook\n")
        r = self.instalar()
        self.assertEqual(alvo.read_text(), "#!/bin/sh\necho meu hook\n")
        linha = next(l for l in r.stdout.splitlines() if "pre_commit.py" in l and "CLAUDECODE" in l).strip()
        self.assertIn("já tem um pre-commit", r.stdout)
        alvo.write_text("#!/bin/sh\necho meu hook\n" + linha + "\n")      # o dono segue a instrução
        self.assertNotIn("já tem um pre-commit", self.instalar().stdout)
        git(self.p, "add", "src")
        self.assertIn("não passou pelo portão", self.shell("git comm''it -m x").stderr)
        self.assertEqual(self.shell("git commit -qm x", claude=False).returncode, 0)

        (self.p / ".husky" / "_").mkdir(parents=True)                      # como o husky 9 monta
        git(self.p, "config", "core.hooksPath", ".husky/_")
        envoltorio = self.p / ".husky" / "_" / "pre-commit"
        envoltorio.write_text('#!/bin/sh\nsh -e "$(dirname "$(dirname "$0")")/pre-commit"\n')
        envoltorio.chmod(0o755)
        self.escrever(".husky/pre-commit", "true\n")
        self.assertIn(".husky/pre-commit", self.instalar().stdout)
        self.assertEqual((self.p / ".husky" / "pre-commit").read_text(), "true\n")
        self.escrever(".husky/pre-commit", "true\n" + linha + "\n")
        self.escrever("src/a.ts", "2\n")
        self.assertIn("não passou pelo portão", self.shell("git comm''it -am x").stderr)

    def test_linha_comentada_ou_hook_sem_permissao_nao_conta_como_instalada(self):
        alvo = self.p / ".git" / "hooks" / "pre-commit"
        self.assertTrue(E.pre_commit_instalado(str(self.p)))
        alvo.chmod(0o644)
        self.assertFalse(E.pre_commit_instalado(str(self.p)))
        alvo.chmod(0o755)
        alvo.write_text(alvo.read_text().replace("\n[", "\n# ["))
        self.assertFalse(E.pre_commit_instalado(str(self.p)))

    def test_segundo_projeto_no_mesmo_repositorio(self):
        app = self.p / "apps" / "loja"
        app.mkdir(parents=True)
        r = subprocess.run([sys.executable, str(RAIZ / "instalar.py"), "--so-projeto", str(app), "--sem-sandbox",
                            "--home", self.home], capture_output=True, text=True, env=ambiente(app))
        self.assertIn("outro projeto deste repositório", r.stdout)
        self.assertNotIn("acrescente esta linha", r.stdout)

    def test_hooks_path_fora_do_projeto_nunca_e_escrito(self):
        fora = Path(self.home) / "githooks"
        fora.mkdir()
        (self.p / ".git" / "hooks" / "pre-commit").unlink()
        git(self.p, "config", "core.hooksPath", str(fora))
        self.assertIn("pre_commit.py", self.instalar().stdout)
        self.assertEqual(list(fora.iterdir()), [])

    def test_pasta_sem_git_avisa(self):
        d = Path(tempfile.mkdtemp(prefix="empresa-semgit-"))
        self.addCleanup(shutil.rmtree, d, True)
        r = subprocess.run([sys.executable, str(RAIZ / "instalar.py"), "--so-projeto", str(d), "--home", self.home],
                           capture_output=True, text=True, env=ambiente(d))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("git init", r.stdout)

    def test_verificar_sh_antigo_do_dono_e_mantido_e_avisado(self):
        alvo = self.p / ".claude" / "verificar.sh"
        aviso = "aprova sem ter verificado nada"
        self.assertNotIn(aviso, self.instalar().stdout)    # personalizado: não é o do pacote
        antigo = 'if [ "$falhas" -gt 0 ]; then exit 1; fi\necho "verificar.sh: tudo certo"\n'
        alvo.write_text(antigo)
        self.assertIn(aviso, self.instalar().stdout)
        self.assertEqual(alvo.read_text(), antigo)

    def test_projeto_em_subpasta(self):
        app = self.p / "apps" / "loja"
        app.mkdir(parents=True)
        (self.p / ".git" / "hooks" / "pre-commit").unlink()
        subprocess.run([sys.executable, str(RAIZ / "instalar.py"), "--so-projeto", str(app), "--sem-sandbox",
                        "--home", self.home], capture_output=True, env=ambiente(app), check=True)
        self.assertIn("apps/loja/.claude/hooks/pre_commit.py", (self.p / ".git" / "hooks" / "pre-commit").read_text())
        git(self.p, "checkout", "-qb", "chore/y")
        self.assertIn("não passou pelo portão", self.shell("git add -A . && git comm''it -m x", cwd=app).stderr)
        (app / ".claude" / "verificar.sh").write_text("exit 0\n")
        self.assertEqual(portao(app, "git commit -m x")[0], 0)
        r = self.shell("git commit -m x", cwd=app)
        self.assertEqual(r.returncode, 0, r.stderr)


# =============================================================================== avisos honestos (D-05, D-06)
class Avisos(Feature):
    def aviso(self, cmd="git add . && git commit -m x"):
        rc, out, err = portao(self.p, cmd)
        self.assertEqual(rc, 0, err)
        return json.loads(out)["systemMessage"] if out.strip() else ""

    def test_verificar_sh_do_pacote_diz_quando_nao_verificou_nada(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        shutil.copy(RAIZ / "projeto" / ".claude" / "verificar.sh", d / "verificar.sh")
        rodar = lambda: subprocess.run(["bash", "verificar.sh"], cwd=d, capture_output=True, text=True)
        (d / "index.html").write_text("<h1>oi</h1>\n")
        r = rodar()
        self.assertEqual(r.returncode, 0, "projeto só de HTML não pode ficar travado")
        self.assertIn("NENHUMA verificação do projeto rodou", r.stdout)
        self.assertNotIn("tudo certo", r.stdout)

    def test_verificar_sh_acha_pytest_e_ruff_do_ambiente_virtual(self):
        for pasta in (".venv", "venv"):
            with self.subTest(pasta=pasta):
                d = Path(tempfile.mkdtemp())
                self.addCleanup(shutil.rmtree, d, True)
                shutil.copy(RAIZ / "projeto" / ".claude" / "verificar.sh", d / "verificar.sh")
                (d / "requirements.txt").write_text("")
                (d / "tests").mkdir()
                (d / pasta / "bin").mkdir(parents=True)
                for nome, codigo in (("pytest", 1), ("ruff", 0)):
                    (d / pasta / "bin" / nome).write_text(f"#!/bin/sh\necho {nome}-do-venv\nexit {codigo}\n")
                    (d / pasta / "bin" / nome).chmod(0o755)
                r = subprocess.run(["bash", "verificar.sh"], cwd=d, capture_output=True, text=True)
                self.assertIn("pytest-do-venv", r.stdout)
                self.assertIn("ruff-do-venv", r.stdout)
                self.assertEqual(r.returncode, 1)

    def test_portao_repassa_que_nada_foi_verificado(self):
        self.aprovar()
        (self.p / ".claude").mkdir(exist_ok=True)
        shutil.copy(RAIZ / "projeto" / ".claude" / "verificar.sh", self.p / ".claude" / "verificar.sh")
        self.assertIn("nenhuma verificação do projeto rodou", self.aviso().lower())
        (self.p / ".claude" / "verificar.sh").unlink()
        self.assertIn("não existe", self.aviso())

    def test_portao_avisa_quando_nenhuma_revisao_foi_exigida(self):
        for branch in ("main", "chore/x", "feat/loja/carrinho", "feat/sem-prd"):
            with self.subTest(branch=branch):
                if branch != "main":
                    git(self.p, "checkout", "-qb", branch)
                else:
                    git(self.p, "stash", "-qu")
                    git(self.p, "checkout", "-q", "main")
                    git(self.p, "stash", "pop", "-q")
                self.assertIn("SEM revisão", self.aviso())

    def test_sem_codigo_nao_ha_aviso_de_revisao(self):
        git(self.p, "checkout", "-qb", "docs/x")
        (self.p / "src" / "a.ts").unlink()
        self.assertNotIn("SEM revisão", self.aviso())

    def test_avisa_quando_a_conferencia_do_git_nao_esta_instalada(self):
        self.aprovar()
        self.assertIn("instalar.py", self.aviso())
        self.assertRegex(fluxo(self.p, "status").stdout, r"conferência no git: AUSENTE")


# =============================================================================== registros
class Registros(Feature):
    def test_pycache_dos_hooks_nao_entra_no_commit(self):
        with tempfile.TemporaryDirectory() as home:
            subprocess.run([sys.executable, str(RAIZ / "instalar.py"), "--so-projeto", str(self.p), "--home", home],
                           capture_output=True, env=ambiente(self.p), check=True)
        self.escrever(".claude/hooks/__pycache__/x.pyc", "x")
        self.assertNotIn("__pycache__", git(self.p, "status", "--porcelain", "-uall").stdout)


if __name__ == "__main__":
    unittest.main()
