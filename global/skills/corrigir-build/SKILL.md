---
name: corrigir-build
description: Corrige erro de build, type-check ou lint com a menor mudança possível — agrupa os erros por arquivo, delega cada grupo ao dev dono e para quando a correção exigir mudança de arquitetura, dependência nova ou afrouxar uma verificação. Adaptado do /build-fix do ECC. Use quando o usuário digitar /corrigir-build ou o build quebrar.
argument-hint: "[comando que falhou ou trecho do erro — padrão: o build da seção Stack e comandos]"
---

# /corrigir-build — erro de build com mudança mínima

Erro relatado: **$ARGUMENTS** (se vazio, rode o build, o type-check e o lint da seção "Stack e comandos" de `.claude/EMPRESA.md`).

Você é o **Tech Lead**. Você não corrige código: descobre o que quebrou, delega ao dev dono e confere.

## 1. Reproduzir e agrupar
1. Rode o comando que falhou e guarde a saída. Sem reprodução, não há correção: registre e pare.
2. Agrupe os erros por arquivo e ordene por dependência: imports e tipos compartilhados primeiro, lógica depois (um tipo errado costuma gerar dezenas de erros em cascata).
3. Conte os erros. Esse número é o placar: cada rodada tem que diminuí-lo.
4. Veja quando começou: `git log --oneline -10` e `git diff` na área. Erro novo logo depois de uma mudança aponta a causa.

## 2. Delegar
Para cada grupo, delegue ao dev dono da área (`frontend-engineer`, `backend-engineer`, `database-engineer`, `devops-engineer`), sem `name`, com este pedido:
> Corrija **só** estes erros de build `<lista com arquivo:linha e mensagem>`, com a menor mudança que resolve cada um. Leia o arquivo antes, rode o comando depois de cada correção e pare se o número de erros subir. Proibido: `// @ts-ignore`, `// @ts-expect-error` sem motivo escrito, `eslint-disable`, `any` para calar o compilador, apagar ou pular teste, mexer em config de lint/formatador/tsconfig, adicionar dependência. Se a correção exigir uma dessas coisas ou mudança de arquitetura, não faça: explique em "Bloqueios".

Grupos de donos diferentes podem ir em paralelo; do mesmo dono, um por vez.

## 3. Conferir
- Rode de novo o build, o type-check, o lint e os testes. O placar tem que estar em zero, sem erro novo.
- **Pare e chame o dono** se: o mesmo erro sobreviver a 3 tentativas; a correção pedir dependência nova (`npm install` é portão do dono); a causa for de arquitetura; ou um dev propuser afrouxar uma verificação.
- Mudança que não seja trivial (mais que imports, tipos e nomes) passa por revisão antes do commit, como qualquer código. Se você já está numa branch `feat/<slug>` ou `fix/<slug>` com PRD, o portão exige as revisões dela. Se não, crie a branch `fix/<slug>`, escreva um mini-PRD de 5 linhas em `docs/prd/<slug>.md` (o erro, a causa, a correção, o critério de aceite), peça a aprovação do dono 🚦 com as opções exatas `Aprovar` e `Recusar` e a marca `[aprovar:enxuto:<slug>]`, e siga o `python3 .claude/fluxo.py proximo --enxuto`.
- Mudança trivial pode ir ao commit sem revisão. O portão avisa o dono disso; diga a ele por que é trivial.

## 4. Relatório ao dono
| Erro | Arquivo | Causa | Correção | Quem corrigiu |
|---|---|---|---|---|

Mais: erros restantes, o que ficou em "Bloqueios" e o comando com a saída final. Commit só com aprovação. Nunca faça push nem deploy.
