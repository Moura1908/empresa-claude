"""Latência dos hooks por chamada (Bash comum e Write), em projetos com N arquivos alterados. Mediana de 7."""
import json,os,statistics,subprocess,sys,tempfile,time
from pathlib import Path
R=Path(sys.argv[1]); 
def git(p,*a): subprocess.run(["git",*a],cwd=p,capture_output=True)
def rodar(cmds,dados,p):
    t=time.perf_counter(); ps=[subprocess.Popen(c,shell=True,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,env={**os.environ,"CLAUDE_PROJECT_DIR":str(p)}) for c in cmds]
    for x in ps: x.stdin.write(json.dumps(dados).encode()); x.stdin.close()
    for x in ps: x.wait()
    return (time.perf_counter()-t)*1000
out={}
s=json.loads((R/"projeto/.claude/settings.json").read_text())["hooks"]
def cmds(ev,ferr): return [h["command"] for g in s[ev] if ferr in g.get("matcher","").split("|") for h in g["hooks"]]
for n in (1,200):
    p=Path(tempfile.mkdtemp()); git(p,"init","-q","-b","main"); subprocess.run([sys.executable,str(R/"instalar.py"),"--home",tempfile.mkdtemp(),"--so-projeto",str(p)],capture_output=True); git(p,"add","-A"); git(p,"-c","user.email=a@a","-c","user.name=a","commit","-qm","b"); git(p,"checkout","-qb","feat/x"); (p/"src").mkdir()
    for i in range(n): (p/f"src/a{i}.ts").write_text("x\n"*50)
    for ferr,ent in (("Bash",{"command":"npm test"}),("Write",{"file_path":str(p/"src/a0.ts"),"content":"x"})):
        d={"tool_name":ferr,"tool_input":ent}
        a=statistics.median(rodar(cmds("PreToolUse",ferr),d,p) for _ in range(7)); b=statistics.median(rodar(cmds("PostToolUse",ferr),d,p) for _ in range(7))
        out[f"{ferr}, {n} arquivos alterados"]={"processos":len(cmds("PreToolUse",ferr))+len(cmds("PostToolUse",ferr)),"pre_ms":round(a),"pos_ms":round(b)}
print(json.dumps(out,ensure_ascii=False,indent=1)); json.dump(out,open(sys.argv[2],"w"),ensure_ascii=False,indent=1)
