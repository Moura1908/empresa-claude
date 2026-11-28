#!/usr/bin/env python3
"""Adapta eventos Codex aos hooks da empresa para reutilizar controles já medidos."""
import json
import os
import re
import subprocess
import sys
import fnmatch
import shlex
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import _empresa as E
from proteger_segredos import arquivo_segredo, link_fisico_para_controle


def negar(motivo):
    """Usa o código de bloqueio esperado pelo runtime de hooks do Codex."""
    print(motivo, file=sys.stderr)
    return 2


def caminhos_patch(patch):
    """Extrai caminhos de arquivos afetados; formato desconhecido falha fechado."""
    if not patch.startswith("*** Begin Patch") or "*** End Patch" not in patch:
        raise ValueError("Patch não reconhecido.")
    caminhos = []
    for linha in patch.splitlines():
        if linha.startswith(("*** Add File: ", "*** Delete File: ", "*** Update File: ", "*** Move to: ")):
            caminhos.append(linha.split(": ", 1)[1].strip())
    if not caminhos:
        raise ValueError("Patch sem caminhos interpretáveis.")
    return caminhos


def validar_patch(dados):
    """Bloqueia controles, segredos e links físicos em patch do Codex."""
    raiz = E.raiz_projeto(dados)
    patch = (dados.get("tool_input") or {}).get("command", "")
    try:
        caminhos = caminhos_patch(patch)
    except ValueError as erro:
        return negar(f"Patch bloqueado: {erro}")
    for nome in caminhos:
        if arquivo_segredo(nome):
            return negar(f"Patch bloqueado: arquivo pode conter segredo ({nome}).")
        if E.eh_controle(nome, raiz):
            return negar(f"Patch bloqueado: arquivo de controle ({nome}).")
        if link_fisico_para_controle(nome, raiz):
            return negar(f"Patch bloqueado: link físico para controle ({nome}).")
    return 0


def arquivos_sessao(dados):
    """Carrega posse delegada por sessão; arquivo inválido bloqueia por segurança."""
    sessao = dados.get("session_id") or ""
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", sessao):
        return None, None
    caminho = Path.home() / ".cache/empresa-codex/sessoes" / f"{sessao}.json"
    if not caminho.exists():
        return caminho, None
    try:
        estado = json.loads(caminho.read_text(encoding="utf-8"))
        if estado.get("cargo") not in (E.DEVS | {"qa-engineer"}):
            raise ValueError("cargo inválido")
        if not isinstance(estado.get("arquivos"), list) or not all(isinstance(p, str) for p in estado["arquivos"]):
            raise ValueError("lista de arquivos inválida")
        return caminho, estado
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as erro:
        raise ValueError(f"Estado de delegação da sessão corrompido: {erro}")


