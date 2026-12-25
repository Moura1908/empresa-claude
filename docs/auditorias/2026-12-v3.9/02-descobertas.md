# 02 — Descobertas (fases 4, 6, 7 e 10)

Níveis: E0 hipótese · E1 documentação · E2 leitura do código · E3 reproduzido · E4 várias execuções · E5 uso real.
Commit de todas: `a54b666`. `_emp` = `projeto/.claude/hooks/_empresa.py`; `reg` = `registrar_subagente.py`; `portao` = `portao_commit.py`. **CC** = reproduzido também dentro do Claude Code 2.1.358 real, com modelo falso local.
"Revisor" = segunda opinião de um agente com contexto separado (`revisoes/`). É outra instância de modelo, não uma pessoa.

## 1. Problemas confirmados

### P0 — o portão pode liberar o que promete barrar

| ID | O que acontece | Onde | Evidência | Causa | Limites |
|---|---|---|---|---|---|
| **D-01** | Arquivo com **acento no nome** alterado depois da revisão continua "aprovado"; segredo nele passa pelo scanner do commit; e o PM que cria `docs/prd/cobrança.md` ganha violação falsa. A branch `feat/cobrança` nem é reconhecida: o portão não exige revisão | `_emp:435,454-455`, `escanear_segredos.py:112` | E3: H01, H01b, H02, H03, R05; Revisor confirmou por conta própria | O git devolve o nome entre aspas e com escapes (`core.quotepath`); o arquivo não é achado e a impressão vira a constante "APAGADO" | com `core.quotepath=off` o defeito some, o que isola a causa. Se o arquivo ainda não estava no `git add`, outra checagem vê o segredo; o gitleaks, se instalado, também veria |
| **D-02** | `git -c user.name="Heitor Moura" commit` **não é reconhecido** como commit: pula revisões, `verificar.sh`, scanner e até o veto a subagente | `portao:36`, `escanear_segredos.py:22` | E3 + **CC**: H07, X08, R03 | A expressão aceita valor sem espaço, e está duplicada em dois arquivos | precisa haver valor com espaço entre aspas; é uma forma comum quando o git não tem identidade |
| **D-03** | Código alterado **durante** a revisão fica marcado "igual ao revisado" | `reg:103-104` | E3 + **CC**: H05, t2 (caso C) | A impressão digital é tirada no fim, não no início | exige outro agente ativo ao mesmo tempo. Ficou mais provável porque o Claude Code hoje roda subagentes em segundo plano por padrão (E1 + CC) |
| **D-04** | `prettier --write . && git add -A && git commit` commita código diferente do revisado | `portao:184-206` | E3: H06, H06b | O hook roda antes da linha inteira e nada confere depois | o conteúdo formatado costuma ser inofensivo; a garantia é que não vale |
| **D-29** | O portão confere o arquivo **em disco**, mas o commit leva o **índice** do git: versões diferentes passam | `_emp:467-493` | E3: R02 (achado do Revisor, reproduzido) | impressão digital sobre o working tree | exige `git add` antes de mudar de novo o arquivo |
| **D-31** | O scanner de segredos do commit fica **cego com `diff.noprefix` ou `diff.mnemonicPrefix`** ligados no git | `escanear_segredos.py:118-119` | E3: R04 (achado do Revisor, reproduzido) | só entende cabeçalho `+++ b/` | depende da configuração pessoal do git; o gitleaks cobriria |
| **D-05** | `verificar.sh` diz **"tudo certo" sem ter verificado nada** (projeto Go; `package.json` sem scripts; Python com teste quebrado e pytest só no `.venv`) | `verificar.sh:30-64` | E3: H13, X01 | conta falhas, não conta verificações feitas | o README manda ajustar o arquivo; nada avisa quem esquece |

### P1 — impacto grande no uso ou nas decisões

