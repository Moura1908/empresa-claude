# Resultados de eval: o que vale e o que não vale

Um número só vale junto com as condições em que foi medido. Cada JSON guarda `modelo`, `sandbox` (a partir de 2026-10-23) e o texto de cada execução.

| Arquivo | Condição | Vale como medição? |
|---|---|---|
| `2026-10-22-appsec-opus-baseline.json`, `2026-10-22-code-reviewer-baseline.json`, `2026-10-22-appsec-sonnet.json` | Sandbox do Claude Code não iniciava (AppArmor `bwrap-userns-restrict` nega o namespace aninhado); **todo Bash dos agentes falhou** | **Não.** Só serve como evidência do defeito de ambiente. Os agentes revisaram só lendo arquivos e o critério de contrato caiu por falta de evidências |
| `2026-10-23-*-sem-sandbox.json` | Sem sandbox, Bash restrito a comandos de leitura; o **limite de uso do plano** cortou as repetições (custo 0, 1 turno) | **Só a 1ª repetição do code-reviewer.** As do appsec perderam a mensagem final (contrato não avaliável). Antes da correção do `rodar_eval.py`, execuções cortadas viravam recall 0 |
| `2026-10-23-*-b.json` | Mesma condição, com execuções em erro descartadas | Sim, cada execução válida (ver `execucoes_validas` no resumo) |
| `2026-10-23-appsec-sonnet-prompt-passo1.json` | Mudança de prompt (Passo 1 obrigatório), Sonnet, sem sandbox | Sim. Sem ganho em relação ao `-b`: a mudança foi revertida |
| `2026-11-26-code-reviewer-skills.json` | v3.6 + skills do pacote instaladas no projeto do eval e ferramenta `Skill` liberada; Sonnet; sem sandbox (AppArmor) | Sim: 3 de 3 aprovadas, recall 1,0, US$ 0,43 por execução |
| `2026-11-26-code-reviewer-controle-sem-skills.json` | Mesmo dia e mesmo prompt, `--sem-skills` (controle) | Sim: 2 de 2 aprovadas, recall 1,0, US$ 0,44. O custo maior que o de outubro (US$ 0,27) não vem das skills: aparece também sem elas |
| `2026-11-26-appsec-skills-experimento.json` | Prompt do `appsec-reviewer` com "Skills do cargo" (`evals/experimentos/appsec-reviewer-skills.diff`), skills instaladas, Sonnet, sem sandbox | Sim, mas **sem controle**: 3 de 3 aprovadas em todos os critérios (inclusive o contrato, que falhou em outubro), recall 1,0, US$ 0,60. O controle do mesmo dia (prompt atual, `--sem-skills`) bateu no limite do plano. A mudança só entra se o controle mostrar que o custo maior é deriva, como no `code-reviewer` |
