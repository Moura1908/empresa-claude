import subprocess,sys
R="/home/claude/aud/trabalho/"; H="projeto/.claude/hooks/"
M=[
("heredoc nao removido",H+"proteger_segredos.py",'            fim, linha = m.group(1),','            fim, linha = None,','desligar_a')]
for n,f,a,b,k in M:
    s=open(R+f).read(); assert s.count(a)==1,(n,s.count(a)); open(R+f,"w").write(s.replace(a,b))
    try: r=subprocess.run([sys.executable,"-m","unittest","-k",k,"test_portao_confiavel"],cwd=R+"testes",capture_output=True,text=True,timeout=200); ran="Ran 0" not in r.stderr
    finally: open(R+f,"w").write(s)
    print(("morta     " if r.returncode and ran else "SOBREVIVE ")+n, "" if ran else "(nenhum teste)")
