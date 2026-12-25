import sys,os; sys.path.insert(0,"/home/claude/aud/h9")
from rodar import *
from t1b import *
from t3show import *
P=os.environ["EMPRESA_RAIZ"]
h,p=ambiente(P)
r,ev,lg=rodar(h,p,{"principal":[AG("code-reviewer"),{"texto":"aguardando"},{"ferramenta":"SendMessage","entrada":{"to":"@AGENTE","message":"revise de novo","summary":"revise de novo"}},{"texto":"aguardando"},{"texto":"fim"},{"texto":"fim"}],"code-reviewer":[{"marca":M},B("git status"),{"texto":BL},B("git log -1"),{"texto":BL}]},8901,["--allowedTools","Bash,Agent,Write,SendMessage"])
show("retomada",ev,200)
for s in est(p)["subagentes.jsonl"]: print(s["evento"],s["agent_id"],s["ts"])
print(len(est(p).get("resultados.jsonl",[])))
