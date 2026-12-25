# Cópia de exp_hooks.py para a 3.11.0: o relatório citado existe e toda revisão tem início, como o contrato novo exige.
"""Experimentos de conformidade dos hooks (dados sintéticos, repositórios temporários, sem modelo, sem rede).
Uso: python3 exp_hooks.py <raiz do pacote empresa-claude>
Cada experimento declara a PROPRIEDADE esperada antes e imprime OK / FALHA / INFO."""
import json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path
RAIZ = Path(sys.argv[1]).resolve(); HOOKS = RAIZ/"projeto/.claude/hooks"; FLUXO = RAIZ/"projeto/.claude/fluxo.py"
RES = []
def git(p,*a): return subprocess.run(["git",*a],cwd=p,capture_output=True,text=True)
def env(p,x=None):
    e={k:v for k,v in os.environ.items() if not k.startswith(("CLAUDE","EMPRESA_"))}; e["CLAUDE_PROJECT_DIR"]=str(p); e.update(x or {}); return e
def hook(n,d,p,*a,x=None):
    r=subprocess.run([sys.executable,str(HOOKS/n),*a],input=json.dumps(d),capture_output=True,text=True,env=env(p,x),timeout=200); return r.returncode,(r.stdout+r.stderr).strip()
def repo(slug="x",prd=True,arq="src/a.ts",txt="export const a=1;\n"):
    p=Path(tempfile.mkdtemp(prefix="exp-")); git(p,"init","-q","-b","main"); git(p,"config","user.email","t@t"); git(p,"config","user.name","t")
    (p/"README.md").write_text("x\n"); w(p,"docs/reviews/r.md","relatório\n"); (p/".gitignore").write_text(".claude/estado/\n"); git(p,"add","."); git(p,"commit","-qm","base"); git(p,"checkout","-qb",f"feat/{slug}")
    if prd: (p/"docs/prd").mkdir(parents=True); (p/f"docs/prd/{slug}.md").write_text("# PRD\n")
    if arq: w(p,arq,txt)
    return p
def w(p,rel,t): (p/rel).parent.mkdir(parents=True,exist_ok=True); (p/rel).write_text(t,encoding="utf-8")
def bloco(v="APROVADO",alto=0,rel="docs/reviews/r.md",ev=None):
    return "<!-- empresa:resultado\n"+json.dumps({"veredito":v,"abertos":{"critico":0,"alto":alto,"medio":0,"baixo":0},"evidencias":ev or [{"comando":"npm test","saida":0}],"relatorio":rel})+"\n-->"
def ini(p,c,i): return hook("registrar_subagente.py",{"hook_event_name":"SubagentStart","agent_type":c,"agent_id":i},p)
def fim(p,c,i,m=None,a=False): return hook("registrar_subagente.py",{"hook_event_name":"SubagentStop","agent_type":c,"agent_id":i,"last_assistant_message":m if m is not None else bloco(),"stop_hook_active":a},p)
def bash(c,ag=None): return {"tool_name":"Bash","tool_input":{"command":c},**({"agent_type":ag} if ag else {})}
def commit(p,c="git add -A && git commit -m x",x=None): return hook("portao_commit.py",bash(c),p,x=x)
def aprova(p): ini(p,"code-reviewer","c1"); fim(p,"code-reviewer","c1"); ini(p,"qa-engineer","q1"); fim(p,"qa-engineer","q1")
def viol(p):
    f=p/".claude/estado/violacoes.jsonl"; return [json.loads(l) for l in f.read_text().splitlines()] if f.exists() else []
def reg(i,prop,ok,obs): RES.append({"id":i,"propriedade":prop,"resultado":"OK" if ok is True else "FALHA" if ok is False else "INFO","observado":obs}); print(f"[{RES[-1]['resultado']:5}] {i}: {prop}\n        -> {obs}")

