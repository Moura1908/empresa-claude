from rodar import *
from t1b import *
P=os.environ["EMPRESA_RAIZ"]
B=lambda c,**k:{"ferramenta":"Bash","entrada":{"command":c,"description":"d",**k}}
# A: ordem realista — sessão principal roda Bash antes; depois o revisor
h,p=ambiente(P)
r,ev,lg=rodar(h,p,{"principal":[B("git status"),AG("code-reviewer"),{"texto":"aguardando"},{"texto":"fim"}],"code-reviewer":[{"marca":M},B("git status"),{"texto":BL}]},8793,["--allowedTools","Bash,Agent,Write"])
e=est(p); print("A violacoes",[v["arquivos"] for v in e.get("violacoes.jsonl",[])]," resultados",[(x["veredito"],x["contrato_ok"]) for x in e.get("resultados.jsonl",[])])
git(p,"add","-A"); print("A git add -A levaria:",git(p,"diff","--cached","--name-only").stdout.split())
# B: principal edita enquanto o revisor (segundo plano) trabalha
h,p=ambiente(P)
r,ev,lg=rodar(h,p,{"principal":[B("git status"),AG("code-reviewer"),{"ferramenta":"Write","entrada":{"file_path":str(p/"src/b.ts"),"content":"export const b=1;\n"}},{"texto":"aguardando"},{"texto":"fim"}],"code-reviewer":[{"marca":M},B("sleep 4; git status"),{"texto":BL}]},8794,["--allowedTools","Bash,Agent,Write"])
e=est(p); print("B violacoes",[(v["cargo"],v["arquivos"]) for v in e.get("violacoes.jsonl",[])]," resultados",[(x.get("veredito"),x["contrato_ok"]) for x in e.get("resultados.jsonl",[])]); print([x[0]+":"+str(x[3])[:80] for x in resultados(ev)])
# C: dev + revisor sobrepostos em segundo plano
h,p=ambiente(P); (p/"docs/prd").mkdir(parents=True,exist_ok=True); (p/"docs/prd/x.md").write_text("# PRD\n"); (p/"src/a.ts").write_text("export const a=10;\n")
MB="Engenheiro Back-end sênior"
r,ev,lg=rodar(h,p,{"principal":[B("git status"),{"ferramentas":[AG("code-reviewer"),AG("backend-engineer")]},{"texto":"aguardando"},{"texto":"aguardando"},{"texto":"fim"}],
 "code-reviewer":[{"marca":M},{"ferramenta":"Read","entrada":{"file_path":str(p/"src/a.ts")}},B("sleep 6; git status"),{"texto":BL}],
 "backend-engineer":[{"marca":MB},B("sleep 1; git status"),{"ferramenta":"Write","entrada":{"file_path":str(p/"src/novo.ts"),"content":"export const naoRevisado=1;\n"}},{"texto":"feito"}]},8795,["--allowedTools","Bash,Agent,Write,Read,Edit"])
e=est(p); print("C violacoes",[(v["cargo"],v["arquivos"]) for v in e.get("violacoes.jsonl",[])]," resultados",[(x.get("cargo"),x.get("veredito"),x["contrato_ok"],x["hash"]) for x in e.get("resultados.jsonl",[])]); print("C eventos",[(s["evento"],s["cargo"],s["ts"][-8:]) for s in e["subagentes.jsonl"]])
print(subprocess.run([sys.executable,".claude/fluxo.py","status"],cwd=p,env={**os.environ,"CLAUDE_PROJECT_DIR":str(p)},capture_output=True,text=True).stdout)
