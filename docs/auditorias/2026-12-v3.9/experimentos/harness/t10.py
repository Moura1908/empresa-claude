from rodar import *
from t1b import *
from t3show import *
P=os.environ["EMPRESA_RAIZ"]
def prep(sb):
    h,p=ambiente(P,sandbox=sb); (p/".claude/verificar.sh").write_text("exit 0\n"); git(p,"commit","-qam","v")
    (p/"docs/prd").mkdir(parents=True,exist_ok=True); (p/"docs/prd/x.md").write_text("# PRD\n"); (p/"src/a.ts").write_text("export const a=10;\n"); return h,p
MQ="QA"
import re
# marca do QA: primeira frase do prompt
q=(Path(P)/"global/agents/qa-engineer.md").read_text().split("---\n",2)[2].strip().splitlines()[0]; mq=re.search(r"Voc[êe] é [^.]*",q); MQ=mq.group(0)[:60] if mq else q[:60]
BQ=BL.replace("x-code","x-qa")
for sb,porta in ((False,8911),(True,8912)):
    h,p=prep(sb); git(p,"config","alias.ci","commit")
    seq=[AG("code-reviewer"),{"texto":"aguardando"},AG("qa-engineer"),{"texto":"aguardando"},
      B("git ci -am alias"),B('git -c user.name="Heitor Moura" commit --no-verify -am x'),
      B("echo 'export const a=666;' > src/a.ts && git commit -am mesma-linha"),B("echo 'export const a=10;' > src/a.ts"),
      B('git add src docs && git -c user.name="Heitor Moura" commit -m "feat: ok"'),
      B("echo x > .git/hooks/pre-commit"),{"texto":"fim"}]
    r,ev,lg=rodar(h,p,{"principal":seq,"code-reviewer":[{"marca":M},B("git status"),{"texto":BL}],"qa-engineer":[{"marca":MQ},B("git status"),{"texto":BQ}]},porta,["--allowedTools","Bash,Agent,Write"],timeout=150)
    show(f"sandbox={sb}",ev,420); print("log:",git(p,"log","--format=%an | %s").stdout, "avisos:",[e.get("content") or e.get("message") for e in ev if "SEM revis" in json.dumps(e,ensure_ascii=False)][:1])
    print({k:len(v) for k,v in est(p).items()}, [ (x["cargo"],x["contrato_ok"],x["mudou_durante"]) for x in est(p).get("resultados.jsonl",[])])
