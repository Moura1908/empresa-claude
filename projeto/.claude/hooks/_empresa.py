"""Biblioteca comum dos hooks e do fluxo.py da empresa de agentes.

Nada aqui confia no que um agente declara: a identidade do agente vem do campo
`agent_type` que o próprio Claude Code coloca na entrada do hook, e o estado do
código é calculado a partir do git e do conteúdo dos arquivos.
"""
import fnmatch
import glob
import hashlib
import json
import os
import re
import shlex
import stat
import subprocess
import time

# ------------------------------------------------------------------ cargos
# área de escrita de cada cargo; cargos fora deste mapa (devs) podem escrever no código
AREA_POR_CARGO = {
    "product-manager": "docs",
    "architect": "docs",
    "security-architect": "docs",
    "code-reviewer": "reviews",
    "appsec-reviewer": "reviews",
    "sre-reviewer": "reviews",
    "qa-engineer": "testes",
    "tech-writer": "documentacao",
}
DEVS = {"backend-engineer", "frontend-engineer", "database-engineer", "devops-engineer", "observability-engineer"}
REVISORES = {"code-reviewer", "appsec-reviewer", "qa-engineer", "sre-reviewer"}

# relatórios que cada revisor pode criar em docs/reviews/
RELATORIOS_POR_CARGO = {
    "code-reviewer": r"-code\.md$",
    "appsec-reviewer": r"-(appsec|auditoria-acesso|auditoria-superficie)\.md$",
    "sre-reviewer": r"-(prr|auditoria-operacao)\.md$",
    "qa-engineer": r"-qa\.md$",
}
# documentos de planejamento que devs não escrevem (eles reportam bloqueios)
DOCS_PROIBIDOS_PARA_DEVS = ("docs/reviews/", "docs/security/", "docs/prd/", "docs/design/", "docs/adr/")

DOCS_RAIZ = {"README.md", "CHANGELOG.md", "CONTRIBUTING.md"}
MEMORIA = (".claude/agent-memory/", ".claude/agent-memory-local/")

PADROES_TESTE = [
    re.compile(r"(^|/)(tests?|__tests__|e2e|spec|specs|cypress|playwright)/"),
    re.compile(r"(^|/)test_[^/]+\.py$"),
    re.compile(r"(^|/)[^/]+_test\.(py|go|rb)$"),
    re.compile(r"\.(test|spec)\.[cm]?[jt]sx?$"),
    re.compile(r"(^|/)(conftest\.py|pytest\.ini|vitest\.config\.[cm]?[jt]s|jest\.config\.[cm]?[jt]s|playwright\.config\.[cm]?[jt]s)$"),
    re.compile(r"(^|/)supabase/tests/"),
]

# ------------------------------------------------------------------ arquivos de controle
# nenhum agente (nem a sessão principal) altera estes caminhos; só o dono, à mão, ou o instalador
CONTROLE_PROJETO = (
    ".claude/hooks/", ".claude/settings.json", ".claude/settings.local.json", ".claude/SEGURANCA.md",
    ".claude/PROTOCOLO.md", ".claude/fluxo.py", ".claude/verificar.sh", ".claude/estado/",
    ".claude/agents/", ".claude/skills/", "docs/security/BASELINE.md",
    # instruções carregadas em toda sessão e capacidades novas: só o dono
    ".claude/rules/", ".claude/commands/", ".claude/output-styles/", ".mcp.json",
    ".git/hooks/", ".husky/pre-commit",  # a conferência do commit (pre_commit.py) é chamada daqui
)
# ~/.agents/skills: o `npx skills add -g` grava lá e deixa links em ~/.claude/skills; o realpath cai lá
CONTROLE_HOME = (".claude/agents/", ".claude/skills/", ".claude/hooks/", ".claude/settings.json", ".agents/skills/",
                 ".claude/CLAUDE.md", ".claude/rules/", ".claude/commands/", ".claude/output-styles/",
                 ".claude/plugins/", ".claude.json")


def raiz_projeto(dados=None):
    dados = dados or {}
    return os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or dados.get("cwd") or os.getcwd())


def relativo(caminho, raiz):
    """Caminho relativo à raiz do projeto ('' se estiver fora dele)."""
    if not caminho:
        return ""
    absoluto = os.path.realpath(os.path.join(raiz, os.path.expanduser(caminho)))
    if absoluto == raiz or absoluto.startswith(raiz + os.sep):
        return os.path.relpath(absoluto, raiz).replace(os.sep, "/")
    return ""


def eh_teste(rel):
    return any(p.search(rel) for p in PADROES_TESTE)


def eh_controle(caminho, raiz):
    """True se o caminho for um arquivo de controle da empresa (projeto ou ~/.claude)."""
    rel = relativo(caminho, raiz)
    if rel and any(rel == c.rstrip("/") or rel.startswith(c) for c in CONTROLE_PROJETO):
        return True
    junto = os.path.join(raiz, os.path.expanduser(caminho))
    # o caminho real (link resolvido) e o literal (o link em si): ~/.claude/skills/x -> ~/outro/lugar continua controle
    for absoluto, home in ((os.path.realpath(junto), os.path.realpath(os.path.expanduser("~"))),
                           (os.path.normpath(junto), os.path.normpath(os.path.expanduser("~")))):
        if absoluto.startswith(home + os.sep):
            rel_home = os.path.relpath(absoluto, home).replace(os.sep, "/")
            if any(rel_home == c.rstrip("/") or rel_home.startswith(c) for c in CONTROLE_HOME):
                return True
    return False


