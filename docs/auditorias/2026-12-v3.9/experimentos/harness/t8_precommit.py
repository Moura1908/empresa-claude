"""Viabilidade: um pre-commit do próprio git vê TODA forma de commit feita pelo Claude, com o conteúdo do índice, dentro do sandbox?"""
from rodar import *
from t1b import *
from t3show import *
h,p=ambiente(os.environ["EMPRESA_RAIZ"],sandbox=True,branch="chore/x")
(p/".git/hooks/pre-commit").write_text('#!/bin/sh\n[ -n "$CLAUDECODE" ] || exit 0\n. /dev/null\necho "PRECOMMIT viu: $(git diff --cached --name-only | tr "\\n" " ") a.ts=$(git show :src/a.ts)"\nls .claude/estado >/dev/null 2>&1 && echo "estado legivel"\nexit 1\n'); (p/".git/hooks/pre-commit").chmod(0o755)
git(p,"config","alias.ci","commit")
cs=['echo 2 > src/a.ts && git add src/a.ts && git commit -m a','git add src/a.ts; git -c user.name="Heitor Moura" commit -m b','git ci -m c','git "commit" -m d','echo 3 > src/a.ts; git commit -m indice']
r,ev,lg=rodar(h,p,{"principal":[B(c) for c in cs]+[{"texto":"fim"}]},8881,["--allowedTools","Bash"])
show("pre-commit",ev,300); print("commits feitos pelo Claude:",git(p,"log","--oneline").stdout.count("\n")-1)
os.environ.pop("CLAUDECODE",None); print("commit do dono, sem CLAUDECODE no ambiente (0 = passou):",git(p,"commit","-qm","dono").returncode)