def registrar_delegacao(dados):
    """Registra posse quando o prompt recebido é uma delegação do Claude."""
    entrada = dados.get("tool_input") or {}
    texto = dados.get("prompt") or dados.get("user_prompt") or dados.get("text") or entrada.get("prompt") or ""
    linhas = texto.splitlines()
    if len(linhas) < 2 or not linhas[0].startswith("[EMPRESA-DELEGACAO] cargo="):
        return 0
    cargo = linhas[0].split("=", 1)[1].strip()
    prefixo = "EMPRESA-ARQUIVOS-AUTORIZADOS: "
    if cargo not in (E.DEVS | {"qa-engineer"}) or not linhas[1].startswith(prefixo):
        return negar("Delegação Codex inválida: cabeçalho ou lista autorizada ausente.")
    sessao = dados.get("session_id") or ""
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", sessao):
        return negar("Delegação Codex sem session_id válido.")
    try:
        arquivos = json.loads(linhas[1][len(prefixo):])
        if not isinstance(arquivos, list) or not all(isinstance(p, str) for p in arquivos):
            raise ValueError("lista inválida")
        for arquivo in arquivos:
            caminho = Path(arquivo)
            if caminho.is_absolute() or ".." in caminho.parts or E.eh_controle(arquivo, E.raiz_projeto(dados)):
                raise ValueError("caminho fora da lista permitida")
    except (ValueError, json.JSONDecodeError) as erro:
        return negar(f"Delegação Codex inválida: {erro}.")
    pasta = Path.home() / ".cache/empresa-codex/sessoes"
    pasta.mkdir(parents=True, exist_ok=True, mode=0o700)
    pasta.chmod(0o700)
    destino = pasta / f"{sessao}.json"
    fd = os.open(destino, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as arquivo:
        json.dump({"cargo": cargo, "arquivos": arquivos}, arquivo, ensure_ascii=False)
    return 0


def dentro_da_lista(dados, estado):
    """Confere caminhos de patch normalizados contra a lista exata da delegação."""
    raiz = Path(E.raiz_projeto(dados)).resolve()
    permitidos = set()
    for item in estado["arquivos"]:
        caminho = Path(item)
        if caminho.is_absolute() or ".." in caminho.parts:
            return negar("Lista delegada contém caminho inválido.")
        permitidos.add(Path(os.path.normpath(item)).as_posix())
    patch = (dados.get("tool_input") or {}).get("command", "")
    try:
        caminhos = caminhos_patch(patch)
    except ValueError as erro:
        return negar(f"Patch bloqueado: {erro}")
    for nome in caminhos:
        caminho = Path(nome)
        if ".." in caminho.parts:
            return negar(f"Patch sai da raiz por caminho relativo: {nome}")
        absoluto = (raiz / caminho).resolve() if not caminho.is_absolute() else caminho.resolve()
        try:
            relativo = absoluto.relative_to(raiz).as_posix()
        except ValueError:
            return negar(f"Patch fora da raiz do projeto: {nome}")
        if relativo not in permitidos:
            return negar(f"Patch fora da lista autorizada: {relativo}")
    return 0


def comando_negado(comando, regras):
    """Aplica deny Bash do settings por subcomando, removendo prefixos de ambiente."""
    for parte in E.comandos(comando):
        try:
            tokens = shlex.split(parte)
        except ValueError:
            tokens = parte.split()
        tokens = remover_prefixos(tokens)
        if tokens:
            tokens[0] = os.path.basename(tokens[0])
        normalizado = " ".join(tokens)
        for regra in regras:
            if not regra.startswith("Bash(") or not regra.endswith(")"):
                continue
            padrao = regra[5:-1]
            base = padrao[:-2] if padrao.endswith(" *") else None
            if fnmatch.fnmatchcase(normalizado, padrao) or (base is not None and normalizado == base):
                return regra
    return ""


def remover_prefixos(tokens):
    """Remove wrappers conhecidos e seus argumentos antes de comparar comandos."""
    tokens = list(tokens)
    while tokens:
        nome = os.path.basename(tokens[0])
        if nome not in E.PREFIXOS_IGNORADOS and not re.match(r"^\w+=", tokens[0]):
            break
        if re.match(r"^\w+=", tokens[0]):
            tokens.pop(0)
            continue
        wrapper = nome
        tokens.pop(0)
        if wrapper in {"timeout", "nice"} and tokens:
            while tokens and tokens[0].startswith("-"):
                flag = tokens.pop(0)
                if flag in {"-k", "--kill-after", "-n", "--adjustment"} and tokens:
                    tokens.pop(0)
            if tokens:
                tokens.pop(0)  # duração ou prioridade
        elif wrapper == "env":
            while tokens and (tokens[0].startswith("-") or re.match(r"^\w+=", tokens[0])):
                flag = tokens.pop(0)
                if flag in {"-u", "--unset", "-C", "--chdir"} and tokens:
                    tokens.pop(0)
        elif wrapper == "sudo":
            while tokens and tokens[0].startswith("-"):
                flag = tokens.pop(0)
                if flag in {"-u", "-g", "-h", "-p", "-C", "-T"} and tokens:
                    tokens.pop(0)
        elif wrapper == "doas" and tokens and tokens[0] == "-u":
            tokens = tokens[2:]
    return tokens


def negar_git_delegado(dados):
    """Subagente delegado não pode alterar histórico nem remoto pelo Bash."""
    comando = (dados.get("tool_input") or {}).get("command", "")
    for parte in E.comandos(comando):
        try:
            tokens = remover_prefixos(shlex.split(parte))
        except ValueError:
            tokens = remover_prefixos(parte.split())
        if not tokens or os.path.basename(tokens[0]) != "git":
            continue
        restante = tokens[1:]
        while restante and restante[0] in ("-C", "-c", "--git-dir", "--work-tree"):
            restante = restante[2:]
        if restante and (restante[0] in E.GIT_QUE_ESCREVE or restante[0] == "push"):
            return negar("Sessão delegada não pode executar comandos git que alteram o repositório.")
    return 0


def executar_hook(nome, dados, evento=None):
    """Repassa entrada normalizada para o hook Claude sem duplicar a regra."""
    normal = dict(dados)
    if normal.get("agent_type"):
        normal["agent_type"] = normal["agent_type"].replace("_", "-")
    if evento:
        normal["hook_event_name"] = evento
    r = subprocess.run([sys.executable, str(BASE / nome), *( [evento] if evento else [])],
                       input=json.dumps(normal), text=True, capture_output=True, cwd=E.raiz_projeto(normal))
    if r.stderr:
        print(r.stderr, file=sys.stderr, end="")
    if r.stdout:
        print(r.stdout, end="")
    return r.returncode


def pre(dados):
    """Aplica política de arquivos no patch e hooks existentes em comandos Bash."""
    ferramenta = dados.get("tool_name")
    _, estado = arquivos_sessao(dados)
    if ferramenta == "apply_patch":
        if estado:
            posse = dentro_da_lista(dados, estado)
            if posse:
                return posse
        return validar_patch(dados)
    if ferramenta == "Bash":
        if estado and negar_git_delegado(dados):
            return 2
        raiz = E.raiz_projeto(dados)
        configuracao = json.loads((Path(raiz) / ".claude/settings.json").read_text(encoding="utf-8"))
        regra = comando_negado((dados.get("tool_input") or {}).get("command", ""), configuracao["permissions"]["deny"])
        if regra:
            return negar(f"Comando negado pela política do projeto: {regra}.")
        protegido = executar_hook("proteger_segredos.py", dados)
        if protegido:
            return protegido
        return executar_hook("portao_commit.py", dados)
    return 0


def main():
    """Despacha eventos reconhecidos e falha fechada em erro de pré-uso."""
    modo = sys.argv[1] if len(sys.argv) > 1 else "pre"
    dados = json.load(sys.stdin)
    if modo == "pre":
        return pre(dados)
    evento = dados.get("hook_event_name", modo)
    if evento == "UserPromptSubmit":
        return registrar_delegacao(dados)
    if evento in {"SubagentStart", "SubagentStop"}:
        return executar_hook("registrar_subagente.py", dados, evento)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as erro:
        print(f"Adaptador Codex bloqueou por erro interno ({type(erro).__name__}: {erro}).", file=sys.stderr)
        sys.exit(2)