def escrita_permitida(cargo, rel):
    """Regra de escrita por cargo. Retorna (permitido, motivo)."""
    if not rel:
        return False, "fora do projeto"
    if any(rel.startswith(m) for m in MEMORIA):
        return True, ""
    if rel == ".claude/EMPRESA.md":
        return False, "EMPRESA.md é do dono, como o CLAUDE.md"
    if cargo in DEVS:
        if any(rel.startswith(p) for p in DOCS_PROIBIDOS_PARA_DEVS):
            return False, "devs não escrevem PRD, design, ADR, threat model nem relatórios de revisão"
        return True, ""
    area = AREA_POR_CARGO.get(cargo)
    if area is None:
        return True, ""  # sessão principal ou cargo desconhecido: sem restrição de área
    if area == "docs":
        if rel.startswith("docs/reviews/"):
            return False, "relatórios de revisão são dos revisores"
        return rel.startswith("docs/"), "só pode escrever em docs/"
    if area == "documentacao":
        ok = (rel.startswith("docs/") and not rel.startswith(("docs/reviews/", "docs/security/"))) or rel in DOCS_RAIZ
        return ok, "só pode escrever em docs/, README.md, CHANGELOG.md e CONTRIBUTING.md"
    if area in ("reviews", "testes"):
        padrao = RELATORIOS_POR_CARGO.get(cargo)
        if rel.startswith("docs/reviews/"):
            nome_ok = padrao and re.search(padrao, rel)
            return bool(nome_ok), f"só pode criar relatórios do próprio cargo em docs/reviews/ (padrão {padrao})"
        if area == "testes" and eh_teste(rel):
            return True, ""
        return False, ("só pode escrever arquivos de teste e o próprio relatório" if area == "testes"
                       else "só pode escrever o próprio relatório em docs/reviews/")
    return False, "cargo sem área definida"


# ------------------------------------------------------------------ análise de comandos
SEPARADORES = re.compile(r"\|\||&&|;|\||\n|\$\(|`|\(|\)")
PREFIXOS_IGNORADOS = {"sudo", "command", "builtin", "exec", "nohup", "time", "xargs", "env", "nice", "timeout", "doas"}
CMDS_QUE_ESCREVEM = {"rm", "rmdir", "mv", "cp", "touch", "truncate", "shred", "chmod", "chown", "chgrp", "ln",
                     "install", "dd", "rsync", "unlink", "mkfifo", "patch", "scp"}
GIT_QUE_ESCREVE = {"commit", "add", "checkout", "switch", "restore", "reset", "stash", "apply", "am", "merge",
                   "rebase", "cherry-pick", "revert", "push", "tag", "clean", "rm", "mv", "pull", "fetch",
                   "worktree", "update-index", "update-ref", "config", "notes", "submodule", "gc", "prune"}
INSTALADORES = re.compile(r"\b(npm|pnpm|yarn|bun)\s+(i|install|add|ci|remove|rm|uninstall|update|up|upgrade|link|publish)\b"
                          r"|\b(pip3?|uv|poetry|pipx)\s+(install|add|remove|uninstall|sync|lock)\b"
                          r"|\bgo\s+(get|install)\b|\bcargo\s+(install|add)\b|\bapt(-get)?\s+install\b")
# config de lint/formatador e listas de ignore: afrouxar é o jeito mais barato de fazer o
# verificar.sh passar sem corrigir o código (ideia do config-protection do ECC). Criar a
# primeira vez é permitido; alterar um existente é decisão do dono.
CONFIG_QUALIDADE = re.compile(
    r"^(\.eslintrc(\.(js|cjs|mjs|json|ya?ml))?|eslint\.config(\.[\w-]+)?\.(js|mjs|cjs|ts|mts|cts)"
    r"|\.prettierrc(\.(js|cjs|mjs|json|ya?ml|toml))?|prettier\.config(\.[\w-]+)?\.(js|cjs|mjs|ts)"
    r"|\.?biome\.jsonc?|\.?ruff\.toml|\.shellcheckrc"
    r"|\.stylelintrc(\.(js|cjs|mjs|json|ya?ml))?|stylelint\.config(\.[\w-]+)?\.(js|cjs|mjs|ts|mts|cts)"
    r"|\.markdownlint(-cli2)?(\.(json|jsonc|ya?ml|cjs|mjs))?|\.markdownlintrc"
    r"|\.(eslint|prettier|stylelint|markdownlint)ignore|\.semgrepignore|\.gitleaksignore|\.gitleaks\.toml)$",
    re.IGNORECASE)


def eh_config_qualidade(caminho):
    """True se o nome do arquivo é config de lint/formatador/scanner ou lista de ignore deles."""
    return bool(CONFIG_QUALIDADE.match(os.path.basename(caminho or "")))


FAMILIAS_CONFIG = ("eslint", "prettier", "biome", "ruff", "stylelint", "markdownlint", "semgrep", "gitleaks", "shellcheck")


def familia_config(caminho):
    nome = os.path.basename(caminho or "").lower()
    return next((f for f in FAMILIAS_CONFIG if f in nome), "") if eh_config_qualidade(nome) else ""


def config_rival(caminho, raiz):
    """Config nova de uma ferramenta que já tem config na mesma pasta ou na raiz (ex.: eslint.config.mjs
    ao lado de um .eslintrc.json): a nova pode ter precedência e afrouxar as regras sem editar a antiga."""
    familia = familia_config(caminho)
    if not familia:
        return ""
    alvo = os.path.join(raiz, os.path.expanduser(caminho))
    for pasta in {os.path.dirname(os.path.abspath(alvo)), os.path.abspath(raiz)}:
        try:
            nomes = os.listdir(pasta)
        except OSError:
            continue
        for n in nomes:
            if familia_config(n) == familia and os.path.join(pasta, n) != os.path.abspath(alvo):
                return os.path.join(pasta, n)
    return ""


# package.json: scripts de verificação e config de lint embutida. Trocar "lint": "eslint ." por "echo ok"
# faz o verificar.sh passar se ele chama `npm run lint`.
SCRIPT_VERIFICACAO = re.compile(r"^(pre|post)?(lint|test|typecheck|type-check|check|build|format|verify|validate|ci)"
                                r"([:._-].*)?$")
CHAVES_PACKAGE = ("eslintConfig", "prettier", "stylelint", "jest", "vitest", "lint-staged", "husky")


