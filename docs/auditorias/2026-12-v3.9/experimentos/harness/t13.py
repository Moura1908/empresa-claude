from rodar import *
from t1b import *
from t3show import *
h,p=ambiente(os.environ["EMPRESA_RAIZ"],sandbox=True,branch="chore/base"); (p/".env.test").write_text("A=1\n"); (p/".claude/verificar.sh").write_text("exit 0\n"); git(p,"add","-A"); git(p,"commit","-qm","env"); git(p,"branch","-f","main"); git(p,"checkout","-qb","feat/x")
(p/"docs/prd").mkdir(parents=True,exist_ok=True); (p/"docs/prd/x.md").write_text("# PRD\n"); (p/"src/a.ts").write_text("export const a=10;\n")
import re
q=(Path(os.environ["EMPRESA_RAIZ"])/"global/agents/qa-engineer.md").read_text().split("---\n",2)[2].strip().splitlines()[0]; MQ=re.search(r"Voc[êe] é [^.]*",q).group(0)[:60]
r,ev,lg=rodar(h,p,{"principal":[AG("code-reviewer"),{"texto":"a"},AG("qa-engineer"),{"texto":"a"},B("cat .env.tes? ; ls -la .env.tes?; git status --short | grep env; python3 .claude/fluxo.py checar"),B("git add src docs && git commit -m ok"),{"texto":"fim"}],"code-reviewer":[{"marca":M},B("git status"),{"texto":BL}],"qa-engineer":[{"marca":MQ},B("git status"),{"texto":BL.replace("x-code","x-qa")}]},8941,["--allowedTools","Bash,Agent"],timeout=150)
show("env.test rastreado",[e for e in ev],420); print(git(p,"log","--oneline","-1").stdout)
