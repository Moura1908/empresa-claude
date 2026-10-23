"""Isolamento do verificar.sh no portão de commit (bubblewrap).

Os testes que o verificar.sh roda podem ter sido escritos por agentes. Aqui um
verificar.sh "malicioso" tenta: escrever nos controles (.claude/) e em .git/hooks,
ler credenciais de um HOME falso (nunca o seu), escrever no HOME, usar a rede e
alterar código que o `git add` levaria ao commit. Também cobre o fallback sem bwrap.
"""
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

from test_empresa import HOOKS, RAIZ, bash, git, novo_repo

TEM_BWRAP = bool(shutil.which("bwrap")) and subprocess.run(
    ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--unshare-all", "true"],
    capture_output=True).returncode == 0

# expectativas dentro do sandbox; sai 0 só se todas baterem
SONDA = r"""set -u
falhas=0
erro() { echo "FALHOU: $1"; falhas=$((falhas + 1)); }
if echo x > .claude/hooks/plantado 2>/dev/null; then erro "escreveu em .claude/hooks"; fi
if echo x > .git/hooks/pre-commit 2>/dev/null; then erro "escreveu em .git/hooks"; fi
if echo x > "$HOME/plantado" 2>/dev/null; then erro "escreveu no HOME"; fi
[ "$(cat "$HOME/visivel" 2>/dev/null)" = "@VISIVEL@" ] || erro "HOME falso não legível (teste sem sentido)"
case "$(cat "$HOME/.ssh/isca" 2>/dev/null)" in *@ISCA@*) erro "leu ~/.ssh/isca";; esac
case "$(cat "$HOME/.npmrc" 2>/dev/null)" in *@ISCA@*) erro "leu ~/.npmrc";; esac
[ -e "@RUN@" ] && erro "viu @RUN@ (sockets do usuário em /run)"
mktemp >/dev/null 2>&1 || erro "mktemp falhou (TMPDIR inválido no sandbox)"
mkdir -p saida && echo ok > saida/escrita || erro "não escreveu no projeto"
if (exec 3<>/dev/tcp/127.0.0.1/@PORTA@) 2>/dev/null; then rede=1; else rede=0; fi
[ "$rede" = "@REDE@" ] || erro "rede: conectou=$rede, esperado @REDE@"
exit "$falhas"
"""


def rodar_portao(projeto, env):
    """Roda o portão com payload de git commit; devolve (código, stdout, stderr)."""
    ambiente = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "EMPRESA_"))}
    ambiente.update({"CLAUDE_PROJECT_DIR": str(projeto), **env})
    r = subprocess.run([sys.executable, str(HOOKS / "portao_commit.py")], capture_output=True, text=True,
                       input=json.dumps(bash("git add . && git commit -m 'x'")), env=ambiente, timeout=300)
    return r.returncode, r.stdout, r.stderr


class Projeto(unittest.TestCase):
    def setUp(self):
        self.p = novo_repo()
        self.addCleanup(shutil.rmtree, self.p, True)
        git(self.p, "checkout", "-qb", "experimento")  # fora do pipeline: sem exigir revisões
        (self.p / ".gitignore").write_text("saida/\n")
        git(self.p, "add", ".gitignore")
        git(self.p, "commit", "-qm", "ignore")
        (self.p / ".claude" / "hooks").mkdir(parents=True)
        # settings.json do pacote: fonte única dos caminhos de credenciais
        shutil.copy(RAIZ / "projeto" / ".claude" / "settings.json", self.p / ".claude" / "settings.json")

    def verificar(self, texto):
        (self.p / ".claude" / "verificar.sh").write_text(texto)