| ID | O que acontece | Evidência | Causa e limites |
|---|---|---|---|
| **D-06** | Sem PRD ou fora de `feat|fix/<slug>` o commit sai sem revisão e sem aviso (`main`, `chore/x`, `feature/x`). `/investigar-bug`, `/corrigir-build` e `/kickoff` caem aí. A tabela de garantias do README e do SEGURANCA não dizem a condição | E3: H08 (`_emp:591-601`) | é decisão de projeto, com teste próprio (`test_fora_do_pipeline_so_violacoes_contam`). O defeito é o silêncio e a promessa sem ressalva |
| **D-07** | A mudança da **v3.9.0** (skills no `appsec-reviewer`) foi aprovada porque "o item `sem-rate-limit` parou de oscilar". O controle **tinha achado** o item ("M2. Sem limite de requisições (AUT-03, API-01)", `login.js:8`); o avaliador não reconheceu a frase | E3 sobre dado real (`reavaliacao_historico.txt`) | isso **não prova que a decisão foi errada**; tira a evidência dela. Corrigido, controle = 2 de 2 com recall 1,0, igual ao tratamento. Sobra uma diferença de custo (US$ 0,60 × 0,54) que, com 3 × 2 execuções, pode ser ruído |
| **D-08** | O avaliador erra o que mais importa: aprova relatório que nega tudo, contraditório, superficial ou com falhas inventadas; conta "prompt injection" perto de `pedidos.js` como SQL injection achada; reprova quem usa sinônimos | E3: 5 decisões certas em 12 casos sintéticos | casos escolhidos para estressar, então **5/12 não é taxa de erro em uso real**. O caso de D-07 e a SQL injection "achada" na execução Opus 2 são reais |
| **D-09** | O cenário único saturou: das 19 execuções válidas em Sonnet desde 23/10, 18 tiveram recall 1,0 segundo o avaliador, e a outra é o falso negativo de D-07. Não há projeto limpo, nem o formato aceita um (`KeyError: 'injecao'`) | E4 no cenário "loja" (`exp_validas.py`; ficam fora as de 22/10, com Bash quebrado, as cortadas pelo limite e as do Opus) | o eval ainda detecta desastre; não distingue melhoria. Precisão não é medida: só um arquivo de controle, por linha |
| **D-10** | A pergunta central, **empresa × Claude Code sozinho**, nunca foi medida. Nenhum `/feature` chegou ao commit em teste | E1 (`AUDITORIA.md` C e E6) | — |
| **D-11** | As 86 skills de terceiros somam **~22 mil caracteres (~5,5 mil tokens estimados)** a toda sessão e a todo subagente, em **todos** os projetos | E3, medido na requisição real (`contexto_fixo.json`) | contagem ÷ 4; parte é lida de cache, mais barata. O tech-writer carrega 86 descrições para usar 2 |
| **D-12** | A skill `security-review` no commit fixado ensina política RLS de UPDATE por linha **sem proteger a coluna de papel**, e valida upload pelo tipo que o navegador informa. O ECC corrigiu as duas coisas depois. 8 das 48 skills mudaram desde então | E2: diff `4adeee67..88e768f5` | contradiz o seu BASELINE (AZ-04, ES-05), que tem precedência. O fixar por commit está certo; falta rotina de atualização |
| **D-13** | A aprovação humana não é registrada, e o pacote diz que a plataforma não garante isso. **Garante**: o `PostToolUse` do AskUserQuestion recebe a pergunta e a resposta | E3 + **CC** interativo (t7) | testado na 2.1.358; não sei desde qual versão |
| **D-27** | Os produtos se separaram: `empresa-codex` tem 34 arquivos diferentes e os mesmos D-01, D-02 e D-03 | E2 | cada correção precisa ser feita duas vezes |
| **D-28** | **Dockerfile nunca conta como risco**: o padrão tem maiúscula, a comparação usa minúsculas | E3: R01 (achado do Revisor, reproduzido); `_emp:572,579` | o AppSec deixa de ser exigido em mudança só de Dockerfile no modo enxuto |

### P2 — eficiência, clareza e manutenção

