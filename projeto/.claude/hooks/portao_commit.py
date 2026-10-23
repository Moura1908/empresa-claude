#!/usr/bin/env python3
"""Hook PreToolUse (Bash) da empresa: portão objetivo de commit.

Antes de qualquer `git commit` feito pelo Claude:
1. Subagentes não commitam (só a sessão principal, depois da aprovação do dono).
2. Violação de cargo aberta bloqueia.
3. Em branch feat/<slug> ou fix/<slug> com PRD: exige revisões registradas pelo
   hook registrar_subagente.py (code-reviewer, qa-engineer e, quando aplicável,
   appsec-reviewer e sre-reviewer), com contrato cumprido, veredito APROVADO e
   código idêntico ao revisado.
4. Roda .claude/verificar.sh (testes, lint, segredos), se existir, com o ambiente
   sem tokens e isolado com bubblewrap: sistema somente leitura, projeto gravável
   exceto .claude/ e .git/, credenciais escondidas e sem rede. Falhou, bloqueia.
   Se o verificar.sh alterar arquivos do projeto (que o `git add` levaria ao
   commit sem revisão), bloqueia também. Sem bubblewrap (macOS, AppArmor restrito),
   roda sem isolamento e avisa o dono.

Para desligar numa emergência, o DONO inicia o Claude Code com
EMPRESA_PORTAO_COMMIT=0 (um agente não consegue mudar o ambiente do hook). Para
liberar a rede ao verificar.sh, o dono inicia com EMPRESA_VERIFICAR_REDE=1.
Commits feitos por você no seu terminal não passam por aqui.
"""
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _empresa as E  # noqa: E402

COMMIT = re.compile(r"\bgit\b(?:\s+(?:-[cC]\s+\S+|--[\w-]+(?:=\S+)?|-[a-zA-Z]))*\s+commit\b")
TIMEOUT_VERIFICAR = 840
ENV_SEGURO = ("PATH", "HOME", "LANG", "LC_ALL", "TERM", "USER", "SHELL", "TMPDIR", "NODE_OPTIONS", "VIRTUAL_ENV")
# usada se o settings.json do projeto estiver ilegível; sempre somada à lista dele
CREDENCIAIS_MINIMAS = ("~/.ssh", "~/.aws", "~/.config/gh")


def bloquear(linhas):
    print("Commit BLOQUEADO pelo portão da empresa:\n" + "\n".join(f"  - {l}" for l in linhas) +
          "\nResolva as pendências (ou peça ao dono para decidir) e tente de novo. "
          "Situação completa: python3 .claude/fluxo.py status", file=sys.stderr)
    return 2


def credenciais(raiz, home):
    """Caminhos de sandbox.credentials.files do settings.json do projeto (fonte única) + mínimos."""
    try:
        with open(os.path.join(raiz, ".claude", "settings.json"), encoding="utf-8") as f:
            caminhos = [c["path"] for c in json.load(f)["sandbox"]["credentials"]["files"]]
    except (OSError, ValueError, KeyError, TypeError):
        caminhos = []
    saida = []
    for c in sorted(set(caminhos) | set(CREDENCIAIS_MINIMAS)):
        if isinstance(c, str):
            saida.append(os.path.join(home, c[2:]) if c.startswith("~/") else c)
    return saida


def bwrap_funciona(env):
    """Caminho do bwrap se ele existe e consegue criar o sandbox aqui; senão None."""
    bwrap = shutil.which("bwrap", path=env.get("PATH"))
    if not bwrap:
        return None
    try:
        r = subprocess.run([bwrap, "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--unshare-all",
                            "--die-with-parent", "true"], capture_output=True, timeout=15, env=env)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return bwrap if r.returncode == 0 else None


