#!/usr/bin/env python3
"""Hook PostToolUse (AskUserQuestion): registra a aprovação do dono nos portões 🚦.

A pergunta de um portão leva uma marca no texto, `[aprovar:<etapa>:<slug>]`, com etapa prd, enxuto
(mini-PRD do modo enxuto), design ou commit. A plataforma entrega a este hook a resposta que o dono
deu; o agente não participa. Fica em .claude/estado/aprovacoes.jsonl a etapa, a resposta e o hash do
que foi aprovado (documentos ou código), e o `fluxo.py proximo` avança por esse registro, não pelo
que o agente lembra.

Só conta como aprovação a opção com o nome exato "Aprovar". Texto livre ("aprovo, mas...") e qualquer
outra opção contam como não. Limite: o agente escreve a pergunta, então leia o que está sendo pedido.
Quem aprovar sem passar pela pergunta usa `fluxo.py aprovar <etapa>` no próprio terminal.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _empresa as E  # noqa: E402

MARCA = re.compile(r"\[aprovar:(prd|enxuto|design|commit):([\w.-]+)\]")


def main():
    dados = json.load(sys.stdin)
    if dados.get("tool_name") != "AskUserQuestion" or dados.get("agent_type"):
        return 0
    raiz = E.raiz_projeto(dados)
    resposta = dados.get("tool_response")
    resposta = resposta if isinstance(resposta, dict) else {}
    respostas = resposta.get("answers") or {}
    recados, faltando = [], []
    for p in resposta.get("questions") or []:
        texto = p.get("question") or ""
        marca = MARCA.search(texto)
        if not marca:
            continue
        etapa, slug = marca.groups()
        ofereceu = any(o.get("label") == "Aprovar" for o in p.get("options") or [])
        aprovado = ofereceu and respostas.get(texto) == "Aprovar"
        ausentes = E.docs_ausentes(raiz, slug, etapa) if aprovado else []
        if ausentes:
            faltando.append(f"{etapa}: {', '.join(ausentes)} não existe")
            continue
        E.registrar_aprovacao(raiz, slug, etapa, aprovado, str(respostas.get(texto) or ""), "pergunta")
        recados.append(f"{etapa} de {slug}: " + ("aprovação registrada" if aprovado else
                       "o dono NÃO aprovou; trate o que ele respondeu e pergunte de novo, com a opção \"Aprovar\""))
    if faltando:
        print("Aprovação NÃO registrada, porque o documento aprovado precisa existir: " + "; ".join(faltando), file=sys.stderr)
        return 2
    if recados:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": "; ".join(recados)}}))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as erro:
        print(f"Registro da aprovação falhou ({type(erro).__name__}: {erro}); ela não vale até ser registrada.", file=sys.stderr)
        sys.exit(2)
