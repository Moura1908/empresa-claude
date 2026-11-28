#!/usr/bin/env python3
"""Instalador da empresa de agentes para o Claude Code.

Uso:
  python3 instalar.py                          # agentes, skills e hooks globais em ~/.claude
  python3 instalar.py --projeto ~/meu-saas     # global + prepara o projeto
  python3 instalar.py --so-projeto ~/meu-saas  # só prepara o projeto
  python3 instalar.py --dry-run --projeto ~/meu-saas   # mostra o que faria, sem mudar nada
  python3 instalar.py --sem-skills-externas            # não baixa as skills de terceiros do manifesto

Opções do projeto:
  --sem-teams        não ativa agent teams
  --sem-sandbox      não liga o sandbox do sistema operacional (NÃO recomendado)
  --sandbox-estrito  também grava no seu ~/.claude/settings.json: comandos nunca rodam
                     fora do sandbox e o Claude Code não abre se o sandbox não puder rodar

Garantias:
- Nunca apaga nada. Arquivo existente com conteúdo diferente ganha backup
  (.bak-AAAAMMDD-HHMMSS) antes de ser substituído.
- Arquivos SEUS (EMPRESA.md, verificar.sh, templates de docs) nunca são sobrescritos.
- Arquivos DO PACOTE (hooks, SEGURANCA.md, PROTOCOLO.md, fluxo.py, BASELINE.md,
  modelos de segurança) são sempre atualizados — rodar de novo é o jeito de atualizar.
- settings.json é mesclado: suas regras e hooks continuam; os da empresa são
  acrescentados ou recebem os campos novos (ex.: onFailure) sem perder os seus.
- Skills de terceiros (global/skills-externas.json) vêm só do commit fixado no manifesto,
  só como texto e dados (.md, .txt, .json, .yaml, .sql, .csv), sem links simbólicos e sem
  campos que liberem ferramentas.
  Uma skill sua com o mesmo nome nunca é substituída.
"""
import argparse
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
GLOBAL = AQUI / "global"
PROJETO = AQUI / "projeto"
VERSAO = (AQUI / "VERSION").read_text().strip() if (AQUI / "VERSION").exists() else "?"
CARIMBO = datetime.now().strftime("%Y%m%d-%H%M%S")
IMPORTS = ["@.claude/EMPRESA.md", "@.claude/SEGURANCA.md", "@.claude/PROTOCOLO.md"]
GITIGNORE_LINHAS = [".claude/agent-memory-local/", ".claude/settings.local.json", ".claude/estado/"]
CLAUDE_MINIMO = (2, 1, 295)  # onFailure: "block" nos hooks

# arquivos de .claude/ do projeto: (nome, do_pacote, executavel)
ARQUIVOS_CLAUDE = [
    ("EMPRESA.md", False, False),
    ("SEGURANCA.md", True, False),
    ("PROTOCOLO.md", True, False),
    ("codex_delegar.py", True, True),
    ("fluxo.py", True, True),
    ("verificar.sh", False, True),
]
DOCS_DO_PACOTE = ("docs/security/BASELINE.md", "docs/security/templates/")
HOOKS_GLOBAIS = ("_empresa.py", "politica_cargos.py")  # usados pelo frontmatter dos agentes
MARCADOR_CODEX = "# empresa-codex: gerado por instalar.py — não edite à mão"
INICIO_CODEX = "<!-- empresa-codex:inicio -->"
FIM_CODEX = "<!-- empresa-codex:fim -->"

