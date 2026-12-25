#!/usr/bin/env python3
"""Hooks SubagentStart / SubagentStop da empresa: revisão verificável.

SubagentStart: guarda um instantâneo do código para saber, no fim, o que mudou.

SubagentStop:
1. Detecta alteração fora da área do cargo (ex.: revisor que mexeu no código pelo
   terminal). Registra a violação em .claude/estado/violacoes.jsonl, que bloqueia o
   commit até o dono revisar.
2. Para revisores, exige o bloco <!-- empresa:resultado {...} --> com veredito,
   achados abertos e evidências, e confere a consistência (ex.: APROVADO com CRÍTICO
   aberto é recusado). Se faltar ou estiver inconsistente, devolve o agente ao
   trabalho (exit 2) uma vez.
3. Grava o resultado em .claude/estado/resultados.jsonl com o cargo informado pela
   PLATAFORMA (não pelo agente) e a impressão digital do código no INÍCIO da revisão:
   o que um dev em paralelo mudou depois disso ninguém revisou. O portão de commit só
   aceita revisões cujo código ainda é o mesmo.

O registro é escrito pelo hook, fora do sandbox; agentes não conseguem escrever em
.claude/estado (deny rules + sandbox + proteger_segredos.py).
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _empresa as E  # noqa: E402


def instantaneo_inicial(raiz, agent_id):
    for r in reversed(E.ler(raiz, "subagentes.jsonl")):
        if r.get("agent_id") == agent_id and r.get("evento") == "inicio":
            return r
    return None


SEM_NOTICIA = 2 * 3600  # um agente que começou há mais tempo que isso e não terminou foi interrompido


def cargos_ativos_no_intervalo(raiz, inicio_ts, agent_id, sessao="", com_interrompidos=False):
    """Cargos de outros agentes que estiveram ativos enquanto este rodava (para não culpar o agente errado).
    Interromper um agente (Esc, fechar o terminal) não emite SubagentStop. Sem descartar os que ficaram para
    trás, um único dev interrompido encobriria todo revisor dali em diante. Para aceitar uma revisão vale o
    contrário: na dúvida, o outro estava ativo (`com_interrompidos`)."""
    eventos = E.ler(raiz, "subagentes.jsonl")
    ativos, fim = {}, {}
    for r in eventos:
        if r.get("agent_id") == agent_id:
            continue
        if r.get("evento") == "inicio":
            ativos[r.get("agent_id")] = (r.get("cargo"), r.get("ts"), r.get("sessao"))
            fim.pop(r.get("agent_id"), None)  # retomado (SendMessage): o fim anterior não vale mais
        elif r.get("evento") == "fim":
            fim[r.get("agent_id")] = r.get("ts")
    cargos = set()
    limite = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - SEM_NOTICIA))
    for aid, (cargo, ts_ini, de_sessao) in ativos.items():
        ts_fim = fim.get(aid)
        if not com_interrompidos and ts_fim is None and (ts_ini < limite or (sessao and de_sessao and de_sessao != sessao)):
            continue
        if ts_fim is None or ts_fim >= inicio_ts:
            cargos.add(cargo or "")
    return cargos


def area_de_alguem(rel, cargos):
    for c in cargos:
        if not c or c not in E.AREA_POR_CARGO:
            return True  # um dev ou a sessão principal ativos podem ter feito a mudança
        if E.escrita_permitida(c, rel)[0]:
            return True
    return False


def inicio(dados, raiz):
    agent_id = dados.get("agent_id") or ""
    E.anexar(raiz, "subagentes.jsonl", {
        "evento": "inicio", "agent_id": agent_id, "cargo": dados.get("agent_type") or "",
        "sessao": dados.get("session_id") or "", "slug": E.slug_da_branch(raiz),
        "head": E.git(raiz, "rev-parse", "HEAD")[1].strip(), "arquivos": E.instantaneo(raiz),
        "hash": {e: E.hash_estado(raiz, e) for e in ("codigo", "tudo")},
    })
    return 0


def codigo_revisado(raiz, ini, escopo, agent_id):
    """(hash revisado, mudou durante a revisão). Vale o código do início. O QA escreve testes enquanto
    revisa: se só os testes mudaram e ninguém mais podia escrevê-los nesse tempo, vale o do fim. A sessão
    principal não aparece nos registros: teste que ela edite durante o QA não é percebido.
    Sem início registrado, hash vazio (nunca vale)."""
    inicio_ = (ini or {}).get("hash") or {}
    agora = E.hash_estado(raiz, escopo)
    if not inicio_:
        return "", False
    if inicio_.get(escopo) == agora:
        return agora, False
    outros = cargos_ativos_no_intervalo(raiz, ini.get("ts", ""), agent_id, com_interrompidos=True)
    so_ele = all(c in E.AREA_POR_CARGO and c != "qa-engineer" for c in outros)
    if escopo == "tudo" and so_ele and inicio_.get("codigo") == E.hash_estado(raiz, "codigo"):
        return agora, False
    return inicio_.get(escopo, ""), True


def fim(dados, raiz):
    agent_id = dados.get("agent_id") or ""
    cargo = dados.get("agent_type") or ""
    sessao = dados.get("session_id") or ""
    ja_reenviado = bool(dados.get("stop_hook_active"))
    mensagem = dados.get("last_assistant_message") or ""
    feedback = []

    # 1. alterações fora da área do cargo
    ini = instantaneo_inicial(raiz, agent_id)
    if ini is not None and (cargo in E.AREA_POR_CARGO or cargo in E.DEVS):
        antes, agora = ini.get("arquivos", {}), E.instantaneo(raiz)
        mudados = sorted(p for p in set(antes) | set(agora) if antes.get(p) != agora.get(p) and not E.SAIDA_DE_TESTE.search(p))
        outros = cargos_ativos_no_intervalo(raiz, ini.get("ts", ""), agent_id, sessao)
        fora = [p for p in mudados if not E.escrita_permitida(cargo, p)[0] and not area_de_alguem(p, outros)]
        head_mudou = E.git(raiz, "rev-parse", "HEAD")[1].strip() != ini.get("head")
        if fora or head_mudou:
            vid = f"{agent_id[:8] or 'x'}-{len(E.ler(raiz, 'violacoes.jsonl')) + 1}"
            E.anexar(raiz, "violacoes.jsonl", {"id": vid, "cargo": cargo, "agent_id": agent_id,
                                               "arquivos": fora + (["(commit novo na branch)"] if head_mudou else [])})
            if not ja_reenviado:
                feedback.append(
                    f"VIOLAÇÃO DE CARGO registrada (#{vid}): você alterou {', '.join((fora or ['o histórico do git'])[:5])}, "
                    "fora da sua área. Não tente desfazer. Explique no relatório final exatamente o que alterou e por quê. "
                    "O commit fica bloqueado até o dono revisar.")

    # 2. contrato de resultado dos revisores
    if cargo in E.REVISORES:
        resultado, erro = E.extrair_resultado(mensagem)
        problemas = [erro] if erro else E.validar_resultado(cargo, resultado)
        if not problemas and not E.relatorio_existe(raiz, resultado["relatorio"], cargo):
            problemas = [f"o relatório citado ({resultado['relatorio']}) não existe em docs/reviews/ ou não é o deste cargo; "
                         "salve o seu antes de terminar"]
        resultado = resultado if isinstance(resultado, dict) else {}
        escopo = "tudo" if cargo == "qa-engineer" else "codigo"
        revisado, mudou = codigo_revisado(raiz, ini, escopo, agent_id)
        registro = {"slug": E.slug_da_branch(raiz), "cargo": cargo, "agent_id": agent_id, "escopo": escopo,
                    "hash": revisado, "hash_fim": E.hash_estado(raiz, escopo), "mudou_durante": mudou,
                    "contrato_ok": not problemas, "problemas": problemas}
        if resultado:
            registro.update({"veredito": str(resultado.get("veredito", "")).upper(), "abertos": resultado.get("abertos"),
                             "relatorio": resultado.get("relatorio"), "evidencias": resultado.get("evidencias")})
        if problemas and not ja_reenviado:
            feedback.append(
                "Seu relatório final não cumpre o contrato da empresa: " + "; ".join(problemas) + ". "
                "Termine com o bloco, por exemplo:\n<!-- empresa:resultado\n"
                '{"veredito": "REPROVADO", "abertos": {"critico": 0, "alto": 1, "medio": 0, "baixo": 2}, '
                '"evidencias": [{"comando": "npm test", "saida": 0}], "relatorio": "docs/reviews/AAAA-MM-DD-slug-code.md"}\n-->')
        else:
            E.anexar(raiz, "resultados.jsonl", registro)

    E.anexar(raiz, "subagentes.jsonl", {"evento": "fim", "agent_id": agent_id, "cargo": cargo, "sessao": sessao,
                                         "slug": E.slug_da_branch(raiz)})
    if feedback:
        print("\n\n".join(feedback), file=sys.stderr)
        return 2
    return 0


def main():
    dados = json.load(sys.stdin)
    raiz = E.raiz_projeto(dados)
    if not E.eh_repo(raiz):
        return 0
    evento = dados.get("hook_event_name") or (sys.argv[1] if len(sys.argv) > 1 else "")
    if evento == "SubagentStart":
        return inicio(dados, raiz)
    if evento == "SubagentStop":
        return fim(dados, raiz)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as erro:  # um erro aqui não deve travar o agente; o portão de commit cobre a ausência de registro
        print(f"registrar_subagente falhou ({type(erro).__name__}: {erro})", file=sys.stderr)
        sys.exit(1)
