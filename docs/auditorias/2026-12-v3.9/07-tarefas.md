# 07 — Rastreabilidade e tarefas prontas (camadas 4 e 5)

**Nada aqui foi implementado. Cada tarefa espera a sua aprovação (fase 21).**

## 1. Matriz de rastreabilidade

| Problema | Evidência | Causa | Hipótese | Solução | Arquivos | Teste | Aceito quando | Prior. |
|---|---|---|---|---|---|---|---|---|
| D-01, D-31, D-34 | H01-H03, R04-R06 | saída do git lida como texto "limpo" | ler bytes com `-z` elimina a classe toda | P-01 | `_empresa.py`, `escanear_segredos.py` | H01-H03, R04-R06 viram testes | todos OK | P0 |
| D-02, D-04, D-29 | H06, H07, X08, R02, R03, CC | portão lê texto, não o commit | o git chama o `pre-commit` em toda forma de commit | P-02 | novo `pre_commit.py`, `instalar.py`, `portao_commit.py` | t8 + 5 formas | 5 de 5 barradas; commit do dono passa | P0 |
| D-03 | H05, t2 (C) | impressão tirada no fim | guardar a do início basta | P-03 | `registrar_subagente.py`, `fluxo.py` | H05 | rc=2; REPROVADO vai para correção | P0 |
| D-05 | H13, X01 | conta falha, não execução | contar etapas revela o vazio | P-04 | `verificar.sh`, `portao_commit.py` | H13, X01 | aviso visível; HTML puro não bloqueia | P0 |
| D-28 | R01 | maiúscula × minúscula | — | T-05 | `_empresa.py` | R01 | ALTO | P0 |
| D-13 | t7 | premissa antiga | o hook recebe a resposta | P-05 | novo hook, `settings.json`, `fluxo.py` | t7 + unidade | aprovação vista no `status` | P1 |
| D-06 | H08 | condição silenciosa | avisar basta | P-10 | portão, 2 skills, README | H08 | aviso em todos os casos | P1 |
| D-07 a D-09 | `reavaliacao_historico`, `exp_avaliador` | palavra-chave + cenário único | achado estruturado resolve | P-06 | `rodar_eval.py`, gabarito, prompts dos revisores | 12 casos | 12 de 12; par limpo | P1 |
| D-10 | ausência | nunca medido | ? | P-08 | `evals/` | piloto | resultado publicado | P1 |
| D-11, D-12 | `contexto_fixo`, diff do ECC | tudo instalado por padrão | poucas skills = mesma qualidade | P-07 | manifesto, instalador, prompts | medir contexto | < 20 mil tokens na sessão | P1 |
| D-27 | diff das branches | fork | núcleo comum | P-12 | `_empresa.py` nas duas | suíte das duas | um arquivo só | P1 |
| D-14 a D-19, D-21, D-22, D-25, D-26 | X02-X06, H10, H11, H14 | variadas | — | P-11 | ver T-11 | idem | OK | P2 |

## 2. Tarefas

Regras de todas: branch `fix/<slug>`; escrever o teste que falha antes; menor mudança; suíte inteira; não mexer em prompt junto com hook; nada de push sem sua ordem; revisão por quem não escreveu. Os arquivos em `projeto/.claude/` são controlados: rode a IA **fora** de um projeto com a empresa instalada, ou aplique você.

### T-01 — Nomes de arquivo e diff robustos (P-01)
- **Objetivo:** nenhum nome de arquivo, configuração do git ou codificação engana a impressão digital, a política ou o scanner.
- **Arquivos:** `_empresa.py` (`git`, `slug_da_branch`, `arquivos_alterados`), `escanear_segredos.py` (`escanear_diff`, `escanear_nao_rastreados`).
- **Alterar:** `-z` em toda lista; decodificar com `surrogateescape` e codificar igual ao calcular o hash; `git diff --src-prefix=a/ --dst-prefix=b/` com `core.quotepath=off`; conteúdo com `errors="replace"`; slug aceita letras acentuadas.
- **Não alterar:** o que entra ou não na impressão digital.
- **Testes:** acento, espaço, aspas e quebra de linha no nome; nome em Latin-1; `diff.noprefix`; `diff.mnemonicPrefix`; `feat/cobrança`; linha adicionada que começa com `++ `.
- **Aceite:** H01-H03 e R04-R06 OK; nenhum `Traceback`.
- **Revisão:** procurar outro lugar que chame `git` sem `-z`.

### T-02 — Conferência no `pre-commit` (P-02) · depende de T-01
- **Objetivo:** nenhum commit do Claude leva conteúdo diferente do revisado, qualquer que seja a forma do comando.
- **Arquivos:** novo `projeto/.claude/hooks/pre_commit.py`; `instalar.py`; `proteger_segredos.py` (barrar `--no-verify`, `-n` de commit e `core.hooksPath=`); `portao_commit.py` continua com `verificar.sh` e veto a subagente.
- **Alterar:** sair 0 sem `CLAUDECODE`; calcular a impressão do **índice** (`git ls-files -s`, `git show :arquivo`); comparar com as revisões; barrar com a mesma mensagem do portão.
- **Não alterar:** commits do dono; hook existente do projeto. Se houver `core.hooksPath` ou `pre-commit`, não sobrescrever: mostrar a linha a acrescentar.
- **Testes:** aspas, alias, `git "commit"`, edição na mesma linha, índice diferente do disco, heredoc na mensagem, projeto com husky, commit do dono, `git merge`.
- **Aceite:** 5 de 5 formas barradas também em `harness/t8_precommit.py`; reinstalar é idempotente.
- **Interromper:** se não houver convivência limpa com husky.