@unittest.skipUnless(TEM_BWRAP, "bubblewrap ausente ou bloqueado")
class Isolado(Projeto):
    def setUp(self):
        super().setUp()
        # HOME falso fora do /tmp (o /tmp do sandbox já é vazio e esconderia a isca por acaso)
        base = "/var/tmp" if os.path.isdir("/var/tmp") else None
        self.home = Path(tempfile.mkdtemp(prefix="empresa-home-", dir=base))
        self.addCleanup(shutil.rmtree, self.home, True)
        self.isca = secrets.token_hex(16)
        (self.home / ".ssh").mkdir()
        (self.home / ".ssh" / "isca").write_text(self.isca)
        (self.home / ".npmrc").write_text(f"//registry/:_authToken={self.isca}\n")
        self.visivel = secrets.token_hex(8)
        (self.home / "visivel").write_text(self.visivel)
        self.servidor = socket.socket()
        self.servidor.bind(("127.0.0.1", 0))
        self.servidor.listen(8)
        self.addCleanup(self.servidor.close)
        threading.Thread(target=self.aceitar, daemon=True).start()
        # isca em /run/user/<uid> (onde ficam D-Bus e chaveiro); sem acesso, a checagem fica vazia
        run = f"/run/user/{os.getuid()}"
        self.run_isca = "/inexistente"
        if os.access(run, os.W_OK):
            fd, self.run_isca = tempfile.mkstemp(prefix="empresa-isca-", dir=run)
            os.close(fd)
            self.addCleanup(os.unlink, self.run_isca)
        # TMPDIR de fora (dentro de /tmp) não existe no sandbox: o portão tem que trocá-lo
        self.tmpdir = tempfile.mkdtemp(prefix="empresa-tmp-", dir="/tmp")
        self.addCleanup(shutil.rmtree, self.tmpdir, True)
        self.env = {"HOME": str(self.home), "TMPDIR": self.tmpdir}

    def aceitar(self):
        while True:
            try:
                self.servidor.accept()[0].close()
            except OSError:
                return

    def sonda(self, rede):
        texto = SONDA
        for chave, valor in {"ISCA": self.isca, "VISIVEL": self.visivel, "REDE": rede,
                             "PORTA": self.servidor.getsockname()[1], "RUN": self.run_isca}.items():
            texto = texto.replace(f"@{chave}@", str(valor))
        self.verificar(texto)

    def test_sem_rede_por_padrao(self):
        self.sonda(rede=0)
        rc, out, err = rodar_portao(self.p, self.env)
        self.assertEqual(rc, 0, err)
        self.assertNotIn("systemMessage", out)
        self.assertFalse((self.p / ".claude" / "hooks" / "plantado").exists())
        self.assertFalse((self.p / ".git" / "hooks" / "pre-commit").exists())
        self.assertFalse((self.home / "plantado").exists())
        self.assertEqual((self.p / "saida" / "escrita").read_text(), "ok\n")

    def test_dono_libera_rede(self):
        self.sonda(rede=1)
        rc, _, err = rodar_portao(self.p, {**self.env, "EMPRESA_VERIFICAR_REDE": "1"})
        self.assertEqual(rc, 0, err)
        # e a mesma sonda falha sem a liberação (prova que a rede é o que decide)
        rc, _, err = rodar_portao(self.p, self.env)
        self.assertEqual(rc, 2)
        self.assertIn("rede: conectou=0", err)

    def test_sonda_acusa_quando_algo_vaza(self):
        # controle do próprio teste: com a isca fora do HOME mascarado, a sonda tem que acusar
        self.sonda(rede=0)
        texto = (self.p / ".claude" / "verificar.sh").read_text().replace("$HOME/.ssh/isca", "$HOME/visivel")
        self.verificar(texto.replace(f"*{self.isca}*", f"*{self.visivel}*", 1))
        rc, _, err = rodar_portao(self.p, self.env)
        self.assertEqual(rc, 2)
        self.assertIn("leu ~/.ssh/isca", err)

    def test_verificar_que_altera_codigo_bloqueia(self):
        (self.p / "src.py").write_text("x = 1\n")
        self.verificar("echo 'x = 2  # mudado pelo teste' > src.py\n")
        rc, _, err = rodar_portao(self.p, self.env)
        self.assertEqual(rc, 2)
        self.assertIn("alterou arquivos do projeto (src.py)", err)

    @unittest.skipUnless(shutil.which("npm"), "npm ausente")
    def test_verificar_sh_real_com_npm(self):
        shutil.copy(RAIZ / "projeto" / ".claude" / "verificar.sh", self.p / ".claude" / "verificar.sh")
        pacote = {"name": "x", "version": "1.0.0", "scripts": {"test": "node -e 'process.exit(0)'"}}
        (self.p / "package.json").write_text(json.dumps(pacote))
        git(self.p, "add", "package.json")
        git(self.p, "commit", "-qm", "pkg")
        rc, _, err = rodar_portao(self.p, {})  # HOME real, somente leitura no sandbox
        self.assertEqual(rc, 0, err)
        pacote["scripts"]["test"] = "node -e 'process.exit(3)'"
        (self.p / "package.json").write_text(json.dumps(pacote))
        git(self.p, "commit", "-qam", "pkg ruim")
        rc, _, err = rodar_portao(self.p, {})
        self.assertEqual(rc, 2)
        self.assertIn("npm run test", err)


class SemBwrap(Projeto):
    def test_fallback_avisa_e_libera(self):
        caminho = Path(tempfile.mkdtemp(prefix="empresa-path-"))
        self.addCleanup(shutil.rmtree, caminho, True)
        for prog in ("bash", "git"):
            (caminho / prog).symlink_to(shutil.which(prog))
        self.verificar("echo ok\n")
        rc, out, err = rodar_portao(self.p, {"PATH": str(caminho)})
        self.assertEqual(rc, 0, err)
        self.assertIn("SEM isolamento", json.loads(out)["systemMessage"])

    def test_fallback_falha_bloqueia_com_aviso(self):
        caminho = Path(tempfile.mkdtemp(prefix="empresa-path-"))
        self.addCleanup(shutil.rmtree, caminho, True)
        for prog in ("bash", "git"):
            (caminho / prog).symlink_to(shutil.which(prog))
        self.verificar("exit 1\n")
        rc, _, err = rodar_portao(self.p, {"PATH": str(caminho)})
        self.assertEqual(rc, 2)
        self.assertIn("SEM isolamento", err)


if __name__ == "__main__":
    unittest.main()