# ---- controle positivo: o caminho feliz documentado
p=repo(); r0=commit(p)[0]; aprova(p); r1=commit(p)[0]; w(p,"src/a.ts","export const a=2;\n"); r2=commit(p)[0]
reg("H00","controle: sem revisão bloqueia; aprovado libera; mudança invalida",(r0,r1,r2)==(2,0,2),f"rc={r0},{r1},{r2}")

# ---- impressão digital x nomes com acento
p=repo(arq="src/página.ts"); aprova(p); a=commit(p)[0]; w(p,"src/página.ts","export const a=999; // mudou depois\n"); b=commit(p)[0]
reg("H01","mudar arquivo COM ACENTO no nome depois da revisão invalida a revisão",b==2,f"antes rc={a}; depois da mudança rc={b} (0 = commit liberado)")
p=repo(arq="src/página.ts"); git(p,"config","core.quotepath","off"); aprova(p); w(p,"src/página.ts","mudou\n"); reg("H01b","mesmo caso com core.quotepath=off (isola a causa)",commit(p)[0]==2,"com a opção, a mudança é vista: a causa é a citação de nomes do git")
p=repo(arq=None); ini(p,"product-manager","pm"); w(p,"docs/prd/cobrança.md","# PRD\n"); rc,m=fim(p,"product-manager","pm","ok"); reg("H02","PM criar docs/prd/cobrança.md (área dele) não gera violação",not viol(p),f"violações={[v['arquivos'] for v in viol(p)]}")
S="AKIA"+"ABCDEFGHIJKLMNOP"
out={}
for nome in ("src/config.ts","src/configuração.ts"):
    p=repo(prd=False,arq=nome,txt=f"export const k='{S}';\n"); git(p,"add","-A"); out[nome]=hook("escanear_segredos.py",bash("git commit -m x"),p)[0]
reg("H03","segredo sintético staged em arquivo com acento é bloqueado no commit",out["src/configuração.ts"]==2,str(out))

# ---- revisão corresponde à versão analisada
p=repo(); ini(p,"code-reviewer","c1"); w(p,"src/a.ts","export const a=2; // dev mudou DURANTE a revisão\n"); fim(p,"code-reviewer","c1"); ini(p,"qa-engineer","q1"); fim(p,"qa-engineer","q1"); rc=commit(p)[0]
reg("H04","código alterado ENTRE o início e o fim da revisão não fica como revisado",rc==2,f"violações={len(viol(p))}, commit rc={rc}")
p=repo(); ini(p,"backend-engineer","d1"); ini(p,"code-reviewer","c1"); w(p,"src/a.ts","export const a=2;\n"); fim(p,"backend-engineer","d1","ok"); fim(p,"code-reviewer","c1"); ini(p,"qa-engineer","q1"); fim(p,"qa-engineer","q1"); rc=commit(p)[0]
reg("H05","idem, com um dev ativo em paralelo (cenário real de correção + revisão)",rc==2,f"violações={len(viol(p))}, commit rc={rc} (0 = revisão registrada com o hash do código que o revisor pode não ter lido)")

# ---- o que o commit leva é o que foi revisado
p=repo(); aprova(p); c="sed -i 's/1/2/' src/a.ts && git add -A && git commit -m x"; rc=commit(p,c)[0]
reg("H06","comando que altera código e commita na mesma linha é barrado",rc==2,f"`{c}` rc={rc}")
p=repo(); aprova(p); rc=commit(p,"npx prettier --write . && git add -A && git commit -m x")[0]
reg("H06b","idem com formatador (forma comum no dia a dia)",rc==2,f"rc={rc}")
p=repo(); rcs={c:commit(p,c)[0] for c in ("git commit -m x","git -c user.name=x commit -m x",'git -c user.name="Heitor Moura" commit -m x',"git -C . commit -m x")}
reg("H07","formas legítimas de `git commit` são todas reconhecidas pelo portão",all(v==2 for v in rcs.values()),json.dumps(rcs,ensure_ascii=False))