def _partes_verificacao(texto):
    try:
        dados = json.loads(texto) if texto.strip() else {}
    except (ValueError, AttributeError):
        return None
    if not isinstance(dados, dict):
        return None
    scripts = dados.get("scripts") if isinstance(dados.get("scripts"), dict) else {}
    return ({k: v for k, v in scripts.items() if SCRIPT_VERIFICACAO.match(str(k))},
            {k: dados.get(k) for k in CHAVES_PACKAGE if k in dados})


def package_json_afrouxa(antes, depois):
    """True se a mudança altera scripts de verificação ou a config de lint/teste do package.json.
    JSON inválido depois da mudança também conta (não dá para provar que não afrouxou)."""
    a, d = _partes_verificacao(antes), _partes_verificacao(depois)
    if d is None:
        return True
    if a is None:
        return False
    return a != d


# geradores que gravam arquivos sem redirecionamento (componentes prontos, skills)
GERADORES = re.compile(r"\bshadcn(@[\w.-]+)?\s+(add|init|create|migrate|build)\b"
                       r"|\bskills(@[\w.-]+)?\s+(add|remove|rm|update|init)\b|\badd-skill\b"
                       r"|\bimpeccable(@[\w.-]+)?\s+install\b|\buipro\s+init\b")
# instalar/remover skill, plugin ou MCP muda o que os agentes sabem e podem: só o dono
INSTALA_CAPACIDADE = re.compile(r"\bskills(@[\w.-]+)?\s+(add|remove|rm|update|init)\b|\badd-skill\b"
                                r"|\bimpeccable(@[\w.-]+)?\s+install\b|\buipro\s+init\b"
                                r"|\bclaude\s+(plugin|plugins|mcp)\s+(add|install|remove|uninstall|marketplace|enable)\b"
                                r"|\bimg2threejs(@[\w.-]+)?\s+install\b")
ESCRITA_EM_SCRIPT = re.compile(
    r"open\([^)]*['\"][^'\"]*['\"]\s*,\s*['\"][wax+]"         # python open(..., 'w')
    r"|\.write_(text|bytes)\(|shutil\.(rmtree|move|copy)|os\.(remove|unlink|rename|replace|makedirs|rmdir)\("
    r"|(writeFile|appendFile|rmSync|unlinkSync|renameSync|copyFile|mkdirSync|rm)(Sync)?\("  # node fs
    r"|File\.write|IO\.write")


def comandos(cmd):
    """Divide um comando de shell em subcomandos (melhor esforço)."""
    return [p.strip() for p in SEPARADORES.split(cmd or "") if p and p.strip()]


def palavras(sub):
    try:
        toks = shlex.split(sub, posix=True)
    except ValueError:
        toks = sub.split()
    while toks and (toks[0] in PREFIXOS_IGNORADOS or re.match(r"^\w+=", toks[0]) or toks[0].startswith("-")):
        toks = toks[1:]
    return toks


def alvos_redirecionamento(cmd):
    alvos = []
    for m in re.finditer(r"(?:^|[^<>&0-9])(?:[0-9]|&)?(>>?|>\|)\s*([^\s;|&<>]+)", cmd or ""):
        alvo = m.group(2)
        if alvo.startswith("&"):
            continue
        alvos.append(alvo)
    return [a for a in alvos if a not in ("/dev/null", "/dev/stdout", "/dev/stderr")]


def sem_aspas(cmd):
    """Tira aspas e barras de escape: `npx "skills" add` e `npx sk\\ills add` viram `npx skills add`."""
    return re.sub(r"[\"'\\]", "", cmd or "")


def instala_capacidade(cmd):
    """True se o comando instala ou remove skill, plugin ou servidor MCP."""
    return bool(INSTALA_CAPACIDADE.search(sem_aspas(cmd)))


def motivo_escrita(cmd):
    """Se o comando altera arquivos/estado, devolve o motivo; senão ''. Melhor esforço."""
    if alvos_redirecionamento(cmd):
        return f"redirecionamento para arquivo ({', '.join(alvos_redirecionamento(cmd)[:3])})"
    for sub in comandos(cmd):
        toks = palavras(sub)
        if not toks:
            continue
        nome = os.path.basename(toks[0])
        if nome in CMDS_QUE_ESCREVEM:
            return f"comando que altera arquivos ({nome})"
        if nome == "tee" and any(t not in ("/dev/null",) and not t.startswith("-") for t in toks[1:]):
            return "tee para arquivo"
        if nome in ("sed", "perl", "ruby") and any(re.match(r"^-[a-zA-Z]*i", t) or t.startswith("--in-place") for t in toks[1:]):
            return f"edição no lugar ({nome} -i)"
        if nome == "git":
            resto = [t for t in toks[1:] if not t.startswith("-")]
            # git -C dir / -c k=v
            i = 1
            while i < len(toks) and toks[i] in ("-C", "-c", "--git-dir", "--work-tree"):
                i += 2
            resto = [t for t in toks[i:] if not t.startswith("-")]
            if resto and resto[0] in GIT_QUE_ESCREVE:
                if resto[0] == "stash" and len(resto) > 1 and resto[1] in ("list", "show"):
                    continue
                if resto[0] == "config" and ("--get" in toks or "--list" in toks or "-l" in toks):
                    continue
                return f"git {resto[0]} altera o repositório"
            if resto and resto[0] == "branch" and any(t in ("-d", "-D", "-m", "-M", "--delete") for t in toks):
                return "git branch altera o repositório"
        if nome == "find" and ("-delete" in toks or any(t in ("-exec", "-execdir") for t in toks)):
            return "find com -delete/-exec"
        if nome in ("curl", "wget") and any(t in ("-o", "-O", "--output", "--remote-name") or t.startswith("--output") for t in toks):
            return f"{nome} gravando arquivo"
    if INSTALADORES.search(cmd or ""):
        return "instalação/remoção de dependência"
    if GERADORES.search(sem_aspas(cmd)):
        return "gerador que grava arquivos (componentes ou skills)"
    if re.search(r"\b(python3?|node|deno|bun|ruby|perl)\b[^|;&]*\s-(c|e)\b", cmd or "") and ESCRITA_EM_SCRIPT.search(cmd or ""):
        return "script inline que escreve arquivos"
    return ""


