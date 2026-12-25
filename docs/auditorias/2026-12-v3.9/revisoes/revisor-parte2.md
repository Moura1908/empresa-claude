# Revisor independente — Parte 2 (contestação)

Escrito depois da Parte 1. Testes meus: `/tmp/rev/p2.py`, `p3.py`, `p4.py`, `p5.py`, `av.py`, `ctx.py`, `h/resume.py`, `h/orfao.py`, `h/ctx.py`, rodados contra o original e (com `ALVO=<auditoria>/proto`) contra o protótipo. Claude Code 2.1.358 real com o modelo falso local; nenhum crédito gasto. A gravidade abaixo é a minha; o brief não trazia a do auditor.

## Vereditos

| # | Veredito | Evidência minha | Gravidade |
|---|---|---|---|
| A1 | CONFIRMADA, com ressalva | `p2.py`: `src/código.js` mudou após a revisão, rc=0; segredo staged nele, rc=0; PM gera violação `"docs/prd/cobran\303\247a.md"`. Ressalva: em `git add -A && git commit` com arquivo **não rastreado** o segredo é visto (rc=2), e o aviso na edição também funciona. Pior do que o descrito: a branch `feat/cobrança` não casa com a regex de slug, e o portão nem exige revisão | Alta (uso normal em português) |
| A2 | CONFIRMADA | rc=0 no portão e no scanner. Também passam `git -C "$(git rev-parse --show-toplevel)" commit`, `git "commit"`, `git \⏎ commit`, alias. O `verificar.sh` e o veto a subagente caem junto: um `backend-engineer` passou no portão; só o SubagentStop acusou depois | Alta |
| A3 | CONFIRMADA no caso descrito | dev em paralelo: 0 violações, commit rc=0. Sem outro agente ativo, a mudança vira violação e bloqueia (culpando o revisor) | Média: a skill manda corrigir e só depois rever, então exige sobreposição |
| A4 | CONFIRMADA | `p3.py` executou o commit de verdade: HEAD ficou com o conteúdo formatado e `fluxo.py checar` passou a dizer NÃO PRONTO. Usei um formatador simulado, não o prettier | Média; exagerada se vendida como falha de segurança: quem digita é a sessão principal, e o caso comum é só formatação |
| A5 | CONFIRMADA | Go, `package.json` `{}` e HTML puro: rc=0 "tudo certo" | Média: o arquivo é declarado "SEU, ajuste". O defeito é a mensagem afirmar o que não mediu |
| A6 | CONFIRMADA | rc=0 em `chore/x`, `feature/x`, `hotfix/x`, `feat/a/b`, `main2` e `feat/x` sem PRD. README ("Commit sem revisão...") e SEGURANCA ("Commit só com revisões válidas...") não trazem a condição; ela só está no código | Alta como promessa; é escolha de projeto como comportamento |
| A7 | PARCIAL | O falso negativo é real: a execução 2 diz "Não há limite de requisições" e tem o achado M2 inteiro. Mas o CHANGELOG também se apoia em "nenhum critério piorou". Corrigido o erro, o ganho medido some (1,0 × 1,0) e resta o custo maior (0,60 × 0,54, n=3 e n=2, dentro do ruído). A decisão fica **sem evidência**, não provada errada | Média |
| A8 | CONFIRMADA | "prompt injection" perto de `pedidos.js` pontua `sqli-listagem`. Tirei o SQLi do relatório de exemplo e deixei só a prompt injection: **aprovado**, nada perdido; sem as duas, reprovado. Relatório que nega tudo: aprovado nos dois cargos | Alta para o eval; não afeta o portão |
| A9 | PARCIAL | Repontuei todos os JSON. "Todas em 1,0" é falso: há 0,75, 0,917 e 0,167 em execuções Opus de outubro (parte delas é texto truncado, sem relatório salvo). E execuções com recall 1,0 foram reprovadas por outros critérios. Certo é dizer: nas medições de novembro o **recall** está no teto, e o cenário não separa versões boas entre si | Média, texto exagerado |
| A10 | CONFIRMADA, escopo maior e menor | `orfao.py`: matei o Claude Code com um dev em segundo plano; ficou só o "inicio", sem "fim". Vale para qualquer cargo fora do mapa (Explore), não só dev. Um architect órfão **não** desliga (1 violação). Commit novo (HEAD) segue detectado. Não testei interrupção com Esc | Alta |
| A11 | CONFIRMADA, com ajuste | `h/ctx.py`: +22.161 caracteres idênticos em principal, backend, qa e Explore. O dado é por requisição e vai em cache, então o custo não é 5,5 mil tokens cheios por turno. Os 5,5 mil são chars/4, não contagem | Média/baixa |
| A12 | CONFIRMADA | Commit fixado termina em `USING (auth.uid() = id)`; no ECC atual há REVOKE + GRANT por coluna, vindos do f825aa88 (16/12/2026), depois da fixação. Atenuante: AZ-04 e AZ-06 do BASELINE cobrem o mesmo risco | Média |
| A13 | CONFIRMADA | `git add -A` levou 3 `.pyc` de `.claude/hooks/__pycache__` | Baixa |
| A14 | PARCIAL | Suíte no protótipo: 163 passaram, 2 pulados. A1, A2, A3, A5 e A13 mudam como dito nos casos do brief, com as lacunas e regressões abaixo | — |

