"""Protótipo: conferência depois do commit pega `formatador && git commit`, sem falso positivo no caminho normal."""
import sys,io,contextlib,importlib.util,subprocess
from pathlib import Path
sys.argv=[sys.argv[0],sys.argv[1],"/dev/null"]
s=importlib.util.spec_from_file_location("eh",Path(__file__).with_name("exp_hooks.py")); E=importlib.util.module_from_spec(s)
with contextlib.redirect_stdout(io.StringIO()): s.loader.exec_module(E)
for nome,c in (("normal","git add -A && git commit -qm x"),("altera e commita","sed -i 's/1/2/' src/a.ts && git add -A && git commit -qm x"),("mensagem com heredoc","git add -A && git commit -qm \"$(cat <<'EOF'\nfeat: x\n\nrm -rf nada; texto\nEOF\n)\"")):
    p=E.repo(); E.aprova(p); a=E.commit(p,c)[0]; subprocess.run(c,shell=True,cwd=p); b=E.hook("portao_commit.py",E.bash(c),p,"pos")
    print(f"{nome:22} antes={a} depois={b[0]} violações={len(E.viol(p))}")