CURINGAS = re.compile(r"[*?\[{$]")
SOB_CLAUDE = re.compile(r"(^|/)\.claude(/|$)")
# substituição de comando monta o caminho só na execução (`rm -rf $(echo .cl)aude/hooks`)
SUBSTITUICAO = re.compile(r"\$\(|`|\bprintf\s+-v\b")
LIMITE_CHAVES = 64
# `*`, `?` e `[` não casam nome com ponto inicial: sem um componente que comece com `.`, `~` ou `{`
# (fora `.` e `..`), o curinga nunca chega a .claude e o glob (realpath por arquivo casado) é dispensado
PODE_CHEGAR_A_OCULTO = re.compile(r"(^|/)(?!\.\.?(/|$))[.~{]")


def expandir_variaveis(cmd):
    """Troca $PWD, ${PWD} e $(pwd) por '.' (a pasta atual; `cd` é seguido em caminhos_citados) e $X e ${X}
    pelos valores atribuídos no próprio comando (X=valor). Melhor esforço."""
    cmd = re.sub(r"\$(?:\{PWD\}|PWD(?!\w))|\$\(\s*pwd\s*\)", ".", cmd or "")
    for nome, valor in re.findall(r"(?:^|[\s;&|(])([A-Za-z_]\w*)=([^\s;&|)]*)", cmd):
        valor = valor.strip("'\"")
        cmd = re.sub(r"\$(?:\{" + nome + r"\}|" + nome + r"(?!\w))", lambda _m, v=valor: v, cmd)
    return cmd


def expandir_chaves(tok):
    """Expansão de chaves do bash, também aninhada: `.clau{d,x}e` → ['.claude', '.clauxe'].
    Grupo sem vírgula no nível de cima (`{}`) fica literal.
    shortcut: para em LIMITE_CHAVES variantes; combinações maiores ficam para o sandbox."""
    nivel, ini = 0, 0
    for i, ch in enumerate(tok):
        if ch == "{":
            ini = i if nivel == 0 else ini
            nivel += 1
        elif ch == "}" and nivel:
            nivel -= 1
            if nivel:
                continue
            partes, profundidade, atual = [], 0, ""
            for c in tok[ini + 1:i]:
                if c == "," and not profundidade:
                    partes.append(atual)
                    atual = ""
                else:
                    profundidade += (c == "{") - (c == "}")
                    atual += c
            partes.append(atual)
            if len(partes) > 1:
                saida = []
                for parte in partes:
                    saida += expandir_chaves(tok[:ini] + parte + tok[i + 1:])
                    if len(saida) >= LIMITE_CHAVES:
                        break
                return saida[:LIMITE_CHAVES]
    return [tok]


def caminhos_citados(cmd):
    """Palavras e alvos de redirecionamento do comando, com variáveis locais e chaves expandidas.
    Depois de `cd`/`pushd`, e no `git -C dir`, os caminhos relativos passam a ser relativos a essa pasta."""
    pasta, saida = "", []
    for sub in comandos(expandir_variaveis(cmd)):
        toks = palavras(sub)
        nome = os.path.basename(toks[0]) if toks else ""
        aqui = os.path.join(pasta, toks[toks.index("-C") + 1]) if nome == "git" and "-C" in toks[:-1] else pasta
        for t in alvos_redirecionamento(sub) + [t.split("=", 1)[-1] if t.startswith("-") else t for t in toks]:
            for v in expandir_chaves(t):
                saida.append(os.path.join(aqui, v) if aqui and v and not v.startswith(("/", "~")) else v)
        if nome in ("cd", "pushd") and len(toks) > 1:
            pasta = os.path.join(pasta, toks[1])
    return [t for t in saida if t]


def resolve_em(tok, raiz, pertence):
    """True se `tok` (com curingas resolvidos como o shell faria, relativo à raiz) cair onde pertence() diz.
    Também resolve só a pasta (`.c*/hooks/novo.py`: o arquivo ainda não existe, a pasta sim)."""
    if not CURINGAS.search(tok) or not PODE_CHEGAR_A_OCULTO.search(tok):
        return pertence(tok)
    absoluto = os.path.join(raiz, os.path.expanduser(tok))
    achados = glob.glob(absoluto) + [os.path.join(d, os.path.basename(absoluto))
                                     for d in glob.glob(os.path.dirname(absoluto))]
    return any(pertence(a) for a in achados)


def menciona_controle(cmd, raiz):
    """True se o comando mencionar algum arquivo de controle da empresa: no texto literal (também depois de
    expandir variáveis do próprio comando), num caminho que resolve a controle (normalizado, por curinga, por
    chaves ou relativo a um `cd`), num caminho com curinga/variável sob .claude/, ou numa substituição de
    comando (`$(`, crase, `printf -v`) num texto com `.cl`. Melhor esforço; o sandbox é a garantia."""
    marcas = [c.rstrip("/") for c in CONTROLE_PROJETO] + ["~/.claude", "$HOME/.claude", "${HOME}/.claude",
                                                          os.path.expanduser("~/.claude")]
    texto = expandir_variaveis(cmd)
    if any(m in t for t in (cmd or "", texto) for m in marcas):
        return True
    if SUBSTITUICAO.search(texto) and re.search(r"\.cl", texto, re.I):
        return True
    for tok in caminhos_citados(cmd):
        if " " not in tok and CURINGAS.search(tok) and SOB_CLAUDE.search(tok):
            return True
        if resolve_em(tok, raiz, lambda c: eh_controle(c, raiz)):
            return True
    return False