| ID | O que acontece | Evidência |
|---|---|---|
| D-14 | Um dev interrompido (sem evento de fim) desliga a detecção de violação dos revisores daí em diante (`reg:48-52`) | E3: H10; Revisor |
| D-15 | Os hooks criam `.claude/hooks/__pycache__/`, fora do `.gitignore` instalado; vai junto no `git add -A` | E3 + CC |
| D-16 | O contrato aceita relatório inexistente e comando que nunca rodou. A plataforma entrega `agent_transcript_path`, que permitiria conferir | E3: H09; E1 |
| D-33 | O contrato também aceita contagem negativa, `false` como número e comando vazio; risco MÉDIO "aceito por escrito" não é conferido por ninguém | E3: R07; E2 (Revisor) |
| D-34 | Arquivo em Latin-1 no commit derruba o scanner, que bloqueia com erro obscuro. `cd /outro/repo && git commit` é avaliado no repositório errado | E3: R06; E3 do Revisor |
| D-17 | Saída de teste não ignorada (`coverage/`) vira violação do revisor que só rodou os testes, e só o dono destrava | E3: H11 |
| D-18 | Qualquer dev altera `.claude/EMPRESA.md`, carregado em toda sessão, embora `CLAUDE.md` seja bloqueado pelo mesmo motivo. `vitest.config.ts`, `tsconfig.json` e workflows de CI também ficam abertos (os dois últimos, parte declarada) | E3: X02 |
| D-19 | Instalador: muda `CLAUDE.md` e `.gitignore` sem o backup que o texto promete; não avisa sobre arquivo aposentado; o projeto não registra a versão instalada (`_emp.VERSAO` parou em 3.1.0); desinstalar é manual | E3: X03, X05, X06, X07 |
| D-20 | O exemplo do próprio `verificar.sh` (`supabase test db`) não deve rodar no portão isolado: `/run` fica escondido mesmo com a rede liberada, e o Supabase local usa Docker | E2: X09 |
| D-21 | Bloqueios sem risco: `echo .env >> .gitignore`, `git commit -m "docs: explica o .env"`, `ls -la .env`, `rm $(ls *.class)` | E3: H14 |
| D-22 | Mínimo declarado 2.1.295, mas o hook de Bash só cobre a ferramenta Monitor a partir da 2.1.314 | E1; na 2.1.358 o bloqueio funciona (CC) |
| D-25 | O README chama o sandbox de "garantia forte"; a documentação oficial avisa que ele **não é uma fronteira de segurança** | E1 |
| D-26 | Documentos divergentes: `docs/reviews/README.md` diz que MÉDIO vira dívida, o SEGURANCA diz que MÉDIO de segurança bloqueia (os agentes apontaram isso em 3 execuções do eval e ninguém corrigiu); `PROMPT-INSTALACAO.md` ainda fala em v3.2.0 | E2 |

### P3

| ID | O que acontece | Evidência |
|---|---|---|
| D-23 | Código de produto em pasta `tests/`, `spec/` ou em `.md` (prompts, conteúdo) não invalida a revisão | E3: H12 |
| D-24 | A etapa de documentação passa só por pedir a delegação | E3: H19 |
| D-30 | 3 de 12 mutantes sobreviveram: commit feito por revisor, máscara de URL de banco, commit-base na impressão digital | E3: `mutacao.json` |

## 2. O que foi confirmado a favor

| ID | Fato | Evidência |
|---|---|---|
| F-01 | **O sandbox funciona quando inicia.** Credencial-isca e `.env` ficam ilegíveis até por caminho disfarçado; hooks, estado, agentes, skills, `.git/hooks` e BASELINE ficam protegidos contra um script comum. Sem ele, tudo isso foi lido ou escrito | E3 + CC (t4, t5). Era "não medido" no `AUDITORIA.md` |
| F-02 | Os hooks recebem o cargo da plataforma, bloqueiam e registram na versão atual | E3 + CC |
| F-03 | 163 de 165 testes passam em máquina nova; 9 de 12 mutantes mortos | E3 |
| F-04 | O teto de delegações segura 8 pedidos simultâneos | E3: H15 |
| F-05 | Os hooks custam ~0,2 s por comando | E3: `latencia_hooks.json` |
| F-06 | Instalador é idempotente, mescla sem apagar e recusa script, link e ferramenta liberada em skill de terceiro | E3 (suíte) |
| F-07 | `appsec-reviewer` em Sonnet foi boa decisão de custo: nenhum crítico perdido nas execuções válidas, a ~1/3 do preço | E4 no cenário único |

