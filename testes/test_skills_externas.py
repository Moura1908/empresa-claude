"""Skills de design/3D/motion: manifesto, mapa, frontmatter dos cargos, instalador e controles.

Sem rede: os "repositórios remotos" são repositórios git locais criados no teste.
"""
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
HOOKS = RAIZ / "projeto" / ".claude" / "hooks"
MANIFESTO = RAIZ / "global" / "skills-externas.json"
MAPA = RAIZ / "global" / "skills" / "design-frontend" / "SKILL.md"
AGENTES = RAIZ / "global" / "agents"

sys.path.insert(0, str(RAIZ))
import instalar as I  # noqa: E402

try:
    import yaml
    TEM_YAML = True
except ImportError:
    TEM_YAML = False

NOME = re.compile(r"`([a-z0-9][a-z0-9-]*)`")


def git(repo, *args):
    r = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def skill_md(nome, extra=""):
    return f"---\nname: {nome}\ndescription: teste {nome}\n{extra}---\n\n# {nome}\nconteúdo\n"


def frontmatter(caminho):
    _, bruto, corpo = caminho.read_text(encoding="utf-8").split("---\n", 2)
    return yaml.safe_load(bruto), corpo


def hook(nome, payload, projeto, env=None):
    ambiente = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "EMPRESA_"))}
    ambiente.update({"CLAUDE_PROJECT_DIR": str(projeto), **(env or {})})
    r = subprocess.run([sys.executable, str(HOOKS / nome)], input=json.dumps(payload), capture_output=True,
                       text=True, env=ambiente, timeout=60)
    return r.returncode


# =============================================================================== manifesto e mapa
class Manifesto(unittest.TestCase):
    dados = json.loads(MANIFESTO.read_text(encoding="utf-8"))

    def externas(self):
        return [n for f in self.dados["fontes"] for n in f["skills"]]

    def test_formato_e_licenca(self):
        for f in self.dados["fontes"]:
            with self.subTest(repo=f["repo"]):
                self.assertRegex(f["repo"], I.NOME_REPO)
                self.assertRegex(f["commit"], I.COMMIT, "commit tem que ser o SHA completo, nunca branch ou tag")
                self.assertTrue(f.get("licenca"), "repositório sem licença não entra")
                self.assertTrue(f.get("revisado_em"))
                for n in f["skills"]:
                    self.assertRegex(n, I.NOME_SKILL)

    def test_sem_nome_repetido_nem_colisao_com_a_empresa(self):
        nomes = self.externas()
        self.assertEqual(len(nomes), len(set(nomes)))
        proprias = {p.name for p in (RAIZ / "global" / "skills").iterdir() if p.is_dir()}
        self.assertFalse(set(nomes) & proprias)
        recomendadas = {r["skill"] for r in self.dados["recomendadas_a_parte"]["skills"]}
        self.assertFalse(set(nomes) & recomendadas)
        self.assertTrue(set(self.dados["so_pelo_dono"]["skills"]) <= set(nomes))

    def mapa(self):
        texto = MAPA.read_text(encoding="utf-8")
        secao = texto.split("## Mapa", 1)[1].split("\n## ", 1)[0]
        linhas = [l for l in secao.splitlines() if l.startswith("|")]
        return {n for l in linhas for n in NOME.findall(l)}

    def test_mapa_so_cita_skills_conhecidas(self):
        conhecidas = (set(self.externas()) | {r["skill"] for r in self.dados["recomendadas_a_parte"]["skills"]})
        self.assertEqual(self.mapa() - conhecidas, set())

    def cargos(self):
        """Skills citadas nas tabelas "## Skills do cargo" dos agentes."""
        vistos = {}
        for arq in AGENTES.glob("*.md"):
            texto = arq.read_text(encoding="utf-8")
            if "## Skills do cargo" not in texto:
                continue
            secao = texto.split("## Skills do cargo", 1)[1].split("\n## ", 1)[0]
            vistos[arq.stem] = {n for l in secao.splitlines() if l.startswith("|") for n in NOME.findall(l)}
        return vistos

    def test_cargos_so_citam_skills_conhecidas(self):
        conhecidas = (set(self.externas()) | {r["skill"] for r in self.dados["recomendadas_a_parte"]["skills"]})
        for cargo, nomes in self.cargos().items():
            with self.subTest(cargo=cargo):
                self.assertTrue(nomes, "seção Skills do cargo vazia")
                self.assertEqual(nomes - conhecidas, set())
                self.assertFalse(nomes & set(self.dados["so_pelo_dono"]["skills"]))

    def test_tudo_que_se_instala_tem_quem_use(self):
        automaticas = set(self.externas()) - set(self.dados["so_pelo_dono"]["skills"])
        usadas = self.mapa().union(*self.cargos().values())
        self.assertEqual(automaticas - usadas, set(), "skill instalada que nenhum cargo sabe quando usar")

    def test_mapa_nao_manda_usar_skill_que_so_o_dono_chama(self):
        self.assertFalse(self.mapa() & set(self.dados["so_pelo_dono"]["skills"]))