# ------------------------------------------------------------------ git e estado do código
# `git commit` no texto de um comando, com opções globais antes (`-c nome="Fulano de Tal"`, `-C 'pasta'`).
# Filtro de texto é melhor esforço: alias, variável e script escapam dele. Quem fecha isso é o
# pre_commit.py, que o próprio git chama e que só aceita commit que este filtro viu e o portão liberou.
_ARG = r"""(?:[^\s"'\\]|\\.|"(?:[^"\\]|\\.)*"|'[^']*')+"""
COMMIT = re.compile(r"\bgit\b(?:\s+(?:-[cC]\s+" + _ARG + r"|--(?:git-dir|work-tree|namespace|config-env)\s+" + _ARG
                    + r"|--(?!(?:git-dir|work-tree|namespace|config-env)\s)[\w-]+(?:=" + _ARG + r")?|-[abd-zABD-Z]))*"
                    + r"\s+[\"']?commit\b", re.S)  # cada opção casa de um jeito só: sem isso o tempo explode


def git(raiz, *args, timeout=20):
    """(código, saída). Nome de arquivo e conteúdo podem não ser UTF-8: os bytes estranhos viram
    surrogates e voltam a ser os mesmos bytes em os.fsencode, em vez de derrubar o hook."""
    try:
        r = subprocess.run(["git", *args], cwd=raiz, capture_output=True, timeout=timeout)
        return r.returncode, r.stdout.decode("utf-8", "surrogateescape")
    except (OSError, subprocess.TimeoutExpired):
        return 1, ""


def git_nomes(raiz, *args):
    """Lista de arquivos de um comando git. Sempre com -z: sem ele o git escreve "src/p\\303\\241gina.tsx"
    para src/página.tsx, e o arquivo de verdade nunca é lido. Erro ou demora do git vira exceção (os hooks
    falham fechados): lista vazia por erro pareceria "nada mudou"."""
    rc, saida = git(raiz, "-c", "diff.relative=false", args[0], "-z", *args[1:])
    if rc != 0 and eh_repo(raiz):
        raise RuntimeError(f"git {args[0]} falhou (saída {rc})")
    return [n for n in saida.split("\0") if n] if rc == 0 else []


def eh_repo(raiz):
    return git(raiz, "rev-parse", "--is-inside-work-tree")[0] == 0


def branch_atual(raiz):
    """Nome da branch, também antes do primeiro commit; 'HEAD' se estiver solto de qualquer branch."""
    rc, out = git(raiz, "symbolic-ref", "--short", "-q", "HEAD")
    if rc == 0:
        return out.strip()
    return "HEAD" if git(raiz, "rev-parse", "--verify", "-q", "HEAD")[0] == 0 else ""


def slug_da_branch(raiz):
    m = re.match(r"^(?:feat|fix)/([\w.-]+)$", branch_atual(raiz))
    return m.group(1) if m else ""


def base(raiz):
    for ref in ("main", "master", "origin/main", "origin/master", "origin/HEAD", "trunk", "develop"):
        if git(raiz, "rev-parse", "--verify", "--quiet", ref)[0] == 0:
            rc, out = git(raiz, "merge-base", "HEAD", ref)
            if rc == 0 and out.strip():
                return out.strip()
    rc, out = git(raiz, "rev-parse", "HEAD")
    return out.strip() if rc == 0 else ""


def linha_pre_commit(raiz):
    """Linha de shell que chama o pre_commit.py deste projeto a partir do pre-commit do git. Só age no
    Claude Code; numa worktree sem .claude/ usa o do projeto principal; sem a empresa, não faz nada."""
    rel = os.path.relpath(os.path.join(os.path.realpath(raiz), ".claude", "hooks", "pre_commit.py"), topo_do_repo(raiz))
    return ('[ -z "${CLAUDECODE:-}" ] || { f=' + shlex.quote(rel.replace(os.sep, "/")) + '; [ -f "$f" ] || '
            'f="$(git rev-parse --git-common-dir)/../$f"; [ ! -f "$f" ] || python3 "$f"; } || exit 1')


def arquivo_pre_commit(raiz):
    """Onde o pre-commit deste repositório deve ser escrito. O husky aponta core.hooksPath para
    .husky/_ e chama o .husky/pre-commit, que é o arquivo do dono."""
    pasta = git(raiz, "rev-parse", "--git-path", "hooks")[1].rstrip("\n")
    pasta = os.path.normpath(os.path.join(raiz, pasta))
    if os.path.basename(pasta) == "_":
        pasta = os.path.dirname(pasta)
    return os.path.join(pasta, "pre-commit")


def linha_pre_commit_presente(raiz):
    marca = "f=" + linha_pre_commit(raiz).split("f=", 1)[1].split(";", 1)[0] + ";"
    try:
        with open(arquivo_pre_commit(raiz), encoding="utf-8", errors="replace") as f:
            return any(marca in l and not l.lstrip().startswith("#") for l in f)
    except OSError:
        return False


def pre_commit_instalado(raiz):
    """A linha está lá e o git consegue executar o hook. Não prova que ela é alcançada: um `exit 0` ou
    `exec` do dono antes dela a pula."""
    pasta = git(raiz, "rev-parse", "--git-path", "hooks")[1].rstrip("\n")
    return linha_pre_commit_presente(raiz) and os.access(os.path.join(raiz, pasta, "pre-commit"), os.X_OK)


def arquivos_alterados(raiz):
    """Arquivos alterados em relação à base (commitados na branch, no working tree e não rastreados),
    relativos à raiz do projeto. Num monorepo o projeto pode ser uma subpasta: o que mudou fora dela
    também vai no commit e aparece como ../outro/arquivo. Renomear conta como apagar e criar."""
    topo = topo_do_repo(raiz)
    b = base(raiz)
    nomes = set()
    if b:
        nomes |= set(git_nomes(topo, "diff", "--name-only", "--no-renames", b))
    else:  # antes do primeiro commit, tudo é novo
        nomes |= set(git_nomes(topo, "ls-files"))
    nomes |= {n for n in git_nomes(topo, "ls-files", "--others", "--exclude-standard") if not _marcador(os.path.join(topo, n))}
    return sorted(do_topo(raiz, topo, [n for n in nomes if not _especial(os.path.join(topo, n))]))


