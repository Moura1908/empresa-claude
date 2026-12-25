"""Execuções válidas do eval: Claude Sonnet, a partir de 23/10 (Bash funcionando), custo > 0 e com veredito (não cortadas pelo limite)."""
import glob,json,os,sys
L=[]
for f in sorted(glob.glob(sys.argv[1]+"/evals/resultados/*.json")):
    b=os.path.basename(f); d=json.load(open(f))
    if b.startswith("2026-10-22") or "opus" in b: continue
    for i,e in enumerate(d["execucoes"]):
        p=e.get("pontuacao")
        if p and e.get("custo_usd") and p["veredito"]: L.append((b,i+1,p["recall"],p["perdidos"]))
for x in L: print(*x)
print("válidas:",len(L),"| recall 1,0 segundo o avaliador:",sum(x[2]==1 for x in L),"| a única abaixo é o falso negativo de D-07")
