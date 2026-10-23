#!/usr/bin/env python3
"""Instalador da empresa de agentes para o Claude Code.

Uso:
  python3 instalar.py                          # agentes, skills e hooks globais em ~/.claude
  python3 instalar.py --projeto ~/meu-saas     # global + prepara o projeto
  python3 instalar.py --so-projeto ~/meu-saas  # só prepara o projeto
  python3 instalar.py --dry-run --projeto ~/meu-saas   # mostra o que faria, sem mudar nada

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
"""
import argparse
import json
import platform
import re
import shutil
import stat
import subprocess
import sys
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
    ("fluxo.py", True, True),
    ("verificar.sh", False, True),
]
DOCS_DO_PACOTE = ("docs/security/BASELINE.md", "docs/security/templates/")
HOOKS_GLOBAIS = ("_empresa.py", "politica_cargos.py")  # usados pelo frontmatter dos agentes

FERRAMENTAS = [
    ("gitleaks", "segredos no código e no histórico", "https://github.com/gitleaks/gitleaks#installing"),
    ("semgrep", "análise estática", "pipx install semgrep"),
    ("osv-scanner", "dependências vulneráveis", "https://google.github.io/osv-scanner/installation/"),
]
SANDBOX_ESTRITO = {"sandbox": {"enabled": True, "allowUnsandboxedCommands": False, "failIfUnavailable": True}}


class Instalador:
    def __init__(self, dry_run):
        self.dry = dry_run
        self.log = {"criado": [], "atualizado": [], "backup": [], "mantido": [], "igual": []}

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

    def sandbox_estrito(self, home):
        destino = home / ".claude" / "settings.json"
        atual = ler_json(destino) if destino.exists() else None
        novo = json.loads(json.dumps(atual or {}))
        sb = novo.setdefault("sandbox", {})
        for k, v in SANDBOX_ESTRITO["sandbox"].items():
            sb[k] = v
        self.escrever_json(destino, novo, atual)

    # --------------------------------------------------------------- projeto
    def instalar_projeto(self, raiz, com_teams, com_sandbox):
        claude = raiz / ".claude"
        for arq in sorted((PROJETO / ".claude" / "hooks").glob("*.py")):
            self.copiar(arq, claude / "hooks" / arq.name, executavel=True)
        for nome, do_pacote, executavel in ARQUIVOS_CLAUDE:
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
    for tipo in ("deny", "ask"):
        _uniao(m.setdefault("permissions", {}).setdefault(tipo, []), novo.get("permissions", {}).get(tipo, []))
    if "sandbox" in novo:
        sb, nsb = m.setdefault("sandbox", {}), novo["sandbox"]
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
    p.add_argument("--dry-run", action="store_true", help="mostra o que faria, sem alterar nada")
    p.add_argument("--home", type=Path, default=Path.home(), help=argparse.SUPPRESS)
    a = p.parse_args()

    if a.projeto and a.so_projeto:
        sys.exit("Use --projeto OU --so-projeto, não os dois.")
    if shutil.which("python3") is None:
        sys.exit("ERRO: 'python3' não está no PATH. Os hooks dependem dele e, como falham fechados, "
                 "sem python3 o Claude Code ficaria bloqueado.")

    print(f"Empresa de agentes {VERSAO}")
    inst = Instalador(a.dry_run)
    if not a.so_projeto:
        inst.instalar_global(a.home)
    elif not (a.home / ".claude" / "hooks" / "empresa" / "politica_cargos.py").exists():
        print("AVISO: os agentes globais ainda não estão instalados; rode sem --so-projeto uma vez.")
    if a.sandbox_estrito:
        inst.sandbox_estrito(a.home)
    alvo = a.projeto or a.so_projeto
    if alvo:
        alvo = alvo.expanduser().resolve()
        if not alvo.is_dir():
            sys.exit(f"ERRO: a pasta do projeto não existe: {alvo}")
        inst.instalar_projeto(alvo, com_teams=not a.sem_teams, com_sandbox=not a.sem_sandbox)
        print(f"Projeto: {alvo}")
    inst.resumo()

    pend = avisos(not a.sem_sandbox, bool(alvo))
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