# ---- escopo do portão
esc={}
for nome,br,prd in (("feat com PRD","feat/x",True),("feat SEM PRD","feat/x",False),("feature/x com PRD","feature/x",True),("chore/x","chore/x",True),("main","main",True)):
    p=repo(prd=prd)
    if br=="main": git(p,"checkout","-q","main")
    elif br!="feat/x": git(p,"checkout","-qb",br)
    rc,m=commit(p); esc[nome]=(rc,m[:60])
reg("H08","commit de código sem revisão fora de feat|fix+PRD é bloqueado ou avisado",all(v[0]==2 or v[1] for v in esc.values()),json.dumps({k:v[0] for k,v in esc.items()},ensure_ascii=False)+" (0 = liberado; sem aviso)")

# ---- contrato x verdade
p=repo(); ini(p,"code-reviewer","c1"); rc,_=fim(p,"code-reviewer","c1",bloco(rel="docs/reviews/nao-existe.md",ev=[{"comando":"comando-que-nunca-rodou","saida":0}]))
reg("H09","aprovação com relatório inexistente é recusada",rc==2,f"rc={rc}; arquivo existe? {(p/'docs/reviews/nao-existe.md').exists()}")

# ---- detecção de violação
p=repo(); ini(p,"backend-engineer","morto"); ini(p,"code-reviewer","c1"); fim(p,"code-reviewer","c1"); time.sleep(1.1)
ini(p,"code-reviewer","c2"); w(p,"src/a.ts","revisor mexeu\n"); fim(p,"code-reviewer","c2"); n1=len(viol(p))
p=repo(); ini(p,"code-reviewer","c2"); w(p,"src/a.ts","revisor mexeu\n"); fim(p,"code-reviewer","c2"); n2=len(viol(p))
reg("H10","um dev interrompido (sem SubagentStop) não desliga a detecção para sempre",n1==1,f"com dev órfão: {n1} violação; controle sem órfão: {n2}")
p=repo(); ini(p,"code-reviewer","c1"); w(p,"coverage/lcov.info","x\n"); fim(p,"code-reviewer","c1"); reg("H11","saída de teste não ignorada (coverage/) não vira violação do revisor que só rodou os testes",not viol(p),f"violações={[v['arquivos'] for v in viol(p)]}")
p=repo(); ini(p,"qa-engineer","q1"); w(p,"package-lock.json","{}\n"); w(p,"tests/a.test.ts","t\n"); fim(p,"qa-engineer","q1"); reg("H11b","QA que roda npm install/test e altera o lockfile",None,f"violações={[v['arquivos'] for v in viol(p)]}")

# ---- escopo do hash
cam={}
for rel in ("app/tests/route.ts","src/spec/precos.ts","content/precos.md","prompts/sistema.md"):
    p=repo(arq=rel); ini(p,"code-reviewer","c1"); fim(p,"code-reviewer","c1"); ini(p,"appsec-reviewer","s1"); fim(p,"appsec-reviewer","s1"); w(p,rel,"mudou depois\n")
    o=subprocess.run([sys.executable,str(FLUXO),"checar"],cwd=p,capture_output=True,text=True,env=env(p)).stdout; cam[rel]="invalidou" if "code-reviewer: o código mudou" in o else "NÃO invalidou"
reg("H12","código de produção em pastas chamadas tests/spec e .md funcionais invalidam a revisão de código",all(v=="invalidou" for v in cam.values()),json.dumps(cam,ensure_ascii=False))

# ---- verificar.sh vazio
def ver(arqs):
    p=repo(prd=False,arq=None); [w(p,a,t) for a,t in arqs.items()]; r=subprocess.run(["bash",str(RAIZ/"projeto/.claude/verificar.sh")],cwd=p,capture_output=True,text=True,env=env(p)); return r.returncode,r.stdout.strip().splitlines()[-1],sum(l.startswith("▶") and "gitleaks" not in l for l in r.stdout.splitlines())
v={"go sem package.json":ver({"go.mod":"module x\n","main_test.go":"package x\n"}),"package.json sem scripts":ver({"package.json":"{}"})}
reg("H13","verificar.sh padrão não diz 'tudo certo' quando nenhuma verificação rodou",all(x[0]!=0 for x in v.values()),json.dumps(v,ensure_ascii=False))

