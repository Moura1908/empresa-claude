import json
BL='Relatório.\n<!-- empresa:resultado\n{"veredito":"APROVADO","abertos":{"critico":0,"alto":0,"medio":0,"baixo":0},"evidencias":[{"comando":"npm test","saida":0}],"relatorio":"docs/reviews/x-code.md"}\n-->'
M="Revisor de Código sênior"
def AG(t,**k): return {"ferramenta":"Agent","entrada":{"description":"d","prompt":"faça","subagent_type":t,**k}}
def est(p):
    d=p/".claude/estado"; return {f.name:[json.loads(l) for l in f.read_text().splitlines()] for f in d.glob("*.jsonl")} if d.exists() else {}
