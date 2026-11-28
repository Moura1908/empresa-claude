#!/usr/bin/env python3
"""Hook PreToolUse da empresa: cada cargo só escreve onde o cargo permite.

O cargo vem do campo `agent_type` que o Claude Code coloca na entrada do hook
quando a ferramenta é chamada dentro de um subagente ou colega de time. Assim a
regra vale mesmo que o agente "esqueça" ou seja induzido a ignorar o próprio prompt.
Quando o hook é chamado pelo frontmatter de um agente, o nome do cargo também vem
como argumento (usado só se a plataforma não informar o agent_type).

- Planejamento (PM, arquiteto, segurança): só docs/.
- Revisores: só o próprio relatório em docs/reviews/; QA também arquivos de teste.
- Tech writer: docs/, README, CHANGELOG, CONTRIBUTING.
- Devs: código, mas não PRD, design, ADR, threat model nem relatórios de revisão.
- Nenhum cargo instala ou remove skill, plugin ou MCP (só o dono).
- Nenhum cargo altera config de lint/formatador/scanner já existente nem as listas de ignore deles
  (criar a primeira vez pode, se não houver outra config da mesma ferramenta), nem os scripts de
  verificação do package.json, nem CLAUDE.md.
- Cargos que não são devs não alteram arquivos pelo terminal (melhor esforço;
  o registrar_subagente.py detecta depois qualquer alteração que escape daqui).

Existe uma cópia global (~/.claude/hooks/empresa, chamada pelo frontmatter dos agentes)
e uma no projeto (chamada pelo settings.json). O mais restritivo vence: a global
sempre decide primeiro; só se liberar, repassa a mesma entrada à cópia do projeto
(achada por CLAUDE_PROJECT_DIR ou pelo cwd da entrada só quando ele é a raiz do git,
nunca pelo cwd do processo),
que pode bloquear mais, mas nunca liberar o que a global bloqueou.

Exit 2 = bloqueia. Erro interno também bloqueia (falha fechada).
"""
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _empresa as E  # noqa: E402


def bloquear(cargo, motivo):
    print(f"Bloqueado pelo seu cargo ({cargo}): {motivo}. Se a mudança for necessária, descreva-a no "
          "relatório final para o cargo responsável aplicar.", file=sys.stderr)
    return 2


def copia_do_projeto(dados):
    """Cópia do projeto (a mesma que o settings.json chama), se existir e não for este arquivo.
    Nunca usa os.getcwd(): o cwd do processo não diz qual é o projeto. O cwd do JSON muda com `cd`
    (um `docs/.claude/hooks/politica_cargos.py` plantado rodaria fora do sandbox), então só vale
    se for a raiz do repositório git."""
    pasta = os.environ.get("CLAUDE_PROJECT_DIR") or ""
    if not pasta:
        cwd = dados.get("cwd") or ""
        rc, topo = E.git(cwd, "rev-parse", "--show-toplevel") if cwd else (1, "")
        if rc != 0 or not topo.strip() or os.path.realpath(topo.strip()) != os.path.realpath(cwd):
            return ""
        pasta = cwd
    alvo = os.path.join(pasta, ".claude", "hooks", "politica_cargos.py")
    if os.path.isfile(alvo) and os.path.realpath(alvo) != os.path.realpath(__file__):
        return alvo
    return ""


def conteudo_depois(ferramenta, entrada, antes):
    """Conteúdo do arquivo depois da edição pedida (None se não der para calcular: aí não bloqueia aqui)."""
    if ferramenta == "Write":
        return entrada.get("content") or ""
    edicoes = entrada.get("edits") if ferramenta == "MultiEdit" else [entrada]
    texto = antes
    for e in edicoes or []:
        velho, novo = e.get("old_string") or "", e.get("new_string") or ""
        if not velho or velho not in texto:
            return None
        texto = texto.replace(velho, novo) if e.get("replace_all") else texto.replace(velho, novo, 1)
    return texto


def cargo_codex_delegado(comando):
    """Extrai cargo passado ao encaminhador, inclusive em caminhos e wrappers comuns."""
    limpo = comando.replace("\\\\", "/")
    if not re.search(r"codex_delegar\.py", limpo):
        return None
    achado = re.search(r"(?:^|\s)--cargo(?:=|\s+)([a-z][a-z0-9-]*)", limpo)
    return achado.group(1) if achado else ""


