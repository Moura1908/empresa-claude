# Skills

Você não precisa pedir skill nenhuma. Cada cargo tem no prompt uma seção **Skills do cargo** com as skills que usa e quando; nos dois revisores medidos por eval (`code-reviewer` e `appsec-reviewer`) a mudança só entrou depois da medição. O `frontend-engineer` já começa com a skill `design-frontend` carregada, e ela diz qual skill invocar em cada etapa (direção visual, componentes prontos, Three.js/R3F, GSAP, microinteração, acessibilidade) e as regras de performance do 3D. O `code-reviewer` e o `qa-engineer` a invocam quando o diff toca interface e usam só a parte de revisão.

| Origem | Skills | Como entram |
|---|---|---|
| Pacote | `design-frontend` (o mapa) | `global/skills/`, como as outras da empresa |
| Manifesto (`global/skills-externas.json`) | 8 do GSAP oficial, 13 de Three.js/R3F (CloudAI-X), 2 de boas práticas (emalorenzo), 15 do Emil Kowalski e 48 do ECC (front, back, banco, testes, segurança, arquitetura; ver a [análise do ECC](analise-ecc.md)) | `instalar.py` baixa o commit fixado, aceita só texto e dados (`.md`, `.json`, `.yaml`, `.sql`…), nada executável, recusa link simbólico e `allowed-tools`, nunca substitui uma skill sua com o mesmo nome. No projeto elas são listadas só pelo nome (`skillOverrides`), o que poupa cerca de 20 mil caracteres de contexto por sessão e por subagente. O que você já configurou em `~/.claude/settings.json` vale; para mostrar a descrição de uma, ponha `"on"` nela antes de instalar, ou no `settings.json` do projeto |
| Instaladas à parte (o mapa usa se existirem) | Taste (`design-taste-frontend` e clássicas), Impeccable, Vercel (`web-design-guidelines`, React), `tailwind-patterns` | Trazem scripts ou hooks; o instalador só avisa quais faltam e o comando oficial |

Componentes prontos (React Bits, Aceternity, Magic UI) entram pelo CLI do shadcn no terminal, que passa pelo sandbox e pela política de cargos. A empresa não usa MCP para isso: um servidor MCP grava arquivos por fora dos hooks. Spline, Blender e 21st.dev ficam fora pelo mesmo motivo e porque exigem conta ou chave; se quiser, adicione no seu terminal e use na sessão principal.

Atualizar uma skill do manifesto: veja o diff do repositório entre o commit atual e o novo, troque o `commit`, rode os testes e reinstale.
