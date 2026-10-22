---
name: review-squad
description: Revisão em squad — code-reviewer, appsec-reviewer e qa-engineer revisam o mesmo diff em paralelo e debatem os achados entre si (agent team), gerando um relatório consolidado. Use quando o usuário digitar /review-squad ou pedir uma revisão em time.
argument-hint: "[branch base, intervalo de commits ou número do PR — padrão: branch principal]"
---

# /review-squad — revisão em time

Alvo da revisão: **$ARGUMENTS** (se vazio, compare a branch atual com a branch principal do repositório).

Você é o **líder do squad**: forma o time, distribui o escopo, faz os revisores confrontarem os achados uns dos outros e consolida um único relatório. Você não corrige código.

## 1. Escopo
1. Descubra a base (argumento, ou `main`/`master`) e rode `git diff --stat <base>...HEAD`.
2. Identifique a feature (`<slug>`) e os documentos ligados: `docs/prd/<slug>.md`, `docs/design/<slug>.md`, `docs/security/<slug>.md`.
3. Se o diff passar de ~2.000 linhas, divida por área (back-end, front-end, banco) e avise o dono que a revisão será feita por partes.

## 2. Verifique se agent teams está ativo
Rode `echo "${CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS:-0}"`.
- **`1`** → siga a seção 3A (time que debate).
- **Qualquer outro valor** → siga a seção 3B (subagentes em paralelo) e diga ao dono, em uma linha, que o debate entre revisores fica disponível ativando agent teams (ver README da empresa).

## 3A. Time que debate (agent teams)
Forme o time chamando a ferramenta Agent **com `name`** e com o `subagent_type` do cargo, na mesma mensagem:
- `name: "revisor-codigo"`, `subagent_type: "code-reviewer"`
- `name: "revisor-appsec"`, `subagent_type: "appsec-reviewer"`
- `name: "revisor-qa"`, `subagent_type: "qa-engineer"`

Prompt de cada um (adapte o cargo):
> Revise `git diff <base>...HEAD` com o foco do seu cargo, usando os documentos `<caminhos>`. **Nesta revisão você não edita nem cria arquivos** — nem relatórios, nem testes; só lê e roda comandos de leitura e testes existentes. Quando tiver sua lista inicial de achados, envie-a aos outros dois revisores pelo nome (`revisor-codigo`, `revisor-appsec`, `revisor-qa`) e tente **derrubar** os achados deles: aponte falsos positivos, severidades exageradas ou problemas que eles não viram. Depois do debate, mande ao líder sua lista final com severidade (CRÍTICO/ALTO/MÉDIO/BAIXO), arquivo, linha, evidência e correção sugerida, e o seu veredito APROVADO ou REPROVADO.

Observações:
- Os hooks do projeto (`politica_cargos.py`) valem para os colegas pelo cargo que a plataforma informa, e o prompt reforça que ninguém edita arquivos nesta revisão. Se mesmo assim algum colega alterar arquivos, **não reverta você mesmo** (isso poderia apagar trabalho de um dev): mostre ao dono o `git diff` e registre no relatório.
- Colegas de time não disparam o registro de revisão usado pelo portão de commit. O `/review-squad` complementa a etapa 5 do `/feature`, não a substitui.
- Acompanhe a conversa. Se um revisor parar cedo, peça para continuar. Quando os três entregarem, encerre o time pedindo o desligamento de cada um.

## 3B. Subagentes em paralelo (sem agent teams)
Chame na mesma mensagem, **sem `name`**, `code-reviewer`, `appsec-reviewer` e `qa-engineer`, cada um revisando o mesmo diff com o seu foco e os mesmos documentos. Depois, faça você mesmo o confronto: marque achados duplicados, contraditórios ou com severidade discutível e, se houver dúvida real sobre um achado CRÍTICO/ALTO, retome o revisor que o levantou com SendMessage pedindo a evidência.

## 4. Relatório consolidado
Escreva `docs/reviews/<AAAA-MM-DD>-<slug>-squad.md` com:
- veredito geral (REPROVADO se houver qualquer CRÍTICO ou ALTO confirmado);
- tabela de achados confirmados: `severidade | área | arquivo:linha | problema | correção | quem levantou`;
- achados descartados no debate e o motivo (isso evita retrabalho na próxima revisão);
- requisitos SEC-NN e critérios de aceite sem cobertura.

Mostre ao dono um resumo de 5–8 linhas e pergunte se deve encaminhar as correções aos devs donos dos arquivos (pelo fluxo da etapa 5 do `/feature`).