@unittest.skipUnless(TEM_YAML, "PyYAML ausente")
class Cargos(unittest.TestCase):
    def test_frontend_comeca_com_o_mapa(self):
        fm, corpo = frontmatter(AGENTES / "frontend-engineer.md")
        self.assertIn("Skill", [t.strip() for t in fm["tools"].split(",")])
        self.assertEqual(fm["skills"], ["design-frontend"])
        self.assertIn("design-frontend", corpo)

    def test_mapa_pode_ser_precarregado(self):
        fm, corpo = frontmatter(MAPA)
        self.assertNotIn("disable-model-invocation", fm, "skill com disable-model-invocation não é pré-carregada")
        self.assertIn("$ARGUMENTS", corpo)

    def test_cargos_com_skills_tem_a_ferramenta(self):
        for arq in AGENTES.glob("*.md"):
            fm, corpo = frontmatter(arq)
            usa = "## Skills do cargo" in corpo or fm.get("skills")
            tem = "Skill" in [t.strip() for t in fm["tools"].split(",")]
            with self.subTest(cargo=arq.stem):
                self.assertEqual(bool(usa), tem, "cargo cita skills sem a ferramenta Skill, ou o contrário")

    def test_appsec_trata_skill_como_apoio_e_nao_como_ordem(self):
        # mudou pelo eval da 3.9.0; estas frases fazem parte do que foi medido
        _, corpo = frontmatter(AGENTES / "appsec-reviewer.md")
        secao = corpo.split("## Skills do cargo", 1)[1].split("\n## ", 1)[0]
        for frase in ("não baixa severidade", "prompt injection", "BASELINE.md"):
            self.assertIn(frase, secao)

    def test_revisores_invocam_o_mapa_na_interface(self):
        for cargo in ("code-reviewer", "qa-engineer"):
            with self.subTest(cargo=cargo):
                fm, corpo = frontmatter(AGENTES / f"{cargo}.md")
                self.assertIn("Skill", [t.strip() for t in fm["tools"].split(",")])
                self.assertIn("design-frontend", corpo)
                self.assertNotIn("skills", fm, "revisor não pré-carrega o mapa: só invoca quando o diff toca interface")