FERRAMENTAS = [
    ("gitleaks", "segredos no código e no histórico", "https://github.com/gitleaks/gitleaks#installing"),
    ("semgrep", "análise estática", "pipx install semgrep"),
    ("osv-scanner", "dependências vulneráveis", "https://google.github.io/osv-scanner/installation/"),
]
# skills de terceiros: baixadas no commit fixado, validadas e copiadas como texto
MANIFESTO_SKILLS = GLOBAL / "skills-externas.json"
FONTE_SKILLS = "https://github.com"
MARCA_EXTERNA = ".empresa-externa"  # dentro da pasta da skill: "<repo>@<commit>"; sem ela, a skill é sua
NOME_SKILL = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
NOME_REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
COMMIT = re.compile(r"^[0-9a-f]{40}$")
# texto e dados de referência; nada que o agente execute (.sh, .py, .js… ficam de fora)
EXTENSOES_SKILL = {".md", ".txt", ".json", ".yaml", ".yml", ".sql", ".csv"}
# campos descritivos; qualquer outro (ex.: allowed-tools, tools, hooks) é recusado
CHAVES_SKILL = {"name", "description", "license", "metadata", "disable-model-invocation", "origin", "author",
                "tags", "category", "version", "argument-hint"}

SANDBOX_ESTRITO = {"sandbox": {"enabled": True, "allowUnsandboxedCommands": False, "failIfUnavailable": True}}


