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
   exceto .claude/, .git/ e core.hooksPath, arquivos de segredo do projeto (.env…)
   e credenciais escondidos, sem rede. Falhou, bloqueia; a cauda da saída volta ao
   modelo sempre com os segredos reconhecidos mascarados. Se o verificar.sh alterar
   arquivos do projeto (que o `git add` levaria ao commit sem revisão), bloqueia
   também. Sem bubblewrap (macOS, AppArmor restrito), roda sem isolamento e avisa o dono.
   bwrap e bash vêm só de caminhos absolutos do sistema, nunca do PATH herdado.
5. Registra a liberação em .claude/estado/commits.jsonl. O pre_commit.py, que o próprio git chama,
   só aceita commit liberado aqui e confere de novo, com o conteúdo do índice, o que mudou no caminho.

O que não bloqueia mas o dono precisa saber vira aviso para ele: commit de código sem revisão exigida
(branch fora de feat/ ou fix/, ou sem PRD), verificar.sh que não verificou nada, conferência do git ausente.

Para desligar numa emergência, o DONO inicia o Claude Code com
EMPRESA_PORTAO_COMMIT=0 (um agente não consegue mudar o ambiente do hook). Para
liberar a rede ao verificar.sh, o dono inicia com EMPRESA_VERIFICAR_REDE=1.
Commits feitos por você no seu terminal não passam por aqui.
"""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _empresa as E  # noqa: E402
from escanear_segredos import mascarar_linha  # noqa: E402

TIMEOUT_VERIFICAR = 840
NADA_VERIFICADO = "nenhuma verificação do projeto rodou"  # frase que o verificar.sh do pacote imprime
ENV_SEGURO = ("PATH", "HOME", "LANG", "LC_ALL", "TERM", "USER", "SHELL", "TMPDIR", "NODE_OPTIONS", "VIRTUAL_ENV")
# usada se o settings.json do projeto estiver ilegível; sempre somada à lista dele
CREDENCIAIS_MINIMAS = ("~/.ssh", "~/.aws", "~/.config/gh")
# nunca do PATH: um `.venv/bin/bwrap` falso rodaria o verificar.sh fora do sandbox, sem aviso
BWRAP_CANDIDATOS = ("/usr/bin/bwrap", "/bin/bwrap")
BASH_CANDIDATOS = ("/bin/bash", "/usr/bin/bash")
PASTAS_PULADAS = {"node_modules", ".git", ".venv", "venv", "dist", "build", ".next"}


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


def dentro(caminho, raiz):
    return caminho == raiz or caminho.startswith(raiz + os.sep)


def programa(candidatos, raiz):
    """Primeiro candidato executável cujo caminho real fica fora da raiz do projeto."""
    for c in candidatos:
        real = os.path.realpath(c)
        if os.path.isfile(real) and os.access(real, os.X_OK) and not dentro(real, raiz):
            return c
    return None


def segredos_do_projeto(raiz):
    """Arquivos de segredo do projeto (mesmos critérios do proteger_segredos), para cobrir no sandbox."""
    achados = []
    for pasta, subpastas, arquivos in os.walk(raiz):
        subpastas[:] = [d for d in subpastas if d not in PASTAS_PULADAS]
        achados += [os.path.join(pasta, a) for a in arquivos if E.arquivo_segredo(a)]
    return achados


def hooks_path(raiz):
    """core.hooksPath absoluto (caminho real) ou ''."""
    rc, out = E.git(raiz, "config", "core.hooksPath")
    if rc != 0 or not out.strip():
        return ""
    return os.path.realpath(os.path.join(raiz, os.path.expanduser(out.strip())))


def bwrap_funciona(env, raiz):
    """Caminho do bwrap se ele existe e consegue criar o sandbox aqui; senão None."""
    bwrap = programa(BWRAP_CANDIDATOS, raiz)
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
    # .env e afins viram arquivo vazio: um teste com `cat .env; exit 1` devolveria o valor na cauda
    for s in map(os.path.realpath, segredos_do_projeto(raiz)):
        if os.path.isfile(s):
            cmd += ["--ro-bind", "/dev/null", s]
    protegidos = [os.path.join(raiz, ".claude"), os.path.join(raiz, ".git"), hooks_path(raiz)]
    for p in map(os.path.realpath, filter(None, protegidos)):
        if os.path.exists(p) and dentro(p, raiz):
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
        return "", ".claude/verificar.sh não existe: nenhum teste, lint ou build foi conferido neste commit."
    env = {k: os.environ[k] for k in ENV_SEGURO if k in os.environ}
    env.update({"CI": "1", "PYTHONDONTWRITEBYTECODE": "1"})
    bash = programa(BASH_CANDIDATOS, raiz)
    if not bash:
        return f"bash não encontrado em {', '.join(BASH_CANDIDATOS)}", ""
    prefixo, aviso = [], ""
    bwrap = bwrap_funciona(env, raiz)
    if bwrap:
        hp = hooks_path(raiz)
        controles = (os.path.join(raiz, ".claude"), os.path.join(raiz, ".git"))
        if hp and dentro(hp, raiz) and not os.path.exists(hp) and not any(dentro(hp, c) for c in controles):
            # a pasta não existe para montar somente leitura: o verificar.sh poderia criá-la e plantar
            # hooks que rodariam fora do sandbox no commit do dono
            return (f"core.hooksPath aponta para {os.path.relpath(hp, raiz)}, que não existe no projeto. Crie a "
                    "pasta (vazia ou com seus hooks) ou remova a configuração (`git config --unset core.hooksPath`)"), ""
        prefixo = comando_isolado(bwrap, raiz, env)
        # HOME fica somente leitura: caches vão para o /tmp do sandbox
        env.update({"TMPDIR": "/tmp", "XDG_CACHE_HOME": "/tmp/cache", "npm_config_cache": "/tmp/npm-cache"})
    else:
        aviso = ("ATENÇÃO: .claude/verificar.sh rodou SEM isolamento (bubblewrap ausente ou bloqueado). "
                 "Testes escritos por agentes tiveram acesso ao seu HOME, às credenciais e à rede. "
                 "No Linux, instale o bubblewrap (sudo apt install bubblewrap).")
    antes = E.instantaneo(raiz)
    try:
        r = subprocess.run(prefixo + [bash, script], cwd=raiz, capture_output=True, text=True, errors="replace",
                           timeout=TIMEOUT_VERIFICAR, env=env)
    except subprocess.TimeoutExpired:
        return f".claude/verificar.sh passou de {TIMEOUT_VERIFICAR}s", aviso
    if r.returncode != 0:
        cauda = "\n".join(mascarar_linha(l) for l in (r.stdout + r.stderr).strip().splitlines()[-25:])
        return f".claude/verificar.sh falhou (saída {r.returncode}):\n{cauda}", aviso
    depois = E.instantaneo(raiz)
    mudou = sorted(k for k in set(antes) | set(depois) if antes.get(k) != depois.get(k))
    if mudou:
        return (f".claude/verificar.sh alterou arquivos do projeto ({', '.join(mudou[:5])}); o `git add` "
                "os levaria ao commit sem revisão. Ponha saídas de build/teste no .gitignore ou desfaça a mudança"), aviso
    if NADA_VERIFICADO in r.stdout.lower():
        aviso = "\n".join(filter(None, [aviso, ".claude/verificar.sh passou, mas nenhuma verificação do projeto rodou: "
                                        "ele não encontrou testes, lint nem build. Ajuste-o aos comandos do projeto."]))
    return "", aviso


def aviso_sem_revisao(raiz):
    """Código que entra sem nenhuma revisão exigida: não bloqueia, mas não pode ser silencioso."""
    codigo = [a for a in E.arquivos_alterados(raiz) if not E.fora_do_hash(a, "tudo")]
    if not codigo or E.no_pipeline(raiz):
        return ""
    return (f"Commit de código SEM revisão exigida ({len(codigo)} arquivo(s), ex.: {codigo[0]}): a branch "
            f"'{E.branch_atual(raiz)}' não é feat/<slug> ou fix/<slug> com PRD em docs/prd/<slug>.md. "
            "code-reviewer, QA e AppSec só são obrigatórios nesse formato.")


def aviso_sem_aprovacao(raiz):
    if not E.no_pipeline(raiz):
        return ""
    slug = E.slug_da_branch(raiz)
    plano = E.etapa_do_plano(raiz, slug)
    etapas = {plano: "design" if plano == "design" else "PRD", "commit": "commit"}
    if plano == "design" and E.ultima_aprovacao(raiz, slug, "prd"):
        etapas = {"prd": "PRD", **etapas}
    sit = {e: E.situacao_aprovacao(raiz, slug, e) for e in etapas}
    faltam, mudaram = ([etapas[e] for e in etapas if sit[e] == s] for s in ("falta", "mudou"))
    avisos = []
    if faltam:
        avisos.append(f"Não há aprovação sua registrada em '{slug}' para: {', '.join(faltam)}. Se você aprovou em conversa, dá "
                      f"para registrar no seu terminal: python3 .claude/fluxo.py aprovar <{plano}|commit> {slug}.")
    if mudaram:
        avisos.append(f"O que você aprovou em '{slug}' mudou depois: {', '.join(mudaram)}. Confira antes de aceitar.")
    return " ".join(avisos)


def segredos_alterados(raiz):
    return [a for a in E.arquivos_alterados(raiz) if E.arquivo_segredo(a)]


def aviso_segredos(raiz):
    nomes = segredos_alterados(raiz)
    return (f"{', '.join(nomes[:5])}: alterado e fora do .gitignore. Nenhum revisor pode ler esse arquivo; confira "
            "você mesmo antes de aceitar o commit.") if nomes else ""


def liberar(raiz, cmd, **extra):
    """Registro que o pre_commit.py exige: tantos commits quantos o comando tem, a partir deste HEAD."""
    rc, head = E.git(raiz, "rev-parse", "--verify", "--quiet", "HEAD")
    E.anexar(raiz, "commits.jsonl", {"quando": time.time(), "head": head.strip() if rc == 0 else "",
                                     "branch": E.branch_atual(raiz), "exigiu": E.no_pipeline(raiz),
                                     "segredos": {a: E._hash_arquivo(os.path.join(raiz, a)) for a in segredos_alterados(raiz)},
                                     "n": len(E.COMMIT.findall(cmd)), **extra})


def main():
    dados = json.load(sys.stdin)
    if dados.get("tool_name") != "Bash":
        return 0
    cmd = (dados.get("tool_input") or {}).get("command", "") or ""
    if not E.COMMIT.search(cmd):
        return 0
    raiz = E.raiz_projeto(dados)
    if os.environ.get("EMPRESA_PORTAO_COMMIT") == "0":
        if E.eh_repo(raiz):
            liberar(raiz, cmd, desligado=True)
        return 0
    if dados.get("agent_type"):
        return bloquear([f"subagentes ({dados['agent_type']}) não commitam; o Tech Lead commita depois da aprovação do dono"])
    if not E.eh_repo(raiz):
        return 0
    pendencias = E.checar_prontidao(raiz) + list(filter(None, [E.recusa_do_commit(raiz)]))
    if pendencias:
        return bloquear(pendencias)
    falha, aviso = rodar_verificar(raiz)
    if falha:
        return bloquear([falha] + ([aviso] if aviso else []))
    liberar(raiz, cmd)
    avisos = [aviso, aviso_sem_revisao(raiz), aviso_sem_aprovacao(raiz), aviso_segredos(raiz)]
    if not E.pre_commit_instalado(raiz):
        avisos.append("A conferência do commit no git não está instalada neste projeto: rode "
                      "`python3 instalar.py --so-projeto <pasta>` no pacote da empresa.")
    if any(avisos):
        print(json.dumps({"systemMessage": "\n".join(filter(None, avisos))}))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as erro:
        print(f"Portão de commit falhou ({type(erro).__name__}: {erro}); commit bloqueado por segurança.", file=sys.stderr)
        sys.exit(2)
