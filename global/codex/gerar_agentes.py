#!/usr/bin/env python3
"""Gera arquivos TOML nativos para o Codex a partir dos prompts oficiais da empresa."""
import json
import re
from pathlib import Path

MARCADOR = "# empresa-codex: gerado por instalar.py — não edite à mão"
DEV = {"backend-engineer", "frontend-engineer", "database-engineer", "devops-engineer", "observability-engineer"}
ESFORCO = {"opus": "medium", "sonnet": "medium", "haiku": "low"}


def ler_agente(caminho):
    """Separa frontmatter e corpo sem depender de parser YAML externo."""
    texto = caminho.read_text(encoding="utf-8")
    partes = texto.split("---", 2)
    if len(partes) != 3 or partes[0].strip():
        raise ValueError(f"Frontmatter inválido em {caminho}")
    campos = {}
    for linha in partes[1].splitlines():
        encontrado = re.match(r"^(name|description|model):\s*(.*)$", linha)
        if encontrado:
            valor = encontrado.group(2).strip()
            if len(valor) > 1 and valor[0] in "\"'" and valor[-1] == valor[0]:
                valor = valor[1:-1]
            campos[encontrado.group(1)] = valor
    if not all(campo in campos for campo in ("name", "description", "model")):
        raise ValueError(f"Frontmatter sem name, description ou model: {caminho}")
    return campos, partes[2].strip()


def fonte_cargo(raiz, cargo):
    """Usa prompts integrais de execução preservados e os prompts atuais dos demais."""
    pasta = "codex/cargos" if cargo in DEV else "agents"
    return raiz / "global" / pasta / f"{cargo}.md"


def traduzir_ferramentas(texto):
    """Acrescenta equivalências operacionais para ferramentas exclusivas do Claude Code."""
    return (texto.rstrip() + "\n\n## Adaptação ao Codex\n"
            "Use leitura e edição de arquivos pelas ferramentas disponíveis no Codex; não invoque ferramentas exclusivas do Claude Code. "
            "Siga as skills aplicáveis em ~/.agents/skills e registre verificações com comando e código de saída. "
            "Se estas instruções mandarem usar `codex_delegar.py` ou um encaminhador, ignore essa parte: você já é o Codex; "
            "escreva você mesmo os arquivos da tarefa, respeitando a lista recebida.")


def gerar_toml(cargo, campos, corpo):
    """Serializa como strings TOML básicas escapadas, seguras para aspas e barras."""
    nome = cargo.replace("-", "_")
    esforco = ESFORCO.get(campos["model"])
    if not esforco:
        raise ValueError(f"Modelo não mapeado para {cargo}: {campos['model']}")
    instrucoes = traduzir_ferramentas(corpo)
    return (f"{MARCADOR}\nname = {json.dumps(nome, ensure_ascii=False)}\n"
            f"description = {json.dumps(campos['description'], ensure_ascii=False)}\n"
            f"developer_instructions = {json.dumps(instrucoes, ensure_ascii=False)}\n"
            f"model_reasoning_effort = {json.dumps(esforco)}\n")


def gerar(raiz, destino=None):
    """Gera os 13 cargos; retorna pares (nome, conteúdo) para instalação ou testes."""
    raiz = Path(raiz)
    cargos = sorted(p.stem for p in (raiz / "global/agents").glob("*.md"))
    arquivos = {}
    for cargo in cargos:
        campos, corpo = ler_agente(fonte_cargo(raiz, cargo))
        arquivos[f"{cargo.replace('-', '_')}.toml"] = gerar_toml(cargo, campos, corpo)
    if destino is not None:
        destino = Path(destino)
        destino.mkdir(parents=True, exist_ok=True)
        for nome, conteudo in arquivos.items():
            (destino / nome).write_text(conteudo, encoding="utf-8")
    return arquivos


if __name__ == "__main__":
    print("\n".join(gerar(Path(__file__).resolve().parents[2])))