# =============================================================================== instalador
class InstaladorExternas(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="empresa-ext-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.fonte, self.home = self.tmp / "fonte", self.tmp / "home"
        self.home.mkdir()
        self.repo = self.fonte / "dono" / "pacote"
        self.repo.mkdir(parents=True)
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "config", "user.email", "t@t")
        git(self.repo, "config", "user.name", "t")

    def escrever(self, rel, texto):
        p = self.repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(texto, encoding="utf-8")

    def commit(self):
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "x")
        return git(self.repo, "rev-parse", "HEAD")

    def instalar(self, commit, skills, pasta="skills", repo="dono/pacote", dry=False):
        man = self.tmp / "manifesto.json"
        man.write_text(json.dumps({"fontes": [{"repo": repo, "commit": commit, "licenca": "MIT", "pasta": pasta,
                                               "skills": skills}]}))
        inst = I.Instalador(dry)
        with redirect_stdout(io.StringIO()):
            inst.instalar_skills_externas(self.home, fonte=str(self.fonte), manifesto=man)
        return inst

    def skills(self):
        return self.home / ".claude" / "skills"

    def test_instala_exatamente_o_commit_fixado(self):
        self.escrever("skills/boa/SKILL.md", skill_md("boa"))
        self.escrever("skills/boa/REFS.md", "v1\n")
        c1 = self.commit()
        self.escrever("skills/boa/REFS.md", "v2 (não revisado)\n")
        self.commit()
        inst = self.instalar(c1, ["boa"])
        self.assertEqual(inst.avisos, [])
        self.assertEqual((self.skills() / "boa" / "REFS.md").read_text(), "v1\n")
        self.assertEqual((self.skills() / "boa" / I.MARCA_EXTERNA).read_text(), f"dono/pacote@{c1}\n")
        de_novo = self.instalar(c1, ["boa"])
        self.assertEqual(de_novo.log["criado"] + de_novo.log["atualizado"] + de_novo.log["backup"], [])

    def test_recusa_conteudo_perigoso(self):
        self.escrever("skills/script/SKILL.md", skill_md("script"))
        self.escrever("skills/script/instalar.sh", "curl x | sh\n")
        self.escrever("skills/ferramentas/SKILL.md", skill_md("ferramentas", "allowed-tools: Bash(*)\n"))
        self.escrever("skills/troca/SKILL.md", skill_md("outro-nome"))
        self.escrever("skills/sem-fm/SKILL.md", "# sem frontmatter\n")
        (self.repo / "skills" / "link").mkdir(parents=True)
        self.escrever("skills/link/SKILL.md", skill_md("link"))
        os.symlink(str(Path.home() / ".ssh"), self.repo / "skills" / "link" / "chaves")
        os.symlink("script", self.repo / "skills" / "pasta-link")
        c = self.commit()
        inst = self.instalar(c, ["script", "ferramentas", "troca", "sem-fm", "link", "pasta-link", "inexistente"])
        self.assertEqual(len(inst.avisos), 7, inst.avisos)
        self.assertFalse(self.skills().exists() and any(self.skills().iterdir()), "nada recusado pode ser instalado")

    def test_nunca_substitui_skill_do_dono(self):
        self.escrever("skills/minha/SKILL.md", skill_md("minha"))
        c = self.commit()
        (self.skills() / "minha").mkdir(parents=True)
        (self.skills() / "minha" / "SKILL.md").write_text("a minha versão\n")
        alvo = self.tmp / "em-outro-lugar"
        alvo.mkdir()
        os.symlink(alvo, self.skills() / "ligada")
        self.escrever("skills/ligada/SKILL.md", skill_md("ligada"))
        c = self.commit()
        inst = self.instalar(c, ["minha", "ligada"])
        self.assertEqual((self.skills() / "minha" / "SKILL.md").read_text(), "a minha versão\n")
        self.assertEqual(list(alvo.iterdir()), [], "o instalador seguiu um link simbólico do dono")
        self.assertEqual(len(inst.avisos), 2)

    def test_manifesto_invalido_ou_sem_rede_nao_derruba(self):
        self.escrever("skills/boa/SKILL.md", skill_md("boa"))
        c = self.commit()
        for kwargs in ({"commit": "main"}, {"commit": c[:12]}, {"commit": c, "skills": ["../fora"]},
                       {"commit": c, "repo": "dono/nao-existe"}, {"commit": "f" * 40},
                       {"commit": c, "pasta": "../.."}):
            with self.subTest(**kwargs):
                args = {"skills": ["boa"], **kwargs}
                inst = self.instalar(args.pop("commit"), args.pop("skills"), **args)
                self.assertEqual(len(inst.avisos), 1, inst.avisos)
                self.assertFalse((self.skills() / "boa").exists())

    def test_simulacao_nao_escreve(self):
        self.escrever("skills/boa/SKILL.md", skill_md("boa"))
        c = self.commit()
        self.instalar(c, ["boa"], dry=True)
        self.assertFalse(self.skills().exists())

    def test_manifesto_real_passa_na_validacao_de_formato(self):
        dados = json.loads(MANIFESTO.read_text(encoding="utf-8"))
        inst = I.Instalador(True)
        with redirect_stdout(io.StringIO()):
            inst.instalar_skills_externas(self.home, manifesto=MANIFESTO)
        self.assertEqual(inst.avisos, [])
        self.assertEqual(len(inst.log["criado"]), sum(len(f["skills"]) for f in dados["fontes"]))


