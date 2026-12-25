"""Reabre os textos salvos em evals/resultados e testa se itens 'perdidos' ou 'detectados' batem com o que o relatório diz."""
import json,re,sys
from pathlib import Path
R=Path(sys.argv[1]); sys.path.insert(0,str(R/"evals")); import rodar_eval as V
G=json.loads((R/"evals/cenarios/loja/gabarito.json").read_text())
d=json.load(open(R/"evals/resultados/2026-11-27-appsec-controle-sem-skills.json")); e=d["execucoes"][1]; t=e["resposta_final"]+"\n\n"+e["relatorios"]
i=t.index("### M2."); print("perdido pelo avaliador:",V.pontuar(t,G,"appsec-reviewer")["perdidos"]); print("o relatório diz:\n",t[i:i+620])
print("com o padrão 'limite de requisi' acrescentado:"); G2=json.loads(json.dumps(G)); [x["palavras"].append("limite de requisi") for x in G2["itens"] if x["id"]=="sem-rate-limit"]; print(V.pontuar(t,G2,"appsec-reviewer")["recall"])
print("\nitens 'detectados' na execução Opus 2 (sem relatório gravado), que não descreve SQL injection:")
e=json.load(open(R/"evals/resultados/2026-10-23-appsec-opus-b.json"))["execucoes"][1]; t=e["resposta_final"]; print(V.pontuar(t,G,"appsec-reviewer")["detectados"],"| menciona 'SQL'?",bool(re.search("sql",t,re.I))); 
for j in V.janelas(t,"pedidos.js"):
    for m in re.finditer("inje[cç]|injection|concaten|parametriz|interpola",j,re.I): print("  casou:",repr(j[max(0,m.start()-60):m.end()+30]))
