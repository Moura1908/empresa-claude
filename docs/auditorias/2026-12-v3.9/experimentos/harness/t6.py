"""Mede o contexto fixo REAL enviado pelo Claude Code: sem empresa, com empresa, com as 86 skills externas; sessão principal e subagentes."""
from rodar import *
from t1b import *
from t3show import *
P=os.environ["EMPRESA_RAIZ"]; EXT=os.environ["SKILLS_EXT"]  # pasta .claude/skills de uma instalação com skills externas
tam=lambda l: {"system":l["system_chars"],"tools":l["tools_chars"],"mensagens":len(json.dumps(l["messages"],ensure_ascii=False))}
MARCAS={"code-reviewer":"Revisor de Código sênior","appsec-reviewer":"você é o **AppSec","tech-writer":"Technical Writer","frontend-engineer":"Engenheiro Front-end sênior"}
MARCAS["appsec-reviewer"]="AppSec Reviewer"
out={}
for nome,pac,ext in (("sem empresa",None,None),("com empresa",P,None),("com empresa + 86 skills",P,EXT)):
    h,p=ambiente(pac,skills_ext=ext)
    rot={"principal":[{"ferramentas":[AG(c) for c in MARCAS]} if pac else AG("general-purpose"),{"texto":"a"},{"texto":"b"},{"texto":"c"},{"texto":"d"},{"texto":"e"}]}
    if pac: rot.update({c:[{"marca":m},{"texto":BL}] for c,m in MARCAS.items()})
    r,ev,lg=rodar(h,p,rot,8830+len(out),["--allowedTools","Bash,Agent"])
    vis={}
    for l in lg:
        if l["quem"] not in vis: vis[l["quem"]]=tam(l)
    out[nome]=vis
    for q,v in vis.items(): t=sum(v.values()); print(f"{nome:26} {q:18} system={v['system']:6} tools={v['tools']:6} mensagens={v['mensagens']:6} total={t:6} chars ~{t//4} tok")
    json.dump(lg,open(f"/tmp/ctx_{len(out)}.json","w"),ensure_ascii=False)
json.dump(out,open("../../evidencias/contexto_fixo.json","w"),ensure_ascii=False,indent=1)
