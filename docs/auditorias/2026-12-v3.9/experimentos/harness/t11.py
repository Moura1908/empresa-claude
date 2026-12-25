from rodar import *
from t1b import *
from t3show import *
h,p=ambiente(os.environ["EMPRESA_RAIZ"],sandbox=True,branch="chore/x"); (p/".claude/verificar.sh").write_text("exit 0\n"); git(p,"commit","-qam","v"); (p/"src/a.ts").write_text("export const a=10;\n")
r,ev,lg=rodar(h,p,{"principal":[B("ls -la . .claude; git status --short; env | grep -i claude"),B("git add src"),B("git commit -m x"),{"texto":"fim"}]},8921,["--allowedTools","Bash"])
show("fantasmas",ev,3500); print(git(p,"show","--stat","--format=%s").stdout, [e for e in ev if e.get("type")=="system" and e.get("subtype")!="init"][:3])