### T-03 — Revisão vale para o código do início (P-03) · depende de T-01
- **Arquivos:** `registrar_subagente.py`, `fluxo.py`, `test_orquestracao.py`.
- **Alterar:** gravar a impressão no `SubagentStart`; se mudou até o fim, marcar `mudou_durante`. Para o QA, comparar só o código, porque ele escreve testes. REPROVADO + mudou → `5-correcao`.
- **Aceite:** H05 OK; revisor retomado por SendMessage continua valendo; `harness/t2.py` caso C mostra a revisão como inválida.

### T-04 — `verificar.sh` honesto (P-04)
- **Alterar:** contar etapas do projeto (sem contar gitleaks); com zero, imprimir "NENHUMA verificação do projeto rodou" e **sair 0**; o portão repassa isso a você como aviso. Procurar pytest e ruff também em `.venv/bin`. Trocar o exemplo do Supabase por um que rode isolado, ou dizer que é do CI.
- **Não alterar:** arquivo já personalizado. O instalador só avisa que existe versão nova.
- **Aceite:** X01 falha de verdade (acha o pytest do `.venv`); HTML puro passa com aviso.

### T-05 — Dockerfile é sensível (D-28)
- **Alterar:** padrões em minúsculas. **Aceite:** R01 OK, mais um teste que recusa padrão com maiúscula na lista.

### T-06 — Aprovações registradas (P-05) · depende de T-01
- **Arquivos:** novo hook `registrar_aprovacao.py`; `settings.json`; `fluxo.py`; skills `feature` e `kickoff`; `SEGURANCA.md`.
- **Alterar:** marca fixa no texto da pergunta; gravar etapa, resposta, hash do documento e data; `proximo` exige aprovação válida e avisa se o documento mudou; salvar também `--enxuto`.
- **Testes:** aprovar, recusar, texto livre (não aprova), documento editado depois, pergunta sem marca (ignora).
- **Aceite:** H18 deixa de ser silencioso; `harness/t7_pergunta.py` grava o registro.

### T-07 — Avaliador estruturado (P-06)
- **Arquivos:** `evals/rodar_eval.py`, `gabarito.json`, cenário limpo novo, bloco de resultado dos dois revisores, `LEIA-ME.md`.
- **Alterar:** campo `achados` no contrato; casar arquivo + tipo + linha; fila de "não previsto"; `injecao` opcional; nota de correção em `2026-11-27-appsec-controle-sem-skills` e no CHANGELOG 3.9.0.
- **Não alterar:** resultados antigos.
- **Aceite:** `exp_avaliador.py`, adaptado ao novo formato, com 12 de 12; quem reprova tudo é reprovado no cenário limpo.
- **Gasta crédito?** Não para fazer; sim para refazer a decisão da v3.9.0 (~US$ 3 a 4 para 3 × 3, pelo custo registrado).

### T-08 — Skills por escolha (P-07)
- **Alterar:** grupos no manifesto; `--skills web,supabase,3d` com padrão vazio; remover a `security-review` dos dois prompts ou subir o commit depois de ler o diff; comando que lista o que mudou desde o commit fixado.
- **Não alterar:** skills já instaladas sem avisar.
- **Aceite:** contexto da sessão < 20 mil tokens estimados em `harness/t6.py`.

### T-09 — Piloto (P-08) · depende de T-07 e T-08 · **exige orçamento**
- Seguir `04-avaliacoes-e-benchmark.md`, seção 4, sem mudar o protocolo depois de começar.

### T-10 — Aviso de "sem revisão exigida" (P-10)
- **Alterar:** o portão envia `systemMessage` quando há código e nenhuma revisão foi exigida; `/investigar-bug` e `/corrigir-build` criam `fix/<slug>` e mini-PRD; `/kickoff` cria `feat/mvp`; condição escrita na tabela do README e do SEGURANCA.
- **Aceite:** H08 com aviso nos quatro casos.

### T-11 — Faxina (P-11) · pode virar vários commits
`sys.dont_write_bytecode` nos hooks e `__pycache__` no `.gitignore`; backup de `CLAUDE.md` e `.gitignore`; `.claude/estado/versao.json`; `instalar.py --conferir` e `--desinstalar`; aviso de arquivo aposentado; órfão de outra sessão deixa de contar como ativo; `EMPRESA.md` fechado para cargos; saídas comuns de teste não viram violação; `docs/reviews/README.md` coerente; mínimo 2.1.314; trocar "garantia forte"; apagar `.impeccable/`; versão no `PROMPT-INSTALACAO.md`.

### T-12 — Modelo falso no CI (P-13)
- Reescrever `experimentos/harness/` como `testes/test_claude_real.py`, pulado sem `claude`. **Aceite:** roda sem conta e sem rede externa.

### T-13 — Núcleo único (P-12) · experimento
- Levar `_empresa.py` para um arquivo idêntico nas duas branches, com teste que compara os dois. **Interromper** se precisar de mais de 3 desvios por plataforma.