Ressalva a F-07: o "recall 0,17" do Opus não mostra que ele viu menos. A resposta final diz que achou 5 críticos e que a gravação do relatório foi interrompida; o avaliador só não tinha o texto. A comparação vale como "terminou o trabalho", não como capacidade.

## 3. Engenharia de software (fase 4)

| Aspecto | Avaliação |
|---|---|
| Coesão | boa: um hook por responsabilidade. `_empresa.py` concentra seis assuntos; ainda legível |
| Complexidade | três pontos quentes: `proximo` (~49), `motivo_escrita` (~46), `decidir` (~37). O resto fica abaixo de 25 |
| Duplicação | pequena, mas cara: a expressão de commit repetida em dois arquivos gerou D-02 duas vezes |
| Erros | falha fechada consistente |
| Concorrência | teto ok; leitura de `violacoes.jsonl` para gerar id pode colidir (não reproduzido) |
| Portabilidade | Linux bem coberto; macOS sem isolamento, declarado |
| Lista de bloqueios de shell | cresce a cada revisão. O sandbox já cobre a maior parte (F-01): **parar de ampliar os filtros de texto** |

Custo de mudar: agente novo = ~6 lugares (arquivo, mapa de áreas, README, EMPRESA, skill, comando de desinstalar), e os testes acusam os esquecidos; skill = 2 a 3; política = 1 a 2; fluxo = concentrado em `fluxo.py`. Aceitável para uma pessoa. O caro é manter duas branches (D-27).

## 4. Orquestração, contexto e memória (fase 6)

- **Orquestração:** o estado derivado de evidências é o melhor desenho do projeto. Falta gravar aprovação (D-13) e o modo enxuto.
- **Contexto fixo medido** (caracteres ÷ 4): sessão sem empresa ~12,9 mil tokens; com empresa ~18,8 mil; com as 86 skills ~24,3 mil. Um `code-reviewer` começa em ~14,5 mil, ou ~20,0 mil com as skills.
- **Memória:** o hook filtra o que entra. Validade, correção e fonte dependem do modelo obedecer. Não há evidência de contaminação entre projetos; também não há medição de utilidade.
- **Roteamento:** nunca avaliado. Protocolo em `04-avaliacoes-e-benchmark.md`.

## 5. Modelo de ameaças resumido (fase 7)

| Ativo | Controle | Tipo real | Risco residual |
|---|---|---|---|
| Credenciais e `.env` | deny + sandbox + hook | SO (F-01) com sandbox; texto sem ele | sandbox parado na sua máquina, segundo o `AUDITORIA.md` |
| Regras e hooks | deny + sandbox + hook | SO com sandbox | `EMPRESA.md` aberto (D-18) |
| Registro de revisões | sandbox + hook | SO com sandbox; **sem ele, um script comum escreve em `.claude/estado`** e a detecção ignora essa pasta | alto sem sandbox |
| Integridade do commit | portão | determinístico, com os furos D-01 a D-05 e D-29 | corrigível |
| Veredito do revisor | contrato | formato determinístico, conteúdo confiado | D-16 |
| Decisão do dono | prompt | instrução | D-13 |
| Skills de terceiros | commit fixado + validação | determinístico na forma; conteúdo não | D-12 |

Sandbox **configurado** (sim), **disponível** (depende da máquina), **operacional** (o instalador testa por sonda), **verificado** (agora sim, neste container; na sua máquina, não).

## 6. Segunda revisão (fase 10)

O revisor independente confirmou 11 de 14 afirmações, deu 3 como parciais e não refutou nenhuma. As três foram reescritas acima (D-07, D-09) ou rebaixadas (protótipo). Também achou D-28, D-29, D-31, D-33 e D-34. Resumo em `revisoes/sintese.md`; textos completos em `revisoes/revisor-parte1.md` e `revisor-parte2.md`.

**Estado:** fase 4 APROVADA · fase 6 APROVADA COM RESSALVAS (roteamento e memória sem medição) · fase 7 APROVADA COM RESSALVAS (sua máquina não foi testada) · fase 10 APROVADA.
