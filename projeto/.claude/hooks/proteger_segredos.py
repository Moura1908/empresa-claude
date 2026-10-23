#!/usr/bin/env python3
"""Hook PreToolUse da empresa: segredos, arquivos de controle e ações irreversíveis.

Vale para a sessão principal e para todos os agentes. Camadas:
- Ferramentas de arquivo: bloqueia arquivos de segredo e arquivos de controle da empresa.
- Bash: bloqueia leitura de .env, alteração dos controles, destruição de dados/histórico,
  deploy/publicação e (para subagentes) push.

Isto é uma camada de defesa, não a única: deny rules de permissão e o sandbox do
Claude Code fazem a parte que um filtro de texto não consegue garantir.
Exit 2 = bloqueia. Qualquer erro interno também bloqueia (falha fechada).
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _empresa as E  # noqa: E402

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

ENV_TOKEN = re.compile(r"(?<![A-Za-z0-9_$])\.env(\.[A-Za-z0-9_.-]+)?(?![A-Za-z0-9_])")
ENV_TRUQUES = re.compile(r"\.en[?*\[]|\.e[\"'\\]+n|\.e\*|\.\[e\]|\benv\s*=\s*['\"]?\.env")

DESTRUTIVOS = [
    (re.compile(r"\bgit\b[^;&|]*\bpush\b[^;&|]*(\s--force(-with-lease)?\b|\s-[a-zA-Z]*f\b|\s\+[^\s]+)"),
     "force push reescreve o histórico remoto"),
    (re.compile(r"\bgit\b[^;&|]*\breset\b[^;&|]*--hard\b"), "git reset --hard descarta trabalho não commitado"),
    (re.compile(r"\bgit\b[^;&|]*\bclean\b[^;&|]*\s-[a-zA-Z]*f"), "git clean -f apaga arquivos não versionados"),
    (re.compile(r"\bgit\b[^;&|]*\bcheckout\b[^;&|]*\s(--\s+)?\.(\s|$)"), "git checkout . descarta todas as alterações"),
    (re.compile(r"\bgit\b[^;&|]*\brestore\b(?![^;&|]*--staged)[^;&|]*\s\.(\s|$)"), "git restore . descarta todas as alterações"),
    (re.compile(r"\bgit\b[^;&|]*\bbranch\b[^;&|]*\s-D\s+(main|master|develop|production|prod)\b"), "apagar branch principal"),
    (re.compile(r"\bfind\s+(\.|/|~|\$HOME)(\s|/)[^;&|]*(-delete|-exec\s+rm)"), "find apagando arquivos em massa"),
    (re.compile(r"\b(DROP|TRUNCATE)\s+(DATABASE|SCHEMA)\b", re.I), "DROP/TRUNCATE de banco ou schema é irreversível"),
    (re.compile(r"\bmkfs(\.\w+)?\b|\bdd\b[^;&|]*\bof=/dev/"), "comando que destrói disco"),
]

DEPLOY = [
    (re.compile(r"\b(vercel|netlify)\b[^;&|]*(--prod\b|\bdeploy\b|\bpromote\b)"), "deploy é ação humana"),
    (re.compile(r"\b(fly|flyctl)\b[^;&|]*\bdeploy\b"), "deploy é ação humana"),
    (re.compile(r"\brailway\b[^;&|]*\b(up|deploy)\b"), "deploy é ação humana"),
    (re.compile(r"\bterraform\b[^;&|]*\b(apply|destroy|import|taint)\b"), "alterar infraestrutura é ação humana"),
    (re.compile(r"\bpulumi\b[^;&|]*\b(up|destroy|import)\b"), "alterar infraestrutura é ação humana"),
    (re.compile(r"\bsupabase\b[^;&|]*\b(db\s+push|functions\s+deploy|secrets\s+set|migration\s+(up|repair))\b"),
     "alterar o Supabase remoto é ação humana"),
    (re.compile(r"\bsupabase\b[^;&|]*\b(db\s+reset)\b[^;&|]*--linked"), "resetar o banco remoto é ação humana"),
    (re.compile(r"\bkubectl\b[^;&|]*\b(apply|delete|rollout|scale|edit|patch|replace|create)\b"), "alterar cluster é ação humana"),
    (re.compile(r"\bhelm\b[^;&|]*\b(install|upgrade|uninstall|rollback)\b"), "alterar cluster é ação humana"),
    (re.compile(r"\b(npm|pnpm|yarn|bun)\b[^;&|]*\bpublish\b|\btwine\s+upload\b|\bcargo\s+publish\b|\bgem\s+push\b"),
     "publicar pacote é ação humana"),
    (re.compile(r"\bdocker\b[^;&|]*\bpush\b"), "publicar imagem é ação humana"),
    (re.compile(r"\bgh\b[^;&|]*\b(release\s+create|pr\s+merge|repo\s+delete|secret\s+set)\b"), "ação no GitHub remoto é humana"),
    (re.compile(r"\bwrangler\b[^;&|]*\b(deploy|publish|secret\s+put)\b"), "deploy é ação humana"),
]

ALVOS_PERIGOSOS = {"/", "/*", "~", "~/", "~/*", "$HOME", "$HOME/", "${HOME}", ".", "./", "..", "../", "*", "./*", ".*"}


def bloquear(motivo):
    print(f"Bloqueado pelas regras da empresa: {motivo}. "
          "Se for realmente necessário, peça ao dono do projeto para executar manualmente no terminal dele.",
          file=sys.stderr)
    return 2


def arquivo_segredo(caminho):
    nome = os.path.basename(caminho)
    if any(nome.endswith("." + s) for s in EXEMPLOS):
        return False
    return any(p.search(nome) for p in ARQUIVO_SEGREDO)


def inodes_de_controle(raiz):
    """(dispositivo, inode) de cada arquivo de controle, no projeto e em ~/.claude."""
    home = os.path.expanduser("~")
    bases = [os.path.join(raiz, c) for c in E.CONTROLE_PROJETO] + [os.path.join(home, c) for c in E.CONTROLE_HOME]
    ids = set()
    for b in bases:
        arquivos = [b] if os.path.isfile(b) else [os.path.join(p, a) for p, _, nomes in os.walk(b) for a in nomes]
        for a in arquivos:
            try:
                st = os.stat(a)
                ids.add((st.st_dev, st.st_ino))
            except OSError:
                continue
    return ids


def link_fisico_para_controle(caminho, raiz):
    """Um link físico (`ln .claude/hooks/x.py src/p.py`) faz a escrita em src/p.py alterar o hook."""
    try:
        st = os.stat(os.path.join(raiz, os.path.expanduser(caminho)))
    except OSError:
        return False
    return st.st_nlink > 1 and (st.st_dev, st.st_ino) in inodes_de_controle(raiz)


def le_env(cmd):
    for m in ENV_TOKEN.finditer(cmd):
        sufixo = (m.group(1) or "").lstrip(".")
        if not any(sufixo.endswith(s) for s in EXEMPLOS):
            return True
    return bool(ENV_TRUQUES.search(cmd))


def rm_perigoso(cmd):
    for sub in E.comandos(cmd):
        toks = E.palavras(sub)
        if not toks or os.path.basename(toks[0]) != "rm":
            continue
        flags = "".join(t.lstrip("-") for t in toks[1:] if t.startswith("-") and not t.startswith("--"))
        recursivo = "r" in flags.lower() or "--recursive" in toks
        alvos = [t for t in toks[1:] if not t.startswith("-")]
        if recursivo and any(a in ALVOS_PERIGOSOS or a.rstrip("/") in ("", "~") for a in alvos):
            return True
    return False


def checar_bash(cmd, cargo, raiz):
    if le_env(cmd):
        return bloquear("acesso a arquivo .env real pelo terminal (use .env.example para ver os nomes das variáveis)")
    if re.search(r"\bid_(rsa|dsa|ecdsa|ed25519)\b|\.ssh/|\.aws/credentials", cmd):
        return bloquear("acesso a chaves e credenciais pessoais")
    if E.menciona_controle(cmd, raiz) and E.motivo_escrita(cmd):
        return bloquear("alterar os controles da empresa (hooks, settings, regras, estado, agentes) — só o dono, à mão")
    if re.search(r"\bfluxo\.py\b[^;&|]*\baceitar", cmd):
        return bloquear("aceitar violação é decisão do dono, no terminal dele")
    if rm_perigoso(cmd):
        return bloquear("remoção recursiva de diretório raiz, home ou do projeto inteiro")
    for padrao, motivo in DESTRUTIVOS + DEPLOY:
        if padrao.search(cmd):
            return bloquear(motivo)
    if cargo and re.search(r"\bgit\b[^;&|]*\bpush\b", cmd):
        return bloquear("subagentes não fazem push; o Tech Lead faz, com pedido explícito do dono")
    return 0


def main():
    dados = json.load(sys.stdin)
    raiz = E.raiz_projeto(dados)
    cargo = dados.get("agent_type") or ""
    ferramenta = dados.get("tool_name", "")
    entrada = dados.get("tool_input") or {}

    if ferramenta == "Bash":
        return checar_bash(entrada.get("command", "") or "", cargo, raiz)

    caminho = entrada.get("file_path") or entrada.get("notebook_path") or entrada.get("path") or ""
    if not caminho:
        return 0
    if arquivo_segredo(caminho):
        return bloquear(f"o arquivo '{os.path.basename(caminho)}' pode conter segredos")
    if ferramenta in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        if E.eh_controle(caminho, raiz):
            return bloquear(f"'{caminho}' é um controle da empresa e não pode ser alterado por agentes")
        if link_fisico_para_controle(caminho, raiz):
            return bloquear(f"'{caminho}' é link físico de um controle da empresa; alterá-lo altera o controle")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as erro:  # falha fechada: na dúvida, bloqueia
        print(f"Hook de proteção falhou ({type(erro).__name__}: {erro}); ação bloqueada por segurança.", file=sys.stderr)
        sys.exit(2)
