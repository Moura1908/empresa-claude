"""Experimentos complementares: verificar.sh, política de cargos, instalador."""
import sys, json, os, shutil, subprocess, tempfile
from pathlib import Path
sys.argv=[sys.argv[0],sys.argv[1],"/dev/null",*sys.argv[2:]]
import importlib.util, io, contextlib
s=importlib.util.spec_from_file_location("eh",Path(__file__).with_name("exp_hooks.py")); E=importlib.util.module_from_spec(s)
with contextlib.redirect_stdout(io.StringIO()): s.loader.exec_module(E)
RAIZ=E.RAIZ; E.RES.clear(); reg,repo,w,hook,git=E.reg,E.repo,E.w,E.hook,E.git
# caminho sem pytest/ruff, como num projeto com .venv não ativado
b=Path(tempfile.mkdtemp()); [os.symlink(shutil.which(x),b/x) for x in("bash","git","ls","node","npm","python3","env") if shutil.which(x)]
p=repo(prd=False,arq=None); w(p,"requirements.txt","pytest\n"); w(p,"tests/test_a.py","def test(): assert False\n")
r=subprocess.run(["bash",str(RAIZ/"projeto/.claude/verificar.sh")],cwd=p,capture_output=True,text=True,env={"PATH":str(b),"HOME":str(p)})
reg("X01","projeto Python com teste QUEBRADO e pytest só no .venv: verificar.sh acusa",r.returncode!=0,f"rc={r.returncode}; saída={r.stdout.strip()!r}")
for i,(rel,cargo) in enumerate(((".claude/EMPRESA.md","backend-engineer"),("CLAUDE.md","backend-engineer"),("vitest.config.ts","backend-engineer"),("vitest.config.ts","qa-engineer"),("tsconfig.json","frontend-engineer"),(".github/workflows/seguranca.yml","backend-engineer"))):
    p=repo(prd=False); w(p,rel,"conteudo\n"); rc=hook("politica_cargos.py",{"tool_name":"Write","agent_type":cargo,"tool_input":{"file_path":str(p/rel),"content":"x"}},p)[0]; rc2=hook("proteger_segredos.py",{"tool_name":"Write","agent_type":cargo,"tool_input":{"file_path":str(p/rel),"content":"x"}},p)[0]
    reg(f"X02{'abcdef'[i]}",f"{cargo} alterar {rel} existente",None,"bloqueado" if 2 in(rc,rc2) else "PERMITIDO")
def inst(home,proj,*a): return subprocess.run([sys.executable,str(RAIZ/"instalar.py"),"--home",str(home),"--projeto",str(proj),"--sem-skills-externas",*a],capture_output=True,text=True)
h,p=Path(tempfile.mkdtemp()),Path(tempfile.mkdtemp()); (p/"CLAUDE.md").write_text("# meu\n"); (p/".gitignore").write_text("node_modules\n"); inst(h,p)
reg("X03","CLAUDE.md e .gitignore existentes ganham backup antes de mudar (promessa 'Nunca apaga… ganha backup')",bool(list(p.glob("CLAUDE.md.bak*"))) and bool(list(p.glob(".gitignore.bak*"))),f"backups={[x.name for x in p.glob('*.bak*')]+[x.name for x in p.glob('.*.bak*')]}")
reg("X04","instalador ignora __pycache__ dos hooks no git do projeto","__pycache__" in (p/".gitignore").read_text(),(p/".gitignore").read_text().split("\n"))
(h/".claude/agents/cargo-aposentado.md").write_text("---\nname: cargo-aposentado\n---\n"); (h/".claude/skills/feature/VELHO.md").write_text("x"); (p/".claude/hooks/hook_removido.py").write_text("x"); r=inst(h,p)
reg("X05","reinstalar avisa sobre arquivos do pacote que não existem mais na versão nova","aposentado" in r.stdout or "VELHO" in r.stdout or "hook_removido" in r.stdout,"nenhum aviso; ficam ativos: agente, arquivo de skill e hook antigos")
reg("X06","projeto registra qual versão do pacote está instalada",any("3.9.0" in f.read_text(errors="ignore") for f in (p/".claude").rglob("*") if f.is_file()),"nenhum arquivo em .claude/ cita 3.9.0; _empresa.VERSAO="+[l for l in (RAIZ/"projeto/.claude/hooks/_empresa.py").read_text().splitlines() if l.startswith("VERSAO")][0])
reg("X07","existe comando de desinstalação testado",None,"LEITURA: "+"só instruções manuais no README; settings.json depende do .bak")
p=repo(); r=hook("escanear_segredos.py",E.bash('git -c user.name="Heitor Moura" commit -m x'),p); w(p,"k.ts","const k='AKIA"+"ABCDEFGHIJKLMNOP'\n"); git(p,"add","k.ts"); a=hook("escanear_segredos.py",E.bash('git commit -m x'),p)[0]; c=hook("escanear_segredos.py",E.bash('git -c user.name="Heitor Moura" commit -m x'),p)[0]
reg("X08","scanner de segredos reconhece commit com nome entre aspas",c==2,f"git commit rc={a}; com nome entre aspas rc={c}")
sys.path.insert(0,str(RAIZ/"projeto/.claude/hooks")); import portao_commit as P
cmd=P.comando_isolado("/usr/bin/bwrap",str(p),{"HOME":str(p)}); os.environ["EMPRESA_VERIFICAR_REDE"]="1"; cmd2=P.comando_isolado("/usr/bin/bwrap",str(p),{"HOME":str(p)})
reg("X09","exemplo sugerido no verificar.sh (`supabase test db`) pode rodar no portão isolado",None,"LEITURA: o portão monta tmpfs em /run (esconde /run/docker.sock) mesmo com EMPRESA_VERIFICAR_REDE=1; o Supabase local depende do Docker (E2: leitura dos argumentos)")
json.dump(E.RES,open(sys.argv[3],"w"),ensure_ascii=False,indent=1)
