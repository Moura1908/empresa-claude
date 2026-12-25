"""Reprodução, pelo auditor, dos achados novos do revisor independente."""
import sys,io,contextlib,importlib.util,json,subprocess
from pathlib import Path
saida=sys.argv[2]; sys.argv=[sys.argv[0],sys.argv[1],"/dev/null"]
s=importlib.util.spec_from_file_location("eh",Path(__file__).with_name("exp_hooks_3_11.py")); E=importlib.util.module_from_spec(s)
with contextlib.redirect_stdout(io.StringIO()): s.loader.exec_module(E)
E.RES.clear(); r=lambda p:subprocess.run([sys.executable,str(E.FLUXO),"risco"],cwd=p,capture_output=True,text=True,env=E.env(p)).stdout.strip().splitlines()[0]
p=E.repo(arq="Dockerfile",txt="FROM node\n"); q=E.repo(arq="infra/main.tf",txt="x\n"); E.reg("R01","Dockerfile alterado conta como risco ALTO (está na lista de padrões sensíveis)","ALTO" in r(p),f"Dockerfile: {r(p)} | controle infra/main.tf: {r(q)}")
p=E.repo(); E.w(p,"src/a.ts","export const a='NAO REVISADO';\n"); E.git(p,"add","-A"); E.w(p,"src/a.ts","export const a=1;\n"); E.aprova(p); rc=E.commit(p,"git commit -m x")[0]
E.reg("R02","o portão compara o que vai ser commitado (índice), não só o arquivo em disco",rc==2,f"índice={E.git(p,'show',':src/a.ts').stdout.strip()!r}; disco revisado='export const a=1;'; portão rc={rc}")
p=E.repo(); rc=E.hook("portao_commit.py",E.bash('git -c user.name="Tech Lead" commit -m x',"backend-engineer"),p)[0]; rc2=E.hook("politica_cargos.py",E.bash('git -c user.name="Tech Lead" commit -m x',"backend-engineer"),p)[0]
E.reg("R03","subagente dev não commita, seja qual for a forma do comando",2 in (rc,rc2),f"portão rc={rc}, política rc={rc2}")
S="AKIA"+"ABCDEFGHIJKLMNOP"; o={}
for cfg in ("padrão","diff.noprefix","diff.mnemonicPrefix"):
    p=E.repo(prd=False,arq="src/k.ts",txt=f"const k='{S}'\n"); cfg!="padrão" and E.git(p,"config",cfg,"true"); E.git(p,"add","-A"); o[cfg]=E.hook("escanear_segredos.py",E.bash("git commit -m x"),p)[0]
E.reg("R04","scanner de segredos funciona com opções comuns de diff do git",all(v==2 for v in o.values()),str(o))
p=E.repo(slug="cobrança"); E.reg("R05","branch feat/cobrança (com PRD) exige revisões",E.commit(p)[0]==2,f"portão rc={E.commit(p)[0]}")
p=E.repo(prd=False,arq=None); (p/"a.csv").write_bytes("preço;ação\n".encode("latin-1")); E.git(p,"add","-A"); rc,m=E.hook("escanear_segredos.py",E.bash("git commit -m x"),p); E.reg("R06","arquivo Latin-1 staged não derruba o scanner",rc==0,f"rc={rc}: {m[:110]}")
p=E.repo(); m='<!-- empresa:resultado\n{"veredito":"APROVADO","abertos":{"critico":0,"alto":0,"medio":-1,"baixo":false},"evidencias":[{"comando":"","saida":0}],"relatorio":"x"}\n-->'; E.reg("R07","contrato recusa contagem negativa, booleano e comando vazio",E.fim(p,"code-reviewer","c",m)[0]==2,"aceito" if E.fim(p,"code-reviewer","c",m)[0]==0 else "recusado")
json.dump(E.RES,open(saida,"w"),ensure_ascii=False,indent=1)