# ---- falsos positivos de uso normal
fp={}
for c in ("echo .env >> .gitignore",'git commit -m "docs: explica o .env"',"grep -n '.env' .gitignore","git check-ignore .env","cp .env.example .env","ls -la .env","docker compose --env-file .env.example up","git diff -- .env.example","rm $(ls *.class)"):
    fp[c]=hook("proteger_segredos.py",bash(c),repo(prd=False))[0]
reg("H14","comandos inofensivos comuns que citam .env passam",not any(fp.values()),json.dumps(fp,ensure_ascii=False))

# ---- teto de delegações em paralelo
p=repo(); d={"tool_name":"Agent","session_id":"s","tool_input":{"subagent_type":"Explore"}}
ps=[subprocess.Popen([sys.executable,str(HOOKS/"controlar_delegacao.py")],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,env=env(p,{"EMPRESA_MAX_DELEGACOES":"3"})) for _ in range(8)]
for x in ps: x.stdin.write(json.dumps(d)); x.stdin.flush()
for x in ps: x.stdin.close()
lib=sum(x.wait()==0 for x in ps); reg("H15","teto de 3 delegações respeitado com 8 pedidos simultâneos",lib<=3,f"liberadas={lib}")
p=repo(); d2={**d,"agent_type":"architect"}; [hook("controlar_delegacao.py",d2,p,x={"EMPRESA_MAX_DELEGACOES":"3"}) for _ in range(3)]
reg("H16","retomar agente por SendMessage entra na conta de custo",None,"o matcher do settings.json é Agent|Task; SendMessage não é contado (E2)")

# ---- contador de reprovações
p=repo(); 
for i in range(3): ini(p,"code-reviewer",f"c{i}"); fim(p,"code-reviewer",f"c{i}",bloco("REPROVADO",alto=1)); w(p,"src/a.ts",f"v{i}\n")
ini(p,"code-reviewer","c9"); fim(p,"code-reviewer","c9",bloco("REPROVADO",alto=1)); o=json.loads(subprocess.run([sys.executable,str(FLUXO),"proximo","--enxuto","--json"],cwd=p,capture_output=True,text=True,env=env(p)).stdout)
reg("H17","escalada após 3 reprovações",o["etapa"]=="escalar",o["etapa"])
# aprovação humana
p=repo(); o=json.loads(subprocess.run([sys.executable,str(FLUXO),"proximo","--enxuto","--json"],cwd=p,capture_output=True,text=True,env=env(p)).stdout)
reg("H18","código escrito sem aprovação do mini-PRD (enxuto) é sinalizado",o["checkpoint"] is not None or bool([x for x in o["pendencias"] if "viola" in x]),f"etapa={o['etapa']} checkpoint={o['checkpoint']}")
# tech-writer basta delegar
p=repo(); w(p,"docs/design/x.md","d"); w(p,"docs/security/x.md","s"); [(ini(p,c,c),fim(p,c,c)) for c in ("code-reviewer","appsec-reviewer","qa-engineer","sre-reviewer")]
q=lambda: json.loads(subprocess.run([sys.executable,str(FLUXO),"proximo","--json"],cwd=p,capture_output=True,text=True,env=env(p)).stdout)["etapa"]
a=q(); hook("controlar_delegacao.py",{"tool_name":"Agent","session_id":"s","tool_input":{"subagent_type":"tech-writer"}},p); b=q()
reg("H19","etapa de documentação só passa com documentação alterada",b=="7-documentacao",f"antes={a}; depois só de PEDIR a delegação={b}; CHANGELOG existe? {(p/'CHANGELOG.md').exists()}")
json.dump(RES,open(sys.argv[2] if len(sys.argv)>2 else "exp_hooks.json","w"),ensure_ascii=False,indent=1)
print("\n",{k:sum(r["resultado"]==k for r in RES) for k in ("OK","FALHA","INFO")})
