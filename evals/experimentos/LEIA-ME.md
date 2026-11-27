# Experimentos pendentes

Mudanças medidas que ainda não entraram, com o que falta para decidir.

| Arquivo | Mudança | Medido | Falta |
|---|---|---|---|
| `appsec-reviewer-skills.diff` | Seção "Skills do cargo" no `appsec-reviewer` (`security-review`, `agent-security-hardening`, `mcp-dependency-review`) e a ferramenta `Skill` | 3 de 3 aprovadas, recall 1,0, US$ 0,60 por execução (`../resultados/2026-11-26-appsec-skills-experimento.json`) | Controle do mesmo dia com o prompt atual: `python3 evals/rodar_eval.py --agente appsec-reviewer --repeticoes 2 --sem-sandbox --sem-skills`. Se o custo for parecido, aplique com `git apply evals/experimentos/appsec-reviewer-skills.diff` e rode os testes |
