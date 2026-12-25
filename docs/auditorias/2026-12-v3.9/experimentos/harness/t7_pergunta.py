"""O hook PostToolUse recebe a resposta humana do AskUserQuestion? Claude Code interativo (pty) + modelo roteirizado + tecla Enter."""
from rodar import *
import pexpect, re
h,p=ambiente(None); d=Path(tempfile.mkdtemp()); (d/"log.py").write_text("import sys,json\nopen(sys.argv[1],'a').write(sys.stdin.read()+'\\n')\n")
(p/".claude").mkdir(exist_ok=True); (p/".claude/settings.json").write_text(json.dumps({"hooks":{ev:[{"matcher":"AskUserQuestion","hooks":[{"type":"command","command":f"python3 {d}/log.py {d}/{ev}.jsonl"}]}] for ev in("PreToolUse","PostToolUse")}}))
rot={"principal":[{"ferramenta":"AskUserQuestion","entrada":{"questions":[{"question":"Aprova o design de docs/design/x.md?","header":"Design","multiSelect":False,"options":[{"label":"Aprovar","description":"segue"},{"label":"Recusar","description":"para"}]}]}},{"texto":"fim"}]}
(d/"r.json").write_text(json.dumps(rot,ensure_ascii=False)); s=subprocess.Popen([sys.executable,str(AQ/"falso_modelo.py"),"8871",str(d/"r.json"),str(d/"log.jsonl")]); time.sleep(.7)
cj=json.loads((h/".claude.json").read_text()); cj.update({"theme":"dark","customApiKeyResponses":{"approved":["sk-falsa"],"rejected":[]},"hasCompletedOnboarding":True,"lastOnboardingVersion":"2.1.358"}); (h/".claude.json").write_text(json.dumps(cj))
env={"PATH":os.environ["PATH"],"HOME":str(h),"ANTHROPIC_BASE_URL":"http://127.0.0.1:8871","ANTHROPIC_API_KEY":"sk-falsa","TERM":"xterm-256color","LANG":"C.UTF-8","DISABLE_TELEMETRY":"1","DISABLE_AUTOUPDATER":"1","CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC":"1","NO_PROXY":"127.0.0.1"}
c=pexpect.spawn("claude",["--model","sonnet"],cwd=str(p),env=env,dimensions=(45,140),encoding="utf-8",timeout=10)
buf=""
def ler(t):
    global buf; fim=time.time()+t
    while time.time()<fim:
        try: buf+=c.read_nonblocking(4000,0.5)
        except pexpect.TIMEOUT: pass
        except pexpect.EOF: return
ler(6); c.send("oi"); ler(1); c.send("\r"); ler(8); c.send("\r"); ler(6)
limpo=re.sub(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07]*\x07","",buf); print(limpo[-1800:])
for ev in("PreToolUse","PostToolUse"):
    f=d/f"{ev}.jsonl"; print("##",ev,f.read_text()[:1800] if f.exists() else "nada")
c.close(force=True); s.kill()