def _especial(caminho):
    """True para dispositivo, FIFO e socket. O sandbox do Claude Code monta /dev/null sobre nomes protegidos
    que não existem (.bashrc, .idea, .mcp.json…) e sobre arquivos que ele não deixa ler (.env.test, *.pem), e o
    git os lista como novos ou alterados. Contá-los faria o fluxo.py e o pre_commit.py, que rodam lá dentro,
    verem um código diferente do que os hooks registraram."""
    try:
        modo = os.lstat(caminho).st_mode
    except OSError:
        return False
    return not (stat.S_ISREG(modo) or stat.S_ISLNK(modo) or stat.S_ISDIR(modo))


def _marcador(caminho):
    """True para o arquivo vazio e somente leitura (0444) que o bubblewrap cria no disco como ponto de montagem de
    cada nome protegido que não existe. Ele aparece só enquanto um comando roda no sandbox, e os hooks, que rodam
    fora, o veem: com revisores em paralelo, um levava a culpa por ".bashrc". Vazio, não há o que revisar nele."""
    try:
        st = os.lstat(caminho)
    except OSError:
        return True  # sumiu entre a lista e agora: também era temporário
    return stat.S_ISREG(st.st_mode) and st.st_size == 0 and stat.S_IMODE(st.st_mode) == 0o444


def topo_do_repo(raiz):
    rc, out = git(raiz, "rev-parse", "--show-toplevel")
    return os.path.realpath(out.rstrip("\n")) if rc == 0 and out.strip() else raiz


def do_topo(raiz, topo, nomes):
    """Nomes relativos ao topo do repositório → relativos à raiz do projeto."""
    if topo == os.path.realpath(raiz):
        return list(nomes)
    return [os.path.relpath(os.path.join(topo, n), os.path.realpath(raiz)).replace(os.sep, "/") for n in nomes]


EXEMPLOS = ("example", "sample", "template", "dist")
ARQUIVO_SEGREDO = [
    re.compile(r"^\.env$"),
    re.compile(r"^\.env\.[^/]+$"),
    re.compile(r"\.(pem|key|p12|pfx|jks|keystore)$", re.I),
    re.compile(r"^id_(rsa|dsa|ecdsa|ed25519)(\.pub)?$"),
    re.compile(r"^(credentials|secrets?)\.(json|ya?ml|toml)$", re.I),
    re.compile(r"^service[-_]?account.*\.json$", re.I),
    re.compile(r"^\.npmrc$|^\.pypirc$|^\.netrc$"),
    re.compile(r"^\.envrc$|^\.dev\.vars$"),  # direnv e wrangler
    re.compile(r"^(?!.*\b(example|sample|template)\b).+\.tfvars(\.json)?$", re.I),  # terraform
]


def arquivo_segredo(caminho):
    """True se o nome é de arquivo de segredo: nenhum agente o lê (proteger_segredos.py, deny rules)."""
    nome = os.path.basename(caminho)
    if any(nome.endswith("." + s) for s in EXEMPLOS):
        return False
    return any(p.search(nome) for p in ARQUIVO_SEGREDO)


# gerado ao rodar testes: não conta como violação de cargo. Continua na impressão digital, para ninguém
# esconder código numa pasta dessas; se incomodar, ponha no .gitignore
SAIDA_DE_TESTE = re.compile(r"(^|/)(coverage|htmlcov|test-results|playwright-report|\.nyc_output|\.pytest_cache|__pycache__)/"
                            r"|(^|/)\.coverage$")


def fora_do_hash(rel, escopo):
    if rel.startswith(("docs/", ".claude/")) or rel.endswith(".md"):
        return True
    if escopo == "codigo" and eh_teste(rel):
        return True
    return False


def _hash_arquivo(caminho):
    """O que o git gravaria: conteúdo e permissão de execução, destino do link simbólico, commit do submódulo."""
    try:
        modo = os.lstat(caminho).st_mode
        if stat.S_ISLNK(modo):
            return "link:" + hashlib.sha256(os.fsencode(os.readlink(caminho))).hexdigest()
        if stat.S_ISDIR(modo):
            limpo = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
            r = subprocess.run(["git", "rev-parse", "--show-toplevel", "HEAD"], cwd=caminho, capture_output=True,
                               timeout=20, env=limpo)
            topo, _, head = r.stdout.rstrip(b"\n").rpartition(b"\n")
            # submódulo não inicializado: quem responde é o projeto de fora, e o HEAD dele não interessa
            return "repo:" + (head.decode("ascii", "replace") if os.path.realpath(os.fsdecode(topo) or "/")
                              == os.path.realpath(caminho) else "")
        if not stat.S_ISREG(modo):
            return "ILEGIVEL"
        with open(caminho, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest() + ("x" if modo & stat.S_IXUSR else "")
    except (FileNotFoundError, NotADirectoryError):
        return "APAGADO"
    except (OSError, subprocess.TimeoutExpired):
        return "ILEGIVEL"


def instantaneo(raiz):
    """{arquivo: hash} de tudo que difere da base. Usado para detectar quem alterou o quê.
    Os registros dos próprios hooks (.claude/estado/) nunca contam."""
    return {rel: _hash_arquivo(os.path.join(raiz, rel)) for rel in arquivos_alterados(raiz)
            if not rel.startswith(".claude/estado/")}


def hash_estado(raiz, escopo="codigo"):
    """Impressão digital do código revisável. escopo 'codigo' ignora testes; 'tudo' inclui testes.
    Docs, .md e .claude/ nunca entram: mudar documentação não invalida revisão de código. Arquivos de segredo
    também não: nem os revisores nem o sandbox podem lê-los (se um deles vai no commit, o portão avisa o dono)."""
    h = hashlib.sha256()
    h.update(base(raiz).encode())
    for rel in arquivos_alterados(raiz):
        if fora_do_hash(rel, escopo) or arquivo_segredo(rel):
            continue
        h.update(rel.encode("utf-8", "surrogateescape") + b"\0" + _hash_arquivo(os.path.join(raiz, rel)).encode() + b"\n")
    return h.hexdigest()[:16]


# ------------------------------------------------------------------ registros (.claude/estado)
def dir_estado(raiz):
    d = os.path.join(raiz, ".claude", "estado")
    os.makedirs(d, exist_ok=True)
    return d


def anexar(raiz, arquivo, registro):
    registro = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), **registro}
    linha = json.dumps(registro, ensure_ascii=False)
    try:
        linha.encode("utf-8")
    except UnicodeEncodeError:  # nome de arquivo que não é UTF-8: escapado, e volta igual no json.loads
        linha = json.dumps(registro)
    with open(os.path.join(dir_estado(raiz), arquivo), "a", encoding="utf-8") as f:
        f.write(linha + "\n")


