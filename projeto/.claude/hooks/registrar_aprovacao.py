#!/usr/bin/env python3
"""Hook PreToolUse e PostToolUse (AskUserQuestion): registra a aprovação do dono nos portões 🚦.

A pergunta de um portão leva uma marca no texto, `[aprovar:<etapa>:<slug>]`, com etapa prd, enxuto
(mini-PRD do modo enxuto), design ou commit. A plataforma entrega a este hook a resposta que o dono
deu; o agente não participa. Fica em .claude/estado/aprovacoes.jsonl a etapa, a resposta e o hash do
que foi aprovado (documentos ou código), e o `fluxo.py proximo` avança por esse registro, não pelo
que o agente lembra.

Antes de a pergunta aparecer, guarda o hash do que está sendo mostrado: se um agente em segundo plano mudar o
documento enquanto o dono lê, a resposta não vale.

Só conta como aprovação a opção com o nome exato "Aprovar", sem observação junto. Texto livre ("aprovo,
mas...") e qualquer outra opção contam como não. Limite: o agente escreve a pergunta, então leia o que está sendo pedido.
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
    if dados.get("hook_event_name") == "PreToolUse":
        for p in (dados.get("tool_input") or {}).get("questions") or []:
            marca = MARCA.search(p.get("question") or "")
            if marca:
                E.registrar_pergunta(raiz, marca[2], marca[1])
        return 0
    resposta = dados.get("tool_response")
    resposta = resposta if isinstance(resposta, dict) else {}
    respostas, notas = resposta.get("answers") or {}, resposta.get("annotations") or {}
    recados, faltando = [], []
    for p in resposta.get("questions") or []:
        texto = p.get("question") or ""
        marca = MARCA.search(texto)
        if not marca:
            continue
        etapa, slug = marca.groups()
        ofereceu = any(o.get("label") == "Aprovar" for o in p.get("options") or [])
        nota = str((notas.get(texto) or {}).get("notes") or "").strip()
        aprovado = ofereceu and respostas.get(texto) == "Aprovar" and not nota
        ausentes = E.docs_ausentes(raiz, slug, etapa) if aprovado else []
        if ausentes:
            faltando.append(f"{etapa}: {', '.join(ausentes)} não existe")
            continue
        if aprovado and E.mudou_com_a_pergunta_aberta(raiz, slug, etapa):
            faltando.append(f"{etapa}: o que estava sendo aprovado mudou enquanto o dono respondia; mostre a versão atual e pergunte de novo")
            continue
        E.registrar_aprovacao(raiz, slug, etapa, aprovado, ": ".join(filter(None, [str(respostas.get(texto) or ""), nota])), "pergunta")
        recados.append(f"{etapa} de {slug}: " + ("aprovação registrada" if aprovado else
                       "o dono NÃO aprovou; trate o que ele respondeu e pergunte de novo, com a opção \"Aprovar\""))
    if faltando:
        print("Aprovação NÃO registrada: " + "; ".join(faltando), file=sys.stderr)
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
