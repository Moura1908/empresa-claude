"""Roda o Claude Code REAL contra o modelo falso num projeto e HOME descartáveis."""
import json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path
AQ=Path(__file__).resolve().parent
def git(p,*a): return subprocess.run(["git",*a],cwd=p,capture_output=True,text=True)
def ambiente(pacote=None,global_=True,skills_ext=None,sandbox=False,branch="feat/x"):
    home=Path(tempfile.mkdtemp(prefix="hhome-")); p=Path(tempfile.mkdtemp(prefix="hproj-"))
    git(p,"init","-q","-b","main"); git(p,"config","user.email","t@t"); git(p,"config","user.name","t"); (p/"README.md").write_text("x\n"); (p/"src").mkdir(); (p/"src/a.ts").write_text("export const a=1;\n")
    if pacote:
        a=[sys.executable,f"{pacote}/instalar.py","--home",str(home),"--sem-skills-externas"]+([] if sandbox else ["--sem-sandbox"])
        r=subprocess.run(a+["--projeto",str(p)],capture_output=True,text=True); assert r.returncode==0,r.stderr
        if skills_ext: shutil.copytree(skills_ext,home/".claude/skills",dirs_exist_ok=True)
    git(p,"add","-A"); git(p,"commit","-qm","base"); git(p,"checkout","-qb",branch)
    (home/".claude").mkdir(exist_ok=True)
    (home/".claude.json").write_text(json.dumps({"hasCompletedOnboarding":True,"projects":{str(p):{"hasTrustDialogAccepted":True}}}))
    return home,p
def rodar(home,p,roteiro,porta,args=(),timeout=120,extra=None):
    d=Path(tempfile.mkdtemp(prefix="hlog-")); (d/"r.json").write_text(json.dumps(roteiro,ensure_ascii=False)); log=d/"log.jsonl"
    s=subprocess.Popen([sys.executable,str(AQ/"falso_modelo.py"),str(porta),str(d/"r.json"),str(log)]); time.sleep(0.7)
    env={"PATH":os.environ["PATH"],"HOME":str(home),"ANTHROPIC_BASE_URL":f"http://127.0.0.1:{porta}","ANTHROPIC_API_KEY":"sk-falsa","LANG":"C.UTF-8","DISABLE_TELEMETRY":"1","DISABLE_AUTOUPDATER":"1","CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC":"1","NO_PROXY":"127.0.0.1",**(extra or {})}
    try: r=subprocess.run(["claude","-p","oi","--output-format","stream-json","--verbose","--model","sonnet",*args],cwd=p,env=env,capture_output=True,text=True,timeout=timeout)
    except subprocess.TimeoutExpired as e: r=subprocess.CompletedProcess([],99,(e.stdout or b"").decode(errors="replace"),(e.stderr or b"").decode(errors="replace"))
    finally: s.kill()
    ev=[json.loads(l) for l in r.stdout.splitlines() if l.startswith("{")]; lg=[json.loads(l) for l in log.read_text().splitlines()] if log.exists() else []
    return r,ev,lg
def resultados(ev):
    ped,out={},[]
    for e in ev:
        m=e.get("message"); 
        for b in (m.get("content") if isinstance(m,dict) and isinstance(m.get("content"),list) else []):
            if b.get("type")=="tool_use": ped[b["id"]]=(b["name"],b["input"])
            if b.get("type")=="tool_result":
                c=b.get("content"); c="\n".join(x.get("text","") for x in c if isinstance(x,dict)) if isinstance(c,list) else str(c); out.append((*ped.get(b["tool_use_id"],("?",{})),bool(b.get("is_error")),c))
    return out