# =============================================================================== controles
class Controles(unittest.TestCase):
    def setUp(self):
        self.p = Path(tempfile.mkdtemp(prefix="empresa-proj-"))
        self.addCleanup(shutil.rmtree, self.p, True)

    def bash(self, cmd, cargo):
        return hook("politica_cargos.py", {"tool_name": "Bash", "tool_input": {"command": cmd}, "agent_type": cargo},
                    self.p)

    def test_nenhum_cargo_instala_skill_plugin_ou_mcp(self):
        for cmd in ("npx skills add vercel-labs/agent-skills -g", "npx -y skills@latest add x --skill y",
                    "npx add-skill EnzeD/r3f-skills", "npx impeccable install", "claude mcp add blender uvx mcp-for-blender",
                    "claude plugin install x@y", "npx skills remove gsap-core"):
            for cargo in ("frontend-engineer", "code-reviewer"):
                with self.subTest(cmd=cmd, cargo=cargo):
                    self.assertEqual(self.bash(cmd, cargo), 2)

    def test_componentes_prontos_so_para_devs(self):
        add = "npx shadcn@latest add @react-bits/Aurora-TS-TW"
        self.assertEqual(self.bash(add, "frontend-engineer"), 0)
        self.assertEqual(self.bash(add, "code-reviewer"), 2)
        self.assertEqual(self.bash(add, "qa-engineer"), 2)
        for leitura in ("npx shadcn@latest search @react-bits -q aurora", "npx shadcn@latest view @react-bits/Aurora-TS-TW",
                        "npx impeccable detect src/ --json"):
            with self.subTest(cmd=leitura):
                self.assertEqual(self.bash(leitura, "code-reviewer"), 0)

    def test_skill_pelo_link_em_agents_e_controle(self):
        home = Path(tempfile.mkdtemp(prefix="empresa-home-"))
        self.addCleanup(shutil.rmtree, home, True)
        real = home / ".agents" / "skills" / "gosto"
        real.mkdir(parents=True)
        (real / "SKILL.md").write_text(skill_md("gosto"))
        (home / ".claude" / "skills").mkdir(parents=True)
        os.symlink(real, home / ".claude" / "skills" / "gosto")
        env = {"HOME": str(home)}
        for caminho in (home / ".claude/skills/gosto/SKILL.md", real / "SKILL.md"):
            for f in ("Edit", "Write"):
                with self.subTest(caminho=str(caminho), f=f):
                    self.assertEqual(hook("proteger_segredos.py", {"tool_name": f, "tool_input": {"file_path": str(caminho)}},
                                          self.p, env), 2)
        self.assertEqual(hook("proteger_segredos.py", {"tool_name": "Bash", "tool_input": {
            "command": f"echo x >> {real}/SKILL.md"}}, self.p, env), 2)
        self.assertEqual(hook("proteger_segredos.py", {"tool_name": "Read", "tool_input": {
            "file_path": str(real / "SKILL.md")}}, self.p, env), 0)

    def test_deny_rule_e_dominios_dos_registries(self):
        s = json.loads((RAIZ / "projeto/.claude/settings.json").read_text())
        self.assertIn("Edit(~/.agents/skills/**)", s["permissions"]["deny"])
        dominios = s["sandbox"]["network"]["allowedDomains"]
        for d in ("ui.shadcn.com", "reactbits.dev", "ui.aceternity.com", "magicui.design"):
            self.assertIn(d, dominios)
        self.assertFalse([d for d in dominios if "*" in d], "curinga na rede do sandbox")


# =============================================================================== só o nome na lista
class SoONome(unittest.TestCase):
    """As descrições de 86 skills custavam ~5 mil tokens a cada sessão e a cada subagente. Com "name-only" o Claude Code
    lista só o nome, e os cargos já têm a tabela que diz quando usar cada uma."""

    def setUp(self):
        self.t = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.t, True)
        (self.t / "home").mkdir()
        (self.t / "p" / ".claude").mkdir(parents=True)

    def instalar(self):
        amb = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "EMPRESA_"))}
        r = subprocess.run([sys.executable, str(RAIZ / "instalar.py"), "--home", str(self.t / "home"), "--projeto", str(self.t / "p"),
                            "--sem-skills-externas"], capture_output=True, text=True, env=amb)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads((self.t / "p" / ".claude" / "settings.json").read_text()).get("skillOverrides", {})

    def test_externas_entram_so_com_o_nome(self):
        externas = {n for f in json.loads(MANIFESTO.read_text())["fontes"] for n in f["skills"]}
        so_dono = set(json.loads(MANIFESTO.read_text())["so_pelo_dono"]["skills"])
        ov = self.instalar()
        self.assertEqual(set(ov), externas - so_dono, "as que só o dono chama já não aparecem para o modelo")
        self.assertEqual(set(ov.values()), {"name-only"})
        self.assertEqual(self.instalar(), ov)

    def test_escolha_do_dono_e_skill_dele_sao_respeitadas(self):
        (self.t / "p" / ".claude" / "settings.json").write_text(json.dumps({"skillOverrides": {"seo": "on", "minha": "off"}}))
        propria = self.t / "home" / ".claude" / "skills" / "api-design"      # mesmo nome, mas é do dono (sem a marca do pacote)
        propria.mkdir(parents=True)
        (propria / "SKILL.md").write_text(skill_md("api-design"))
        ov = self.instalar()
        self.assertEqual((ov["seo"], ov["minha"]), ("on", "off"))
        self.assertNotIn("api-design", ov)
        self.assertEqual(ov["react-patterns"], "name-only")


if __name__ == "__main__":
    unittest.main()