def decidir(dados):
    agente = dados.get("agent_type") or ""
    cargo = agente or (sys.argv[1] if len(sys.argv) > 1 else "")
    ferramenta = dados.get("tool_name", "")
    entrada = dados.get("tool_input") or {}
    if ferramenta == "Bash" and agente:
        cmd = entrada.get("command", "") or ""
        delegado = cargo_codex_delegado(cmd)
        if delegado is not None:
            chamada_direta = re.search(r"codex-companion|(?<![\w.-])codex(?![\w.-])", cmd, re.I)
            if delegado in (E.DEVS | {"qa-engineer"}) and delegado == agente and not chamada_direta:
                pass
            else:
                return bloquear(agente, "subagentes só executam o encaminhador literal para o próprio cargo")
        elif re.search(r"codex_dele|codex-companion|(?<![\w.-])codex(?![\w.-])", cmd, re.I):
            return bloquear(agente, "subagentes não podem chamar Codex diretamente nem contornar o encaminhador")
    if not cargo or (cargo not in E.AREA_POR_CARGO and cargo not in E.DEVS):
        return 0  # sessão principal ou agente fora da empresa (Explore, Plan…)
    raiz = E.raiz_projeto(dados)

    if ferramenta == "Bash":
        cmd = entrada.get("command", "") or ""
        cargo_delegado = cargo_codex_delegado(cmd)
        if cargo_delegado is not None and cargo_delegado != cargo:
            return bloquear(cargo, "só pode encaminhar ao Codex tarefas do próprio cargo")
        if E.instala_capacidade(cmd):
            return bloquear(cargo, "instalar ou remover skill, plugin ou MCP é decisão do dono (entra por "
                                   "global/skills-externas.json do pacote ou pelo terminal dele)")
        toks = [os.path.basename(x) for x in re.split(r"[\s=<>|;&()`'\"]+", cmd) if x]
        if re.search(r"(^|[^\w-])(p?npm|bun)\s+(pkg\s+(set|delete)|set-script)\b", E.sem_aspas(cmd)):
            return bloquear(cargo, "scripts e config do package.json vão pelas ferramentas de edição, onde os "
                                   "scripts de verificação são conferidos")
        motivo = E.motivo_escrita(cmd)
        if not motivo:
            return 0
        if "package.json" in toks and not E.INSTALADORES.search(cmd):
            return bloquear(cargo, "pelo terminal, o package.json só muda instalando dependência; scripts e config "
                                   "vão pelas ferramentas de edição, onde os scripts de verificação são conferidos")
        if any(tok in ("CLAUDE.md", "CLAUDE.local.md") for tok in toks):
            return bloquear(cargo, "CLAUDE.md carrega as regras da casa em toda sessão; só o dono altera")
        if any(E.eh_config_qualidade(tok) for tok in toks):
            return bloquear(cargo, "config de lint, formatador ou scanner (e seus arquivos de ignore) só o dono "
                                   "altera; corrija o código em vez de afrouxar a verificação")
        if cargo in E.AREA_POR_CARGO:
            return bloquear(cargo, f"este cargo não altera arquivos pelo terminal ({motivo}); use as ferramentas de edição na sua área")
        if any(p.rstrip("/") in cmd for p in E.DOCS_PROIBIDOS_PARA_DEVS):
            return bloquear(cargo, "devs não alteram PRD, design, ADR, threat model nem relatórios de revisão")
        return 0

    caminho = entrada.get("file_path") or entrada.get("notebook_path") or ""
    if not caminho:
        return 0
    absoluto = os.path.join(raiz, os.path.expanduser(caminho))
    if os.path.basename(caminho) in ("CLAUDE.md", "CLAUDE.local.md"):
        return bloquear(cargo, "CLAUDE.md carrega as regras da casa em toda sessão; só o dono altera "
                               f"(pedido: {caminho})")
    rival = E.config_rival(caminho, raiz) if not os.path.exists(absoluto) else ""
    if rival:
        return bloquear(cargo, f"já existe {os.path.relpath(rival, raiz)} para a mesma ferramenta; uma config nova "
                               "pode ter precedência e afrouxar as regras. Só o dono troca a config "
                               f"(pedido: {caminho})")
    if os.path.basename(caminho) == "package.json" and os.path.isfile(absoluto) and ferramenta != "NotebookEdit":
        try:
            antes = open(absoluto, encoding="utf-8").read()
        except OSError:
            antes = ""
        depois = conteudo_depois(ferramenta, entrada, antes)
        if depois is not None and E.package_json_afrouxa(antes, depois):
            return bloquear(cargo, "scripts de verificação (lint, test, typecheck, build…) e config de lint/teste "
                                   "do package.json só o dono altera; o portão de commit confia neles. Dependências "
                                   "e outros scripts continuam liberados")
    if E.eh_config_qualidade(caminho) and os.path.exists(absoluto):
        return bloquear(cargo, "config de lint, formatador ou scanner (e seus arquivos de ignore) já existente só "
                               "o dono altera; corrija o código em vez de afrouxar a verificação. Criar a primeira vez "
                               f"é permitido (pedido: {caminho})")
    permitido, motivo = E.escrita_permitida(cargo, E.relativo(caminho, raiz))
    return 0 if permitido else bloquear(cargo, f"{motivo} (pedido: {caminho})")


def main():
    bruto = sys.stdin.read()
    dados = json.loads(bruto)
    rc = decidir(dados)
    if rc != 0:
        return 2
    projeto = copia_do_projeto(dados)
    if not projeto:
        return 0
    # mesma entrada e mesmo cargo; qualquer saída diferente de 0 bloqueia (falha fechada)
    r = subprocess.run([sys.executable, projeto, *sys.argv[1:]], input=bruto, text=True, timeout=25)
    return 0 if r.returncode == 0 else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as erro:
        print(f"Hook de política de cargos falhou ({type(erro).__name__}: {erro}); ação bloqueada por segurança.",
              file=sys.stderr)
        sys.exit(2)