class Instalador:
    def __init__(self, dry_run):
        self.dry = dry_run
        self.log = {"criado": [], "atualizado": [], "backup": [], "mantido": [], "igual": []}
        self.avisos = []

    def _anotar(self, tipo, caminho):
        self.log[tipo].append(str(caminho))

    def _backup(self, destino):
        backup = destino.with_name(f"{destino.name}.bak-{CARIMBO}")
        if not self.dry:
            shutil.copy2(destino, backup)
        self._anotar("backup", backup)

    def copiar(self, origem, destino, executavel=False, sobrescrever=True):
        if destino.exists():
            if destino.read_bytes() == origem.read_bytes():
                if executavel and not self.dry:
                    destino.chmod(destino.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
                self._anotar("igual", destino)
                return
            if not sobrescrever:
                self._anotar("mantido", destino)
                return
            self._backup(destino)
            tipo = "atualizado"
        else:
            tipo = "criado"
        if not self.dry:
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(origem, destino)
            if executavel:
                destino.chmod(destino.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        self._anotar(tipo, destino)

    def escrever_json(self, destino, dados, atual=None):
        texto = json.dumps(dados, indent=2, ensure_ascii=False) + "\n"
        if atual is not None:
            if dados == atual:
                self._anotar("igual", destino)
                return
            self._backup(destino)
        if not self.dry:
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_text(texto, encoding="utf-8")
        self._anotar("atualizado" if atual is not None else "criado", destino)

    def escrever_texto(self, destino, texto, tipo):
        if not self.dry:
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_text(texto, encoding="utf-8")
        self._anotar(tipo, destino)

    # ---------------------------------------------------------------- global
    def instalar_global(self, home):
        base = home / ".claude"
        for arq in sorted((GLOBAL / "agents").glob("*.md")):
            self.copiar(arq, base / "agents" / arq.name)
        for pasta in sorted(p for p in (GLOBAL / "skills").iterdir() if p.is_dir()):
            for arq in sorted(pasta.rglob("*")):
                if arq.is_file():
                    self.copiar(arq, base / "skills" / pasta.name / arq.relative_to(pasta))
        for nome in HOOKS_GLOBAIS:
            self.copiar(PROJETO / ".claude" / "hooks" / nome, base / "hooks" / "empresa" / nome, executavel=True)

    def instalar_codex_global(self, home):
        """Instala agentes Codex gerados, preservando arquivos TOML personalizados."""
        sys.path.insert(0, str(GLOBAL / "codex"))
        from gerar_agentes import gerar
        agentes = gerar(AQUI)
        destino = home / ".codex" / "agents"
        for nome, conteudo in agentes.items():
            arquivo = destino / nome
            if arquivo.exists() and MARCADOR_CODEX not in arquivo.read_text(encoding="utf-8"):
                self._anotar("mantido", arquivo)
                self.avisos.append(f"agente Codex personalizado mantido sem sobrescrever: {arquivo}")
                continue
            if arquivo.exists() and arquivo.read_text(encoding="utf-8") == conteudo:
                self._anotar("igual", arquivo)
                continue
            if arquivo.exists():
                self._backup(arquivo)
                tipo = "atualizado"
            else:
                tipo = "criado"
            if not self.dry:
                destino.mkdir(parents=True, exist_ok=True)
                arquivo.write_text(conteudo, encoding="utf-8")
            self._anotar(tipo, arquivo)

    def instalar_codex_projeto(self, raiz):
        """Mescla hooks do projeto e substitui apenas o bloco gerenciado em AGENTS.md."""
        hooks_origem = PROJETO / ".codex" / "hooks.json"
        hooks_destino = raiz / ".codex" / "hooks.json"
        novos = ler_json(hooks_origem)
        atual = ler_json(hooks_destino) if hooks_destino.exists() else {"hooks": {}}
        mesclado = mesclar_hooks_codex(atual, novos)
        if not hooks_destino.exists() or mesclado != atual:
            self.escrever_json(hooks_destino, mesclado, atual if hooks_destino.exists() else None)
        modelo = (GLOBAL / "codex" / "AGENTS.md").read_text(encoding="utf-8")
        bloco = modelo[modelo.index(INICIO_CODEX):modelo.index(FIM_CODEX) + len(FIM_CODEX)]
        agentes = raiz / "AGENTS.md"
        texto = agentes.read_text(encoding="utf-8") if agentes.exists() else ""
        if INICIO_CODEX in texto and FIM_CODEX in texto:
            atualizado = re.sub(re.escape(INICIO_CODEX) + r".*?" + re.escape(FIM_CODEX), bloco, texto, flags=re.S)
        else:
            atualizado = (texto.rstrip() + "\n\n" if texto.strip() else "") + bloco + "\n"
        if atualizado != texto:
            self.escrever_texto(agentes, atualizado, "atualizado" if agentes.exists() else "criado")
        else:
            self._anotar("igual", agentes)

    def sandbox_estrito(self, home):
        destino = home / ".claude" / "settings.json"
        atual = ler_json(destino) if destino.exists() else None
        novo = json.loads(json.dumps(atual or {}))
        sb = novo.setdefault("sandbox", {})
        for k, v in SANDBOX_ESTRITO["sandbox"].items():
            sb[k] = v
        self.escrever_json(destino, novo, atual)

    # ------------------------------------------------------- skills de terceiros
    def instalar_skills_externas(self, home, fonte=FONTE_SKILLS, manifesto=MANIFESTO_SKILLS):
        dados = json.loads(manifesto.read_text(encoding="utf-8"))
        base = home / ".claude" / "skills"
        for item in dados.get("fontes", []):
            repo, commit = item.get("repo", ""), item.get("commit", "")
            nomes = item.get("skills", [])
            if not NOME_REPO.match(repo) or not COMMIT.match(commit) or not all(NOME_SKILL.match(n) for n in nomes):
                self.avisos.append(f"skills externas: entrada inválida no manifesto ({repo or '?'}); ignorada.")
                continue
            if self.dry:
                for nome in nomes:
                    self._anotar("criado" if not (base / nome).exists() else "igual", base / nome)
                continue
            with tempfile.TemporaryDirectory(prefix="empresa-skills-") as tmp:
                pasta_rel = item.get("pasta", "skills").strip("/")
                erro = baixar_commit(fonte, repo, commit, Path(tmp), [f"{pasta_rel}/{n}" for n in nomes])
                if erro:
                    self.avisos.append(f"skills externas: não consegui baixar {repo}@{commit[:12]} ({erro}); "
                                       "as outras partes da instalação seguiram. Rode de novo com rede.")
                    continue
                raiz = Path(tmp).resolve()
                pasta = (raiz / item.get("pasta", "skills")).resolve()
                if raiz not in pasta.parents and pasta != raiz:
                    self.avisos.append(f"skills externas: pasta fora do repositório em {repo}; ignorada.")
                    continue
                for nome in nomes:
                    self._instalar_skill(pasta / nome, base / nome, nome, f"{repo}@{commit}")

    def _instalar_skill(self, origem, destino, nome, carimbo):
        motivo = validar_skill(origem, nome)
        if motivo:
            self.avisos.append(f"skill externa {nome} recusada: {motivo}.")
            return
        if destino.is_symlink() or (destino.exists() and not (destino / MARCA_EXTERNA).is_file()):
            self.avisos.append(f"já existe uma skill sua chamada {nome} em {destino}; ela foi mantida e a do "
                               "manifesto não foi instalada.")
            self._anotar("mantido", destino)
            return
        for arq in sorted(origem.rglob("*")):
            if arq.is_file():
                self.copiar(arq, destino / arq.relative_to(origem))
        marca = destino / MARCA_EXTERNA
        texto = carimbo + "\n"
        if marca.is_file() and marca.read_text(encoding="utf-8") == texto:
            return
        self.escrever_texto(marca, texto, "atualizado" if marca.exists() else "criado")

    def skills_recomendadas_ausentes(self, home, manifesto=MANIFESTO_SKILLS):
        dados = json.loads(manifesto.read_text(encoding="utf-8"))
        base = home / ".claude" / "skills"
        return [r for r in dados.get("recomendadas_a_parte", {}).get("skills", [])
                if not (base / r["skill"] / "SKILL.md").exists()]

    # --------------------------------------------------------------- projeto
    def instalar_projeto(self, raiz, com_teams, com_sandbox, com_codex=True):
        claude = raiz / ".claude"
        for arq in sorted((PROJETO / ".claude" / "hooks").glob("*.py")):
            if not com_codex and arq.name == "codex_adaptador.py":
                continue
            self.copiar(arq, claude / "hooks" / arq.name, executavel=True)
        for nome, do_pacote, executavel in ARQUIVOS_CLAUDE:
            if not com_codex and nome == "codex_delegar.py":
                continue
            self.copiar(PROJETO / ".claude" / nome, claude / nome, executavel=executavel, sobrescrever=do_pacote)
        self.mesclar_settings(claude / "settings.json", com_teams, com_sandbox)
        self.garantir_import(raiz / "CLAUDE.md", raiz.name)
        for arq in sorted((PROJETO / "docs").rglob("*")):
            if arq.is_file():
                rel = "docs/" + arq.relative_to(PROJETO / "docs").as_posix()
                do_pacote = any(rel == p or (p.endswith("/") and rel.startswith(p)) for p in DOCS_DO_PACOTE)
                self.copiar(arq, raiz / rel, sobrescrever=do_pacote)
        self.garantir_gitignore(raiz / ".gitignore")

    def mesclar_settings(self, destino, com_teams, com_sandbox):
        novo = json.loads((PROJETO / ".claude" / "settings.json").read_text(encoding="utf-8"))
        if not com_teams:
            novo.get("env", {}).pop("CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS", None)
            if not novo.get("env"):
                novo.pop("env", None)
        if not com_sandbox:
            novo.pop("sandbox", None)
        if not destino.exists():
            self.escrever_json(destino, novo)
            return
        atual = ler_json(destino)
        self.escrever_json(destino, mesclar(atual, novo), atual)

    def garantir_import(self, claude_md, nome):
        bloco = ("## Empresa de agentes\n"
                 "As regras da casa, o organograma, os comandos do projeto, as regras de segurança e o protocolo dos cargos estão em:\n"
                 + "\n".join(IMPORTS) + "\n")
        if not claude_md.exists():
            self.escrever_texto(claude_md, f"# {nome}\n\n{bloco}", "criado")
            return
        texto = claude_md.read_text(encoding="utf-8")
        linhas = texto.splitlines()
        presentes = [i for i in IMPORTS if i in linhas]
        if len(presentes) == len(IMPORTS):
            self._anotar("igual", claude_md)
            return
        if not presentes:
            novo = texto.rstrip("\n") + "\n\n" + bloco
        else:  # instalação antiga: acrescenta só o que falta, logo após o último import existente
            pos = max(linhas.index(i) for i in presentes) + 1
            novo = "\n".join(linhas[:pos] + [i for i in IMPORTS if i not in presentes] + linhas[pos:]) + "\n"
        self.escrever_texto(claude_md, novo, "atualizado")

    def garantir_gitignore(self, caminho):
        texto = caminho.read_text(encoding="utf-8") if caminho.exists() else ""
        faltam = [l for l in GITIGNORE_LINHAS if l not in texto.splitlines()]
        if not faltam:
            self._anotar("igual", caminho)
            return
        prefixo = (texto.rstrip("\n") + "\n\n") if texto else ""
        self.escrever_texto(caminho, prefixo + "# Empresa de agentes (Claude Code)\n" + "\n".join(faltam) + "\n",
                            "atualizado" if texto else "criado")

    def resumo(self):
        titulos = {"criado": "Criados", "atualizado": "Atualizados", "backup": "Backups feitos",
                   "mantido": "Mantidos (seus, não foram tocados)", "igual": "Já estavam iguais"}
        print("\n" + ("SIMULAÇÃO — nada foi alterado\n" if self.dry else ""))
        for tipo, titulo in titulos.items():
            itens = self.log[tipo]
            if itens:
                print(f"{titulo}: {len(itens)}")
                if tipo != "igual":
                    for i in itens:
                        print(f"  - {i}")


# ------------------------------------------------------------------ skills de terceiros
def baixar_commit(fonte, repo, commit, destino, caminhos=None):
    """Baixa exatamente `commit` de `repo` em `destino` e põe na pasta só `caminhos` (todos, se None).
    Clone parcial: baixa a árvore e só o conteúdo das pastas pedidas, então um repositório grande como o
    ECC (centenas de MB de docs) custa poucos MB. Retorna '' ou a descrição do erro."""
    if shutil.which("git") is None:
        return "git não encontrado"
    url = f"{fonte.rstrip('/')}/{repo}" + (".git" if fonte.startswith("https://") else "")
    env = {**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")}, "GIT_TERMINAL_PROMPT": "0"}
    git = ["git", "-C", str(destino), "-c", "advice.detachedHead=false", "-c", "core.symlinks=true"]
    passos = [["git", "init", "-q", str(destino)],
              git + ["remote", "add", "origem", url],
              git + ["fetch", "-q", "--depth", "1", "--filter=blob:none", "origem", commit]]
    # um caminho por vez: pasta que não existe no commit não derruba as outras (o validador diz o que faltou)
    passos += [git + ["checkout", "-q", "FETCH_HEAD", "--", c] for c in (caminhos or ["."])]
    for cmd in passos:
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=600, env=env)
        except (OSError, subprocess.TimeoutExpired) as e:
            return str(e)
        if r.returncode != 0:
            if cmd[-2] == "--" and "did not match" in r.stderr:
                continue
            return (r.stderr.strip().splitlines() or ["falha no git"])[-1]
    r = subprocess.run(git + ["rev-parse", "FETCH_HEAD"], capture_output=True, text=True, env=env)
    if r.stdout.strip() != commit:
        return "o commit baixado não é o do manifesto"
    return ""


def chaves_do_frontmatter(texto):
    """Chaves de primeiro nível do frontmatter YAML (sem depender do PyYAML) e o valor de `name`."""
    if not texto.startswith("---\n"):
        return None, None
    bloco = texto[4:].split("\n---", 1)
    if len(bloco) < 2:
        return None, None
    chaves, nome = set(), None
    for linha in bloco[0].splitlines():
        m = re.match(r"^([A-Za-z0-9_-]+):(.*)$", linha)
        if m:
            chaves.add(m.group(1))
            if m.group(1) == "name":
                nome = m.group(2).strip().strip("\"'")
    return chaves, nome


# caracteres invisíveis usados para esconder instrução de quem lê o arquivo (bidi, largura zero, tags Unicode)
# exceção única: largura zero logo antes de ``` (truque comum para mostrar uma cerca de código dentro de outra)
INVISIVEIS = re.compile("\u200b(?!```)|[\u200c\u200e\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\U000e0000-\U000e007f]"
                        "|(?<!^)\ufeff")


def validar_skill(pasta, nome):
    """'' se a pasta pode virar skill; senão, o motivo. Só texto, sem links, sem liberar ferramentas."""
    if not NOME_SKILL.match(nome):
        return "nome inválido"
    if pasta.is_symlink() or not pasta.is_dir():
        return "não existe no commit fixado (ou não é uma pasta)"
    for p in sorted(pasta.rglob("*")):
        rel = p.relative_to(pasta).as_posix()
        if p.is_symlink():
            return f"contém link simbólico ({rel})"
        if p.is_dir():
            continue
        if not p.is_file():
            return f"contém arquivo especial ({rel})"
        if p.suffix.lower() not in EXTENSOES_SKILL or p.name == MARCA_EXTERNA:
            return f"contém arquivo que não é texto permitido ({rel}); scripts não entram pelo manifesto"
        try:
            conteudo = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return f"arquivo que não é texto UTF-8 ({rel})"
        if INVISIVEIS.search(conteudo):
            return f"contém caractere invisível que pode esconder instrução ({rel})"
    skill_md = pasta / "SKILL.md"
    if not skill_md.is_file():
        return "sem SKILL.md"
    chaves, nome_fm = chaves_do_frontmatter(skill_md.read_text(encoding="utf-8", errors="replace"))
    if chaves is None:
        return "SKILL.md sem frontmatter"
    extras = chaves - CHAVES_SKILL
    if extras:
        return f"campo não permitido no SKILL.md ({', '.join(sorted(extras))})"
    if nome_fm != nome:
        return f"o SKILL.md se chama {nome_fm!r}, não {nome!r}"
    return ""


# ------------------------------------------------------------------ mesclagem do settings.json
def ler_json(caminho):
    try:
        return json.loads(caminho.read_text(encoding="utf-8"))
    except json.JSONDecodeError as erro:
        sys.exit(f"ERRO: {caminho} não é um JSON válido ({erro}). Corrija e rode de novo.")


def _uniao(lista_atual, lista_nova, chave=None):
    vistos = {(x.get(chave) if chave and isinstance(x, dict) else json.dumps(x, sort_keys=True)) for x in lista_atual}
    for item in lista_nova:
        k = item.get(chave) if chave and isinstance(item, dict) else json.dumps(item, sort_keys=True)
        if k not in vistos:
            lista_atual.append(item)
            vistos.add(k)


def mesclar(atual, novo):
    """Acrescenta o que é da empresa sem remover nem afrouxar o que já existe."""
    m = json.loads(json.dumps(atual))
    for k, v in novo.get("env", {}).items():
        m.setdefault("env", {}).setdefault(k, v)
    for tipo in ("allow", "deny", "ask"):
        _uniao(m.setdefault("permissions", {}).setdefault(tipo, []), novo.get("permissions", {}).get(tipo, []))
    if "sandbox" in novo:
        sb, nsb = m.setdefault("sandbox", {}), novo["sandbox"]
        _uniao(sb.setdefault("excludedCommands", []), nsb.get("excludedCommands", []))
        sb.setdefault("enabled", nsb.get("enabled", True))
        if "network" in nsb:
            _uniao(sb.setdefault("network", {}).setdefault("allowedDomains", []), nsb["network"].get("allowedDomains", []))
        for campo, chave in (("files", "path"), ("envVars", "name")):
            _uniao(sb.setdefault("credentials", {}).setdefault(campo, []), nsb.get("credentials", {}).get(campo, []), chave)
    hooks = m.setdefault("hooks", {})
    for evento, grupos in novo.get("hooks", {}).items():
        existentes = hooks.setdefault(evento, [])
        por_comando = {h.get("command"): h for g in existentes for h in g.get("hooks", [])}
        grupo_de = {h.get("command"): g for g in existentes for h in g.get("hooks", [])}
        for grupo in grupos:
            ja = [por_comando[h.get("command")] for h in grupo.get("hooks", []) if h.get("command") in por_comando]
            if ja:  # hook da empresa já instalado: recebe os campos novos (ex.: onFailure) sem perder os seus
                g_atual = grupo_de[ja[0].get("command")]
                if "matcher" in grupo and g_atual.get("matcher") is not None:  # só amplia (ex.: + NotebookEdit)
                    meus = g_atual["matcher"].split("|")
                    g_atual["matcher"] = "|".join(meus + [m for m in grupo["matcher"].split("|") if m not in meus])
                for h_novo in grupo.get("hooks", []):
                    h_atual = por_comando.get(h_novo.get("command"))
                    if h_atual is not None:
                        for k, v in h_novo.items():
                            h_atual.setdefault(k, v)
            else:
                existentes.append(json.loads(json.dumps(grupo)))
    return m


def mesclar_hooks_codex(atual, novo):
    """Une grupos e comandos de hooks Codex sem duplicar comandos instalados."""
    resultado = json.loads(json.dumps(atual))
    destino = resultado.setdefault("hooks", {})
    for evento, grupos in novo.get("hooks", {}).items():
        existentes = destino.setdefault(evento, [])
        comandos = {h.get("command") for g in existentes for h in g.get("hooks", [])}
        for grupo in grupos:
            hooks = [h for h in grupo.get("hooks", []) if h.get("command") not in comandos]
            if hooks:
                existentes.append({**grupo, "hooks": hooks})
                comandos.update(h.get("command") for h in hooks)
    return resultado


# ------------------------------------------------------------------ pré-requisitos
def versao_claude():
    exe = shutil.which("claude")
    if not exe:
        return None
    try:
        saida = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", saida)
    return tuple(int(x) for x in m.groups()) if m else None


def sandbox_aninhado_funciona():
    """O sandbox do Claude Code cria um namespace DENTRO do bwrap. Instalado não basta: testa de verdade.
    shortcut: é uma sonda equivalente, não o sandbox real do Claude Code; o teste em testes/test_real.py mede o real."""
    try:
        r = subprocess.run(["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--unshare-all",
                            "bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--unshare-user", "true"],
                           capture_output=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return r.returncode == 0


def avisos(com_sandbox, projeto):
    linhas = []
    if sys.version_info < (3, 8):
        linhas.append("python3 3.8 ou mais novo é necessário para os hooks.")
    v = versao_claude()
    if v is None:
        linhas.append("não encontrei o comando `claude`; confirme que o Claude Code está instalado e atualizado.")
    elif v < CLAUDE_MINIMO:
        linhas.append(f"seu Claude Code é {'.'.join(map(str, v))}; os hooks usam `onFailure: block`, que exige "
                      f"{'.'.join(map(str, CLAUDE_MINIMO))} ou mais novo. Atualize com `claude update`.")
    if projeto and com_sandbox and platform.system() == "Linux":
        faltam = [b for b in ("bwrap", "socat") if shutil.which(b) is None]
        if faltam:
            linhas.append(f"o sandbox precisa de {' e '.join(faltam)}: sudo apt-get install bubblewrap socat "
                          "(no Ubuntu 24.04+/Zorin 18, veja também a nota de AppArmor no README). "
                          "Sem eles, os comandos rodam SEM sandbox.")
        elif not sandbox_aninhado_funciona():
            linhas.append("o bubblewrap está instalado, mas o sandbox do Claude Code NÃO consegue iniciar aqui: ele cria "
                          "um namespace dentro do bwrap e o sistema nega (no Ubuntu 24.04+/Zorin 18, em geral o perfil "
                          "AppArmor `bwrap-userns-restrict`; confira com `journalctl -k | grep unpriv_bwrap`). "
                          "Enquanto isso, os comandos NÃO têm a proteção do sandbox. Veja a nota de AppArmor no README.")
    faltando = [f for f in FERRAMENTAS if shutil.which(f[0]) is None]
    for nome, para, como in faltando:
        linhas.append(f"scanner recomendado ausente — {nome} ({para}): {como}")
    return linhas


def main():
    p = argparse.ArgumentParser(description="Instala a empresa de agentes no Claude Code.")
    p.add_argument("--projeto", type=Path, help="pasta do projeto a preparar (além do global)")
    p.add_argument("--so-projeto", type=Path, help="prepara só o projeto, sem mexer no global")
    p.add_argument("--sem-teams", action="store_true", help="não ativa agent teams no projeto")
    p.add_argument("--sem-sandbox", action="store_true", help="não liga o sandbox (não recomendado)")
    p.add_argument("--sandbox-estrito", action="store_true", help="grava sandbox estrito no ~/.claude/settings.json")
    p.add_argument("--sem-skills-externas", action="store_true",
                   help="não baixa as skills de terceiros de global/skills-externas.json")
    p.add_argument("--sem-codex", action="store_true", help="não instala agentes e hooks nativos do Codex")
    p.add_argument("--dry-run", action="store_true", help="mostra o que faria, sem alterar nada")
    p.add_argument("--home", type=Path, default=Path.home(), help=argparse.SUPPRESS)
    p.add_argument("--fonte-skills", default=FONTE_SKILLS, help=argparse.SUPPRESS)  # testes: repositórios locais
    a = p.parse_args()

    if a.projeto and a.so_projeto:
        sys.exit("Use --projeto OU --so-projeto, não os dois.")
    if shutil.which("python3") is None:
        sys.exit("ERRO: 'python3' não está no PATH. Os hooks dependem dele e, como falham fechados, "
                 "sem python3 o Claude Code ficaria bloqueado.")

    print(f"Empresa de agentes {VERSAO}")
    inst = Instalador(a.dry_run)
    externas = not a.so_projeto and not a.sem_skills_externas and os.environ.get("EMPRESA_SKILLS_EXTERNAS", "1") != "0"
    if not a.so_projeto:
        inst.instalar_global(a.home)
        if not a.sem_codex:
            inst.instalar_codex_global(a.home)
    if externas:
        inst.instalar_skills_externas(a.home, a.fonte_skills)
    elif not (a.home / ".claude" / "hooks" / "empresa" / "politica_cargos.py").exists():
        print("AVISO: os agentes globais ainda não estão instalados; rode sem --so-projeto uma vez.")
    if a.sandbox_estrito:
        inst.sandbox_estrito(a.home)
    alvo = a.projeto or a.so_projeto
    if alvo:
        alvo = alvo.expanduser().resolve()
        if not alvo.is_dir():
            sys.exit(f"ERRO: a pasta do projeto não existe: {alvo}")
        inst.instalar_projeto(alvo, com_teams=not a.sem_teams, com_sandbox=not a.sem_sandbox,
                              com_codex=not a.sem_codex)
        if not a.sem_codex:
            inst.instalar_codex_projeto(alvo)
        print(f"Projeto: {alvo}")
    inst.resumo()
    if not a.sem_codex:
        plugin = a.home / ".claude/plugins/cache/openai-codex"
        if not plugin.exists():
            print("AVISO: plugin Codex para Claude Code ausente. Instale com: /plugin marketplace add openai/codex-plugin-cc; /plugin install codex@openai-codex; /codex:setup")
        if shutil.which("codex") is None:
            print("AVISO: comando codex ausente no PATH; instale o Codex CLI e autentique com `codex login`.")
        else:
            login = subprocess.run(["codex", "login", "status"], capture_output=True, text=True)
            if login.returncode:
                print("AVISO: Codex CLI não está autenticado; execute `codex login`.")
        if alvo:
            print("Para usar os hooks do Codex: abra `codex` na pasta, confie no projeto e aprove os hooks em `/hooks`. Sem aprovação, os hooks não rodam.")

    pend = inst.avisos + avisos(not a.sem_sandbox, bool(alvo))
    if externas and not a.dry_run:
        for r in inst.skills_recomendadas_ausentes(a.home):
            pend.append(f"skill recomendada ausente — {r['skill']}: {r['como']}")
    if pend:
        print("\nAtenção:")
        for l in pend:
            print(f"  - {l}")
    print("\nPróximos passos:")
    print("  1. Abra o Claude Code na pasta do projeto (reinicie se ele já estava aberto) e aceite a confiança da pasta.")
    print("  2. Rode /sandbox para conferir se o sandbox está ativo.")
    print("  3. Ajuste .claude/verificar.sh aos comandos reais do projeto (os agentes não podem editá-lo).")
    print("  4. Rode /kickoff (projeto novo) ou /kickoff adotar; num projeto que já existe, /auditoria-seguranca em seguida.")


if __name__ == "__main__":
    main()
