#!/usr/bin/env python3
"""Hook da empresa: encontra segredos antes que eles saiam da sua máquina.

- PostToolUse (Edit|Write|MultiEdit): examina o arquivo recém-escrito.
- PreToolUse (Bash com `git commit`): examina o que está sendo commitado e
  BLOQUEIA o commit se encontrar um segredo.

Detecta padrões de alta confiança (chaves de nuvem, de pagamento, de IA, chaves
privadas, service_role do Supabase, URLs de banco com senha). Para um valor
falso proposital em teste, coloque o comentário `segredo-falso-ok` na linha.

Exit 2 = devolve o aviso ao Claude (e, no commit, bloqueia). Exit 0 = tudo certo.
"""
import base64
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _empresa as E  # noqa: E402

MARCADOR_OK = "segredo-falso-ok"
TAMANHO_MAX = 1_000_000
PASTAS_IGNORADAS = ("node_modules/", ".git/", "dist/", "build/", ".next/", ".venv/", "venv/")

PADROES = [
    ("chave privada", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP |ENCRYPTED )?PRIVATE KEY-----")),
    ("chave de acesso AWS", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("chave secreta Stripe", re.compile(r"\b(?:sk|rk)_(?:live|test)_[0-9A-Za-z]{16,}\b")),
    ("segredo de webhook Stripe", re.compile(r"\bwhsec_[0-9A-Za-z]{20,}\b")),
    ("token do GitHub", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{50,})\b")),
    ("token do Slack", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b")),
    ("chave da Anthropic", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}\b")),
    ("chave da OpenAI", re.compile(r"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{32,}\b")),
    ("chave secreta do Supabase", re.compile(r"\bsb_secret_[A-Za-z0-9_-]{16,}\b")),
    ("chave de API do Google", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("token do SendGrid", re.compile(r"\bSG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}\b")),
    ("token do Mercado Pago", re.compile(r"\bAPP_USR-\d{10,}-\d{6}-[0-9a-f]{32}-\d{6,}\b")),
]

JWT = re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.(eyJ[A-Za-z0-9_-]{10,})\.[A-Za-z0-9_-]{10,}\b")

URL_BANCO = re.compile(
    r"\b(?:postgres(?:ql)?|mysql|mariadb|mongodb(?:\+srv)?|rediss?|amqps?)://"
    r"([^:/\s@'\"]+):([^@\s'\"]+)@([^/\s:'\"?]+)"
)
SENHAS_DE_EXEMPLO = {"password", "senha", "pass", "postgres", "changeme", "secret", "example",
                     "user", "root", "admin", "xxx", "xxxx", "test", "teste", "mysql"}
HOSTS_LOCAIS = {"localhost", "127.0.0.1", "0.0.0.0", "host.docker.internal", "db", "postgres", "database"}


def mascarar(valor: str) -> str:
    return f"{valor[:4]}****{valor[-4:]}" if len(valor) > 12 else "****"


def jwt_service_role(payload_b64: str) -> bool:
    try:
        dados = base64.urlsafe_b64decode(payload_b64 + "=" * (-len(payload_b64) % 4))
        return json.loads(dados).get("role") == "service_role"
    except (ValueError, json.JSONDecodeError, AttributeError):
        return False


def achados_na_linha(linha: str):
    if MARCADOR_OK in linha:
        return []
    achados = []
    for nome, padrao in PADROES:
        for m in padrao.finditer(linha):
            achados.append((nome, mascarar(m.group(0))))
    for m in JWT.finditer(linha):
        if jwt_service_role(m.group(1)):
            achados.append(("chave service_role do Supabase", mascarar(m.group(0))))
    for m in URL_BANCO.finditer(linha):
        senha, host = m.group(2), m.group(3).lower()
        if senha.lower() in SENHAS_DE_EXEMPLO or host in HOSTS_LOCAIS:
            continue
        if any(s in senha for s in ("${", "<", "{{", "%s", "$(")):
            continue
        achados.append(("URL de banco com senha", f"{m.group(1)}:****@{host}"))
    return achados


def mascarar_linha(linha: str) -> str:
    """Troca cada valor que achados_na_linha reconheceria pelo mascarado. Para saída de comando que
    volta ao modelo: ignora o marcador de valor falso e mascara qualquer JWT e senha de URL de banco."""
    for _, padrao in PADROES:
        linha = padrao.sub(lambda m: mascarar(m.group(0)), linha)
    linha = JWT.sub(lambda m: mascarar(m.group(0)), linha)
    return URL_BANCO.sub(lambda m: m.group(0).split("://", 1)[0] + f"://{m.group(1)}:****@{m.group(3)}", linha)


def ignorado(caminho_rel: str) -> bool:
    return any("/" + p in "/" + caminho_rel for p in PASTAS_IGNORADAS)


def escanear_arquivo(caminho: str, rel: str):
    if ignorado(rel) or not os.path.isfile(caminho) or os.path.getsize(caminho) > TAMANHO_MAX:
        return []
    with open(caminho, "rb") as f:
        return escanear_bytes(f.read(), rel)


def escanear_bytes(bruto: bytes, rel: str):
    if b"\0" in bruto:
        return []
    texto = bruto.decode("utf-8", errors="ignore")
    return [(rel, n, nome, valor)
            for n, linha in enumerate(texto.splitlines(), 1)
            for nome, valor in achados_na_linha(linha)]


def escanear_diff(raiz: str, args):
    """Linhas acrescentadas no diff. O formato é fixado aqui: a configuração de diff do dono (noprefix,
    difftastic, cores, relative…) não pode mudar o que o scanner lê. Erro ou demora bloqueia (falha fechada)."""
    r = subprocess.run(["git", "-c", "core.quotepath=off", "-c", "diff.relative=false", "diff", "--no-color",
                        "--no-ext-diff", "--no-textconv", "--src-prefix=a/", "--dst-prefix=b/", "-U0", *args],
                       cwd=raiz, capture_output=True, timeout=45)
    if r.returncode != 0:
        if not E.eh_repo(raiz):
            return []  # não há o que commitar
        raise RuntimeError(f"git diff falhou (saída {r.returncode})")
    achados, arquivo, linha_n, faltam = escanear_sem_diff(raiz, args), "", 0, 0
    # só \n separa linhas (um \r no meio esconderia o resto), e só o cabeçalho do trecho diz onde ele acaba:
    # uma linha de código `++ x` aparece no diff como `+++ x`, igual a um nome de arquivo
    for linha in r.stdout.decode("utf-8", "replace").split("\n"):
        if faltam and linha[:1] in "+-":
            faltam -= 1
            if linha[0] == "+":
                if not ignorado(arquivo):
                    achados += [(arquivo, linha_n, nome, valor) for nome, valor in achados_na_linha(linha[1:])]
                linha_n += 1
        elif linha.startswith("+++ "):
            arquivo = linha[4:].strip('"\t')[2:]
        elif linha.startswith("@@"):
            m = re.match(r"@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", linha)
            linha_n = int(m.group(2))
            faltam = int(m.group(1) or 1) + int(m.group(3) or 1)
    return achados


def escanear_sem_diff(raiz: str, args):
    """Arquivos que o git trata como binários e por isso não aparecem no diff. Um `*.ts -diff` no
    .gitattributes faz isso com código; binário de verdade (com byte nulo) continua fora."""
    topo, achados = E.topo_do_repo(raiz), []
    for item in E.git_nomes(topo, "diff", "--numstat", "--no-renames", "--no-ext-diff", *args):
        mais, _, rel = item.split("\t", 2)
        if mais != "-" or ignorado(rel):
            continue
        if "--cached" not in args:
            achados += escanear_arquivo(os.path.join(topo, rel), rel)
            continue
        rc, tamanho = E.git(topo, "cat-file", "-s", f":{rel}")
        if rc == 0 and int(tamanho) <= TAMANHO_MAX:  # rc != 0: o arquivo sai neste commit
            r = subprocess.run(["git", "cat-file", "blob", f":{rel}"], cwd=topo, capture_output=True, timeout=45)
            achados += escanear_bytes(r.stdout, rel)
    return achados


def escanear_nao_rastreados(raiz: str):
    achados = []
    for rel in E.git_nomes(raiz, "ls-files", "--others", "--exclude-standard")[:500]:
        achados += escanear_arquivo(os.path.join(raiz, rel), rel)
    return achados


def relatar(achados, bloqueando: bool) -> int:
    linhas = [f"  - {arq}:{n} — {nome} ({valor})" for arq, n, nome, valor in achados[:15]]
    if len(achados) > 15:
        linhas.append(f"  … e mais {len(achados) - 15}")
    cabecalho = ("Commit BLOQUEADO: possível segredo no que está sendo commitado."
                 if bloqueando else "Atenção: possível segredo no arquivo que você acabou de escrever.")
    print(
        f"{cabecalho}\n" + "\n".join(linhas) + "\n"
        "O que fazer: tire o valor do código e leia de uma variável de ambiente (documente o nome em "
        ".env.example). Se o valor for real e já saiu desta máquina, ele precisa ser revogado e trocado "
        "no painel do serviço — avise o dono. Se for um valor falso proposital de teste, adicione o "
        f"comentário `{MARCADOR_OK}` na linha.",
        file=sys.stderr,
    )
    return 2


def main() -> int:
    dados = json.load(sys.stdin)
    raiz = os.environ.get("CLAUDE_PROJECT_DIR") or dados.get("cwd") or os.getcwd()
    ferramenta = dados.get("tool_name", "")
    entrada = dados.get("tool_input") or {}

    if ferramenta == "Bash":
        comando = entrada.get("command", "")
        if not E.COMMIT.search(comando):
            return 0
        achados = escanear_diff(raiz, ["--cached"])
        commit_all = re.search(r"\bcommit\b[^;&|]*\s(-[a-zA-Z]*a[a-zA-Z]*|--all)\b", comando)
        add_antes = re.search(r"\bgit\s+add\b", comando)
        if commit_all or add_antes:
            # o hook roda antes do comando inteiro: o que o `git add`/`-a` vai incluir
            # ainda não está staged, então examinamos o working tree também
            # contra o HEAD: durante um merge, o diff contra o índice sai em outro formato (@@@)
            achados += escanear_diff(raiz, ["HEAD", "--"] if E.git(raiz, "rev-parse", "-q", "--verify", "HEAD")[0] == 0
                                     else [])
        if add_antes:
            achados += escanear_nao_rastreados(raiz)
        vistos, unicos = set(), []
        for a in achados:
            if a not in vistos:
                vistos.add(a)
                unicos.append(a)
        return relatar(unicos, bloqueando=True) if unicos else 0

    caminho = entrada.get("file_path") or ""
    if not caminho:
        return 0
    rel = os.path.relpath(os.path.realpath(caminho), os.path.realpath(raiz)).replace(os.sep, "/")
    achados = escanear_arquivo(caminho, rel)
    return relatar(achados, bloqueando=False) if achados else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as erro:  # no commit, falha fechada; na edição, só avisa
        print(f"escanear_segredos falhou ({type(erro).__name__}: {erro}); por segurança, a ação foi bloqueada.",
              file=sys.stderr)
        sys.exit(2)