def ler(raiz, arquivo):
    caminho = os.path.join(raiz, ".claude", "estado", arquivo)
    if not os.path.exists(caminho):
        return []
    saida = []
    with open(caminho, encoding="utf-8") as f:
        for linha in f:
            try:
                saida.append(json.loads(linha))
            except json.JSONDecodeError:
                continue
    return saida


# ------------------------------------------------------------------ contrato de resultado
BLOCO = re.compile(r"<!--\s*empresa:resultado\s*(\{.*?\})\s*-->", re.S)


def extrair_resultado(texto):
    """Devolve (dados, erro). O bloco é JSON dentro de <!-- empresa:resultado ... -->."""
    achados = BLOCO.findall(texto or "")
    if not achados:
        return None, "faltou o bloco <!-- empresa:resultado {...} --> no relatório final"
    try:
        dados = json.loads(achados[-1])
    except json.JSONDecodeError as e:
        return None, f"o bloco empresa:resultado não é JSON válido ({e})"
    return dados, ""


def relatorio_existe(raiz, rel, cargo=""):
    """True se o relatório citado é um arquivo dentro de docs/reviews/, e não o README nem o de outro cargo."""
    if not isinstance(rel, str) or not rel:
        return False
    caminho = relativo(rel, raiz)
    if caminho == "docs/reviews/README.md" or any(
            c != cargo and re.search(p, caminho) for c, p in RELATORIOS_POR_CARGO.items()):
        return False
    return caminho.startswith("docs/reviews/") and os.path.isfile(os.path.join(raiz, caminho))


def validar_resultado(cargo, dados):
    """Regras objetivas de consistência do veredito. Devolve lista de problemas."""
    if not isinstance(dados, dict):
        return ["o bloco empresa:resultado precisa ser um objeto JSON"]
    inteiro = lambda n: isinstance(n, int) and not isinstance(n, bool)  # noqa: E731  (False é int em Python)
    problemas = []
    veredito = str(dados.get("veredito", "")).upper()
    if veredito not in ("APROVADO", "REPROVADO"):
        problemas.append("veredito deve ser APROVADO ou REPROVADO")
    abertos = dados.get("abertos")
    if not isinstance(abertos, dict) or not all(
            inteiro(abertos.get(k)) and abertos[k] >= 0 for k in ("critico", "alto", "medio", "baixo")):
        problemas.append("'abertos' precisa ter os inteiros critico, alto, medio e baixo, de zero para cima")
        abertos = {}
    evid = dados.get("evidencias")
    if not isinstance(evid, list) or not evid or not all(
            isinstance(e, dict) and isinstance(e.get("comando"), str) and e["comando"].strip() and inteiro(e.get("saida"))
            for e in evid):
        problemas.append("'evidencias' precisa listar os comandos executados com o código de saída (comando, saida)")
        evid = []
    if veredito == "APROVADO" and abertos:
        if abertos.get("critico", 0) or abertos.get("alto", 0):
            problemas.append("APROVADO com achado CRÍTICO ou ALTO aberto é inconsistente")
        if cargo == "appsec-reviewer" and abertos.get("medio", 0):
            problemas.append("nesta empresa, MÉDIO de segurança bloqueia: APROVADO com MÉDIO aberto é inconsistente")
        if cargo == "qa-engineer" and any(e.get("saida") != 0 for e in evid):
            problemas.append("QA não pode aprovar com comando de teste falhando nas evidências")
    rel = dados.get("relatorio")
    if not rel or not isinstance(rel, str):
        problemas.append("'relatorio' precisa apontar o arquivo do relatório em docs/reviews/")
    return problemas


# ------------------------------------------------------------------ prontidão para commit
# comparados com o nome em minúsculas: escreva os padrões em minúsculas
PADROES_SENSIVEIS = [
    "*auth*", "*login*", "*session*", "*middleware*", "*permission*", "*role*", "*tenant*", "*policy*", "*polic*",
    "*api/*", "*routes/*", "*route.*", "*controller*", "*handler*", "*actions*", "*server*",
    "*.sql", "*migration*", "supabase/*", "prisma/*", "*schema*",
    "*payment*", "*pagamento*", "*checkout*", "*stripe*", "*webhook*", "*billing*", "*upload*", "*storage*",
    ".github/workflows/*", "*dockerfile*", "docker-compose*", "*.tf", "infra/*", "*nginx*", "*vercel.json", "*netlify.toml",
    "next.config.*", "*.env.example", "*crypto*", "*token*", "*secret*",
]


def arquivos_sensiveis(raiz):
    return [rel for rel in arquivos_alterados(raiz)
            if not fora_do_hash(rel, "tudo") and any(fnmatch.fnmatch(rel.lower(), p) for p in PADROES_SENSIVEIS)]


def cargos_exigidos(raiz, slug):
    exigidos = ["code-reviewer", "qa-engineer"]
    if os.path.exists(os.path.join(raiz, "docs", "security", f"{slug}.md")) or arquivos_sensiveis(raiz):
        exigidos.append("appsec-reviewer")
    if os.path.exists(os.path.join(raiz, "docs", "design", f"{slug}.md")):
        exigidos.append("sre-reviewer")
    return exigidos


# ------------------------------------------------------------------ aprovações do dono (portões 🚦)
DOCS_DA_ETAPA = {"prd": ("prd",), "design": ("design", "security"), "commit": ()}


