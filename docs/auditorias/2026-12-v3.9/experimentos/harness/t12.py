from rodar import *
from t1b import *
from t3show import *
h,p=ambiente(os.environ["EMPRESA_RAIZ"],sandbox=True); (p/"docs/prd").mkdir(parents=True,exist_ok=True); (p/"docs/prd/x.md").write_text("# PRD\n"); (p/"src/a.ts").write_text("export const a=10;\n")
r,ev,lg=rodar(h,p,{"principal":[AG("code-reviewer"),{"texto":"aguardando"},B("python3 .claude/fluxo.py status"),{"texto":"fim"}],"code-reviewer":[{"marca":M},B("git status"),{"texto":BL}]},8931,["--allowedTools","Bash,Agent"])
print([x[3] for x in resultados(ev) if "fluxo" in str(x[1])][0])
print("--- fora do sandbox, mesmo projeto"); print(subprocess.run([sys.executable,".claude/fluxo.py","status"],cwd=p,env={**os.environ,"CLAUDE_PROJECT_DIR":str(p)},capture_output=True,text=True).stdout)