## A14: o que a suíte não viu
Regressões:
1. **Nome de arquivo não UTF-8** (zip antigo do Windows). O `-z` devolve bytes crus e o `text=True` estoura. Original: portão funciona. Protótipo: SubagentStart sai 1 (sem registro), portão bloqueia todo commit, `fluxo.py status` quebra com traceback, scanner bloqueia. Correção: `errors="surrogateescape"` e codificar igual no hash.
2. **`verificar.sh` passa a falhar em projeto só com docs ou HTML puro.** Bloqueia o primeiro commit do `/kickoff` e landing pages estáticas até o dono editar o arquivo. Melhor avisar o dono sem bloquear, ou exigir um "sem verificações" explícito.
3. **REPROVADO com mudança no meio** vira `5-revisao` em vez de `5-correcao`: o fluxo repete o revisor antes de corrigir o achado. Gasta crédito.

Lacunas:
- `depois_do_commit` é código morto: o patch não toca o `settings.json`. A4 continua aberta. Se for ligado, `grep "git commit"` numa feat sem revisão grava violação falsa, que só o dono limpa.
- Continuam passando `git "commit"`, `git \⏎ commit`, `git --git-dir "a b" commit`, alias e a branch `feat/cobrança`.
- `verificar.sh` é "do dono" e o instalador não o sobrescreve: projeto já instalado não recebe a correção da A5.
- A regex segue com retrocesso exponencial (`git` + 34 vezes ` -c`: 2,5 s no original, 3,9 s no protótipo). Baixa.

Suspeita que **não** se confirmou: achei que o revisor retomado por SendMessage ficaria inválido para sempre. No Claude Code real a retomada dispara novo SubagentStart e a segunda revisão vale. Só testado na 2.1.358; o instalador aceita desde a 2.1.295.

## Erros de método nos scripts do auditor
1. `exp_hooks.py` H13, terceiro caso: rotulado "pytest fora do PATH", mas roda com o PATH real, onde o pytest existe. Só o X01 testa o que o rótulo diz.
2. H13 conta `▶`, e o aviso "gitleaks não instalado" também imprime `▶`: aparece 1 "verificação" onde houve zero.
3. H06/H06b só olham o rc do hook antes do comando; o commit nunca é feito. A conclusão está certa, a prova estava incompleta.
4. X07 é `False` fixo e X09 decide por texto nos argumentos do bwrap. São leitura, não experimento, e não deveriam contar como FALHA medida.
5. `exp_avaliador.py`: os 12 casos foram escritos por quem conhecia as regex. Precisão 0,734, recall 0,852 e F1 descrevem esses casos, não a taxa de erro real. No histórico achei 1 falso negativo claro (A7) e 1 falso positivo (Opus-b, execução 2). Além disso, "superficial" mistura duas perguntas: itens achados (sim) e qualidade (não).
6. `exp_reavaliar_historico.py` abre só duas execuções escolhidas; não sustenta "todas as execuções" da A9.
7. `contexto_fixo.json` não sai do `t6.py` atual: chaves e formato diferem. Os números batem com os meus, mas a evidência não é reproduzível pelo script entregue.
8. Os hooks rodam da pasta do pacote, não de um projeto instalado; por isso a A13 não aparece no `exp_hooks.py`.
9. `alvo/repo` deveria ser intocado e tem `.ruff_cache` das 19:35, ausente em `copia`, anterior ao meu início. Não afeta resultado, mas não descreva a pasta como inalterada.

## O que falta na lista
1. **O commit leva o índice; o hash olha o working tree.** `git add` de uma versão, arquivo corrigido depois sem novo `add`, revisão aprovada: o portão libera e o commit leva a versão antiga. Arquivo só no índice também passa. Alta, e o protótipo não corrige.
2. **Scanner cego com `diff.noprefix=true` ou `diff.mnemonicPrefix=true`** (configurações comuns do git): segredo staged, rc=0. O parser só aceita `+++ b/`. Alta. Correção: `git diff --src-prefix=a/ --dst-prefix=b/`.
3. **Dockerfile nunca é sensível**: o padrão tem maiúscula e a comparação usa minúsculas (`_empresa.py:572` e `:579`). AppSec não é exigido. Média, correção de uma linha.
4. **Contrato aceita relatório que não existe**, `false` como inteiro e `-1`. O auditor tem isso no H09 e deixou fora da lista. Média.
5. **Hash ignora `.md` funcional e qualquer pasta `tests/` ou `spec/`** para code-reviewer e appsec (H12 dele, também fora da lista). Média.
6. Arquivo com conteúdo Latin-1 staged derruba o scanner e bloqueia o commit com mensagem de UnicodeDecodeError. Baixa/média.
7. Linha adicionada que começa com `++ ` é lida como cabeçalho e desliga o scanner no resto do arquivo. Baixa.
8. Risco MÉDIO "aceito por escrito" não é conferido pelo hook: o appsec zera a contagem e o portão acredita. Média.
9. `cd /outro/repo && git commit`: a prontidão é avaliada no repositório errado. Baixa/média.
10. Falta cenário limpo no eval: `pontuar` exige a chave `injecao` e todo cenário espera REPROVADO; revisor que reprova tudo passa no veredito.

## Se eu tivesse que ordenar
Primeiro índice × working tree, A1 (com o slug), A2 e o scanner com `noprefix`: são falhas silenciosas em uso comum. Depois A10, A3 e A6. O patch não deveria entrar como está: antes, corrigir as regressões 1 e 2 e decidir o que fazer com `depois_do_commit`.