def comando_isolado(bwrap, raiz, env):
    """Sistema todo somente leitura; projeto gravável, exceto .claude/ (controles), .git/ e o
    core.hooksPath (hooks plantados ali rodariam depois, FORA do sandbox, no commit do dono)."""
    cmd = [bwrap, "--ro-bind", "/", "/"]
    for c in credenciais(raiz, env.get("HOME") or os.path.expanduser("~")):
        real = os.path.realpath(c)
        if os.path.isdir(real):
            cmd += ["--tmpfs", real]
        elif os.path.exists(real):
            cmd += ["--ro-bind", "/dev/null", real]
    # /run tem sockets do usuário (D-Bus, chaveiro, docker): connect() funciona mesmo em montagem ro
    cmd += ["--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp", "--tmpfs", "/run", "--bind", raiz, raiz]
    protegidos = [os.path.join(raiz, ".claude"), os.path.join(raiz, ".git")]
    rc, out = E.git(raiz, "config", "core.hooksPath")
    if rc == 0 and out.strip():
        protegidos.append(os.path.join(raiz, os.path.expanduser(out.strip())))
    for p in map(os.path.realpath, protegidos):
        if os.path.exists(p) and (p == raiz or p.startswith(raiz + os.sep)):
            cmd += ["--ro-bind", p, p]
    cmd += ["--unshare-all", "--die-with-parent", "--new-session"]
    if os.environ.get("EMPRESA_VERIFICAR_REDE") == "1":
        cmd += ["--share-net"]
        resolv = os.path.realpath("/etc/resolv.conf")
        if resolv.startswith("/run/") and os.path.isfile(resolv):
            cmd += ["--ro-bind", resolv, resolv]
    return cmd + ["--chdir", raiz]


def rodar_verificar(raiz):
    """Devolve (falha, aviso). falha bloqueia o commit; aviso vai para o dono."""
    script = os.path.join(raiz, ".claude", "verificar.sh")
    if not os.path.isfile(script):
        return "", ""
    env = {k: os.environ[k] for k in ENV_SEGURO if k in os.environ}
    env.update({"CI": "1", "PYTHONDONTWRITEBYTECODE": "1"})
    prefixo, aviso = [], ""
    bwrap = bwrap_funciona(env)
    if bwrap:
        prefixo = comando_isolado(bwrap, raiz, env)
        # HOME fica somente leitura: caches vão para o /tmp do sandbox
        env.update({"TMPDIR": "/tmp", "XDG_CACHE_HOME": "/tmp/cache", "npm_config_cache": "/tmp/npm-cache"})
    else:
        aviso = ("ATENÇÃO: .claude/verificar.sh rodou SEM isolamento (bubblewrap ausente ou bloqueado). "
                 "Testes escritos por agentes tiveram acesso ao seu HOME, às credenciais e à rede. "
                 "No Linux, instale o bubblewrap (sudo apt install bubblewrap).")
    antes = E.instantaneo(raiz)
    try:
        r = subprocess.run(prefixo + ["bash", script], cwd=raiz, capture_output=True, text=True,
                           timeout=TIMEOUT_VERIFICAR, env=env)
    except subprocess.TimeoutExpired:
        return f".claude/verificar.sh passou de {TIMEOUT_VERIFICAR}s", aviso
    if r.returncode != 0:
        cauda = "\n".join((r.stdout + r.stderr).strip().splitlines()[-25:])
        return f".claude/verificar.sh falhou (saída {r.returncode}):\n{cauda}", aviso
    depois = E.instantaneo(raiz)
    mudou = sorted(k for k in set(antes) | set(depois) if antes.get(k) != depois.get(k))
    if mudou:
        return (f".claude/verificar.sh alterou arquivos do projeto ({', '.join(mudou[:5])}); o `git add` "
                "os levaria ao commit sem revisão. Ponha saídas de build/teste no .gitignore ou desfaça a mudança"), aviso
    return "", aviso


def main():
    dados = json.load(sys.stdin)
    if dados.get("tool_name") != "Bash":
        return 0
    cmd = (dados.get("tool_input") or {}).get("command", "") or ""
    if not COMMIT.search(cmd):
        return 0
    if os.environ.get("EMPRESA_PORTAO_COMMIT") == "0":
        return 0
    raiz = E.raiz_projeto(dados)
    if dados.get("agent_type"):
        return bloquear([f"subagentes ({dados['agent_type']}) não commitam; o Tech Lead commita depois da aprovação do dono"])
    if not E.eh_repo(raiz):
        return 0
    pendencias = E.checar_prontidao(raiz)
    if pendencias:
        return bloquear(pendencias)
    falha, aviso = rodar_verificar(raiz)
    if falha:
        return bloquear([falha] + ([aviso] if aviso else []))
    if aviso:
        print(json.dumps({"systemMessage": aviso}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as erro:
        print(f"Portão de commit falhou ({type(erro).__name__}: {erro}); commit bloqueado por segurança.", file=sys.stderr)
        sys.exit(2)