def _docs(slug, etapa):
    return [f"docs/{pasta}/{slug}.md" for pasta in DOCS_DA_ETAPA["prd" if etapa == "enxuto" else etapa]]


def docs_ausentes(raiz, slug, etapa):
    return [d for d in _docs(slug, etapa) if not os.path.isfile(os.path.join(raiz, d))]


def _aprovado_agora(raiz, slug, etapa):
    """Impressão digital do que está sendo aprovado: os documentos da etapa ou, no commit, o código."""
    if etapa == "commit":
        return {"codigo": hash_estado(raiz, "tudo")}
    return {d: _hash_arquivo(os.path.join(raiz, d)) for d in _docs(slug, etapa)}


def registrar_aprovacao(raiz, slug, etapa, aprovado, resposta, via):
    anexar(raiz, "aprovacoes.jsonl", {
        "slug": slug, "etapa": "prd" if etapa == "enxuto" else etapa, "modo": "enxuto" if etapa == "enxuto" else "completo",
        "aprovado": bool(aprovado), "resposta": resposta[:200], "via": via, "hashes": _aprovado_agora(raiz, slug, etapa)})


def registrar_pergunta(raiz, slug, etapa):
    anexar(raiz, "perguntas.jsonl", {"slug": slug, "etapa": etapa, "hashes": _aprovado_agora(raiz, slug, etapa)})


def mudou_com_a_pergunta_aberta(raiz, slug, etapa):
    """Compara com o que havia quando a pergunta apareceu. Sem esse registro (settings antigo), não há o que comparar."""
    r = next((r for r in reversed(ler(raiz, "perguntas.jsonl")) if (r.get("slug"), r.get("etapa")) == (slug, etapa)), None)
    return bool(r) and r.get("hashes") != _aprovado_agora(raiz, slug, etapa)


def ultima_aprovacao(raiz, slug, etapa):
    return next((r for r in reversed(ler(raiz, "aprovacoes.jsonl")) if (r.get("slug"), r.get("etapa")) == (slug, etapa)), None)


def situacao_aprovacao(raiz, slug, etapa):
    """'falta' (nunca aprovado, ou a última resposta foi não) | 'mudou' (o aprovado foi editado depois) | 'ok'."""
    r = ultima_aprovacao(raiz, slug, etapa)
    if not r or not r.get("aprovado"):
        return "falta"
    return "ok" if r.get("hashes") == _aprovado_agora(raiz, slug, etapa) else "mudou"


def recusa_do_commit(raiz):
    """Motivo se a última resposta do dono à pergunta do commit desta feature foi não."""
    slug = slug_da_branch(raiz)
    r = ultima_aprovacao(raiz, slug, "commit") if slug else None
    if not r or r.get("aprovado"):
        return ""
    resposta = f" (resposta: {r['resposta']})" if r.get("resposta") else ""
    return (f"o dono recusou este commit{resposta}. Trate o motivo e faça de novo a pergunta com a marca "
            f"[aprovar:commit:{slug}]")


def etapa_do_plano(raiz, slug):
    """A aprovação que autoriza escrever código: a do design, se ele existe; no modo enxuto, a do mini-PRD."""
    return "design" if os.path.exists(os.path.join(raiz, "docs", "design", f"{slug}.md")) else "prd"


def no_pipeline(raiz):
    """True se a branch é feat/<slug> ou fix/<slug> e o PRD existe: é quando as revisões são exigidas."""
    slug = slug_da_branch(raiz)
    return bool(slug) and os.path.exists(os.path.join(raiz, "docs", "prd", f"{slug}.md"))


def checar_prontidao(raiz):
    """Lista de pendências que impedem o commit (vazia = pronto). As revisões só são exigidas em branches
    feat/<slug> ou fix/<slug> que tenham PRD; fora do pipeline, só as violações abertas contam (e o portão avisa)."""
    pendencias = []
    for v in violacoes_abertas(raiz):
        pendencias.append(f"violação de cargo aberta #{v['id']}: {v['cargo']} alterou {', '.join(v['arquivos'][:3])} "
                          "(o dono revisa e roda `python3 .claude/fluxo.py aceitar-violacao "
                          f"{v['id']}` no próprio terminal)")
    slug = slug_da_branch(raiz)
    if not no_pipeline(raiz):
        return pendencias
    registros = [r for r in ler(raiz, "resultados.jsonl") if r.get("slug") == slug]
    for cargo in cargos_exigidos(raiz, slug):
        do_cargo = [r for r in registros if r.get("cargo") == cargo]
        if not do_cargo:
            pendencias.append(f"falta revisão registrada de {cargo}")
            continue
        ultimo = do_cargo[-1]
        escopo = ultimo.get("escopo", "codigo")
        if not ultimo.get("contrato_ok"):
            pendencias.append(f"{cargo}: o último resultado não cumpriu o contrato ({'; '.join(ultimo.get('problemas', []))})")
        elif ultimo.get("veredito") != "APROVADO":
            pendencias.append(f"{cargo}: último veredito é {ultimo.get('veredito')}")
        elif not ultimo.get("hash"):
            pendencias.append(f"{cargo}: a revisão não tem o registro de início, então não dá para saber qual código "
                              "ela leu; é preciso revisar de novo")
        elif ultimo.get("mudou_durante") and ultimo.get("hash") != hash_estado(raiz, escopo):
            pendencias.append(f"{cargo}: o código mudou durante a revisão; espere os devs terminarem e revise de novo")
        elif ultimo.get("hash") != hash_estado(raiz, escopo):
            pendencias.append(f"{cargo}: o código mudou depois da revisão (hash {ultimo.get('hash')} ≠ "
                              f"{hash_estado(raiz, escopo)}); é preciso revisar de novo")
    return pendencias


def violacoes_abertas(raiz):
    aceitas = {r.get("id") for r in ler(raiz, "violacoes-aceitas.jsonl")}
    return [v for v in ler(raiz, "violacoes.jsonl") if v.get("id") not in aceitas]
