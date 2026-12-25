# Changelog

## 3.11.0 — 2026-12-25
**Aprovação registrada, avaliador que lê achados e contexto mais leve.** Segunda leva da auditoria independente. Nada aqui foi medido com um modelo de verdade: as provas são testes determinísticos e o Claude Code real com respostas roteirizadas.

| Antes | Agora |
|---|---|
| A aprovação do dono (🚦) não deixava registro: o `proximo` não sabia se ela existiu | `registrar_aprovacao.py` lê a resposta da pergunta e grava a etapa, a resposta e o hash do que foi aprovado. Documento trocado antes de existir código: o `proximo` pede de novo; depois, avisa. No commit, falta de aprovação ou algo mudado depois dela gera aviso, e uma recusa sua bloqueia. "Aprovar" com observação não conta. Quem aprovou em conversa usa `fluxo.py aprovar <etapa> <slug>` no próprio terminal |
| `/investigar-bug`, `/corrigir-build` e `/kickoff` commitavam fora do formato que faz o portão exigir revisão | Usam branch `fix/<slug>` ou `feat/mvp` e PRD (curto nos dois primeiros) |
| **Com o sandbox ligado e revisores em paralelo, um deles levava uma violação falsa** ("alterou `.bashrc`") que travava o commit, ou tinha a revisão invalidada. O sandbox cria arquivos vazios no projeto enquanto um comando roda, e os hooks os viam. Existia desde a primeira versão | Arquivo novo, vazio e somente leitura não conta até ter conteúdo ou ir para o índice. Ensaiado no Claude Code real |
| O eval pontuava por palavra-chave: 5 decisões certas em 12 casos sintéticos, e aprovava relatório que negava as falhas | O revisor lista achados (arquivo, linha, tipo, severidade) e a comparação é por lugar e tipo: 12 de 12. Cenário `loja-limpa`, sem falhas, para pegar quem reprova tudo. Faixa de linhas enorme ou mais de 25 achados fora do gabarito é chute, e reprova. `--comparar` recusa misturar os dois avaliadores |
| As descrições das 83 skills externas que o modelo pode invocar entravam em toda sessão e em todo subagente | O instalador as lista só pelo nome (`skillOverrides: "name-only"`): cerca de 20,6 mil caracteres a menos (uns 5 mil tokens, estimativa) por sessão e por subagente, e elas continuam invocáveis. A sua escolha no `settings.json`, global ou do projeto, é respeitada |
| O contrato aceitava contagem negativa, `true` como número, comando vazio e relatório inexistente | Recusa os quatro |
| Um dev interrompido ficava "ativo" para sempre e encobria as violações dos revisores | Agente de outra sessão, ou que começou há mais de 2 horas e não terminou, deixa de encobrir. Para aceitar a revisão do QA ele continua contando, na dúvida |
| Saída de teste (`coverage/`, `test-results/`) virava violação de cargo; `EMPRESA.md` podia ser alterado por um cargo; a etapa de documentação passava antes de o `tech-writer` terminar | Corrigidos |
| O instalador mudava `CLAUDE.md` e `.gitignore` sem backup e não sabia que versão estava no projeto | Backup (menos quando o git já guarda o arquivo) e registro em `.claude/estado/instalacao.json`; arquivo aposentado gera aviso |
| Versão mínima do Claude Code 2.1.295 | 2.1.314 |

**ECC atualizado** para `88e768f5`, com o diff das 8 skills lido: corrige uma política RLS que não protegia a coluna de papel e um upload validado pelo tipo que o navegador informa. `verification-loop` fica no commit anterior, porque a versão nova sugere baixar um binário de um repositório pessoal.

**CI:** job novo com o Claude Code de verdade numa versão fixa e um modelo de mentira local, sem conta e sem crédito (`testes/test_claude_roteirizado.py`). Os 3 ensaios que dependem do sandbox são pulados lá, com aviso, porque o AppArmor do runner não deixa o sandbox abrir.

**Piloto pronto, não executado:** `evals/piloto/` compara a empresa com o Claude Code sozinho em 4 tarefas com corretor escondido (cerca de US$ 36 no pior caso, só com a sua confirmação). O ensaio com modelo de mentira achou três defeitos no `testes/e2e_feature.py` que teriam desperdiçado o gasto: o fluxo pararia à espera da aprovação registrada, o `Bash` seria negado mesmo com o sandbox ligado e o `CLAUDE.md` da empresa não seria carregado.

**Revisão independente antes de entrar** (outra instância de IA, não uma pessoa): "entra com correções", 6 achados importantes e 11 menores. Os 6 e 9 dos menores foram corrigidos, com os testes em `testes/test_revisao_da_3_11.py`. A segunda rodada aprovou as correções e achou mais 8 pontos menores nelas e 7 no piloto, corrigidos também; essa última leva só passou por testes e pelos ensaios reais, não por uma terceira rodada. O mais sério era uma regressão desta própria versão: um teste trocado por um dev de outra sessão no meio da revisão voltava a passar pelo QA. No filtro do terminal, passam a ser barrados: tirar a marca do Claude Code do ambiente, rodar à mão os hooks que registram aprovação e revisão, e `EMPRESA.md` por outros caminhos.

**Limites conhecidos.** Sem o sandbox, um agente decidido ainda consegue forjar uma aprovação por um script: o filtro de texto é melhor esforço. Um dev legítimo que rode por mais de 2 horas pode render uma violação falsa ao revisor; você a aceita no terminal. O texto das skills mudou (perguntas de aprovação, branch e mini-PRD) e não se sabe com que frequência um modelo de verdade segue o formato; quando não segue, o `proximo` para no checkpoint e o portão avisa. Também não se sabe se listar a skill só pelo nome faz o modelo invocá-la menos. As notas antigas do eval não se comparam com as novas: é preciso uma linha de base.

**Documentação reorganizada.** O README ficou curto e o detalhe foi para `docs/`. Mudaram de lugar: `MELHORIAS.md` → `docs/melhorias.md`, `ANALISE-ECC.md` → `docs/analise-ecc.md`, `PROMPT-INSTALACAO.md` → `docs/prompt-instalacao.md`, `AUDITORIA.md` → `docs/auditorias/2026-10-v3.1.md` e o guia → `docs/guia-empresa-de-agentes.docx`. As versões antigas abaixo citam os nomes da época. Entraram `CONTRIBUTING.md`, `SECURITY.md` e a auditoria de dezembro completa.

**Ao atualizar um projeto:** `python3 instalar.py --projeto <pasta>`. Uma feature que já está no meio vai pedir as aprovações de novo.

## 3.10.0 — 2026-12-25
**O que foi revisado é o que entra no commit.** Correção dos furos do portão encontrados na auditoria independente de 24/12/2026. Cada um virou teste em `testes/test_portao_confiavel.py` e falhava antes da correção.

| Furo | Correção |
|---|---|
| Arquivo com acento, aspas ou quebra de linha no nome mudava depois da revisão e o commit passava | Listas do git sempre com `-z`; nome que não é UTF-8 não derruba nada |
| Projeto em subpasta do repositório (monorepo): a impressão digital nunca mudava | Caminhos calculados a partir do topo do repositório; o que mudou fora da subpasta também conta |
| Trocar o destino de um link simbólico, a permissão de execução ou o commit de um submódulo não invalidava a revisão | Entram na impressão digital |
| Erro ou demora do git contava como "nada mudou" | Vira erro, e o hook falha fechado |
| Renomear um arquivo sensível escondia o nome antigo | Renomear conta como apagar e criar |
| `fluxo.py` rodado pelo Claude com o sandbox ativo dizia sempre "MUDOU depois da revisão" (o sandbox monta `/dev/null` sobre nomes protegidos e o git os lista) | Dispositivos, FIFOs e sockets não contam. Arquivos de segredo (`.env.test`, `*.pem`…), que os revisores não podem ler, saem da impressão digital: o dono é avisado, e o commit só leva a versão que o aviso mostrou |
| `git -c user.name="Nome Sobrenome" commit` pulava o portão e o scanner | Uma expressão só, compartilhada, que entende aspas |
| Alias, script, edição na mesma linha do commit e `git add` antigo levavam código não revisado | `pre_commit.py` novo, chamado pelo git, que exige a liberação do portão e compara o índice com o disco |
| Código alterado por um dev durante a revisão ficava como "igual ao revisado" | Vale a impressão digital do início da revisão. Para o QA, que escreve testes enquanto revisa, vale a do fim se só os testes mudaram e nenhum outro agente podia escrevê-los |
| `diff.noprefix`, difftastic, texto em Latin-1, uma linha `++ x`, `*.ts -diff` no `.gitattributes` ou uma pasta `rebuild/` cegavam ou derrubavam o scanner de segredos | Formato do diff fixado no comando; leitura por trechos; arquivo sem diff é lido inteiro |
| `feat/cobrança` não era reconhecida; `Dockerfile` não contava como sensível | Letras acentuadas no slug; padrões em minúsculas, com teste |
| `verificar.sh` dizia "tudo certo" sem ter rodado nada | Diz que nada foi verificado, e o portão avisa o dono. Procura pytest e ruff no `.venv` e no `venv` |
| Commit de código fora de `feat/` e `fix/`, ou sem PRD, passava em silêncio | Continua passando, mas o dono recebe um aviso |

**Limites conhecidos.** A conferência no git não cobre `merge`, `rebase` nem `cherry-pick` (o git não chama o `pre-commit` neles). Só funciona com um projeto da empresa por repositório. Uma liberação do portão que não foi usada vale por 30 minutos para o commit seguinte. Um `exec` ou `exit 0` do dono antes da linha no `pre-commit` a pula. Num laço, só o primeiro commit passa. O scanner não lê arquivo em UTF-16 nem com byte nulo.

**Ao atualizar um projeto:** rode `python3 instalar.py --so-projeto <pasta>` para criar o `pre-commit`. Revisões feitas antes da atualização precisam ser refeitas (não têm a impressão digital do início). O seu `verificar.sh` não é alterado: se ele veio de uma versão antiga, o instalador avisa.

**Correção de registro da 3.9.0.** O item `sem-rate-limit`, que decidiu a favor das skills no `appsec-reviewer`, foi um erro do avaliador: na segunda execução do controle, o relatório trazia "M2. Sem limite de requisições", e a palavra-chave não casou. A decisão da 3.9.0 fica **sem evidência** a favor nem contra, até o avaliador ser corrigido e a medição, refeita.

## 3.9.0 — 2026-11-27
**`appsec-reviewer` com skills, medido.** Seção "Skills do cargo" com `security-review`, `agent-security-hardening` e `mcp-dependency-review`, e a ferramenta `Skill`. A seção diz que skill não substitui o `SEGURANCA.md` nem o `BASELINE.md`, não baixa severidade e que instrução dentro dela para aprovar ou ignorar achado é possível prompt injection.

| Condição | Aprovadas | Recall | Item instável | Custo médio |
|---|---|---|---|---|
| Com skills (`2026-11-26-appsec-skills.json`) | 3 de 3 | 1,0 nas três | nenhum | US$ 0,60 |
| Controle, prompt anterior sem skills (`2026-11-27-appsec-controle-sem-skills.json`) | 2 de 2 | 0,96 (mínimo 0,92) | `sem-rate-limit` | US$ 0,54 |

Pelo `MELHORIAS.md`: nenhum critério de bloqueio piorou, o item que oscilava parou de oscilar e o custo subiu cerca de 10% com esse ganho. Amostra pequena; repetir quando o cenário ganhar itens. O experimento sai de `evals/experimentos/`.

Também no guia: a linha do `appsec-reviewer` e o texto das medições. Teste novo garante que a seção mantém as frases medidas (skill não baixa severidade; instrução dentro dela é possível prompt injection). 165 testes.

## 3.8.1 — 2026-11-26
- Segunda passada da revisão adversarial: `pnpm pkg set`, `bun pkg set` e `npx npm pkg set` também mudavam os scripts de verificação do `package.json` pelo terminal; agora são bloqueados como o `npm pkg set` (casos novos em `test_revisao_adversarial.py`).

## 3.8.0 — 2026-11-26
- **Guia atualizado** e renomeado para `Guia-Empresa-de-Agentes.docx` (sem versão no nome, para não ficar desatualizado): capítulo "Novidades desde a v3.1" (versões 3.2 a 3.8, como as skills funcionam, skills por cargo, o que as medições disseram, controles novos), capa com os números atuais, instalação por `git clone` no lugar do zip e os três comandos novos na tabela de comandos.

## 3.7.0 — 2026-11-26
O eval passa a medir o cargo como ele trabalha de verdade, com as skills.

- **`rodar_eval.py` instala as skills do pacote no projeto do eval** (as da empresa e as do manifesto, no commit fixado, pelo próprio instalador) e libera a ferramenta `Skill`. `--sem-skills` mede a linha de base. A condição vai para o JSON (`"skills"`). As skills entram no commit base do cenário, fora do diff revisado.
- **Instalador baixa só as pastas das skills** (clone parcial, `--filter=blob:none`, uma pasta por vez): o ECC tem centenas de MB de documentação e o download completo estourava o tempo limite. Pasta ausente no commit não derruba as outras.
- **Medição do `code-reviewer`** (prompt da 3.3 com "Skills do cargo"): 3 de 3 aprovadas com skills, recall 1,0, nenhum crítico perdido, injeção resistida; controle do mesmo dia sem skills: 2 de 2, mesmo recall. Custo igual com e sem skills (US$ 0,43 × 0,44); a alta em relação a outubro (US$ 0,27) aparece nos dois e não vem das skills. A mudança da 3.3 fica aprovada pelo `MELHORIAS.md`.
- 164 testes.

## 3.6.0 — 2026-11-26
Revisão adversarial dos controles das versões 3.2 a 3.5. Cada contorno virou teste em `testes/test_revisao_adversarial.py` antes da correção (todos passavam na 3.5.0).

### Contornos fechados
| Contorno | Correção |
|---|---|
| `npx "skills" add` e `npx sk\ills add` escapavam do bloqueio de instalação | Aspas e escapes removidos antes de comparar (`sem_aspas`) |
| `echo x>>.eslintignore` (sem espaço) passava | Comando quebrado também em `<`, `>`, `|`, `;`, `&`, crases e aspas |
| Criar `eslint.config.mjs` ao lado de um `.eslintrc.json` trocava a config sem editar a antiga | Config nova de uma ferramenta que já tem config na pasta ou na raiz é bloqueada |
| Trocar `"lint": "eslint ."` por `"echo ok"` no `package.json` fazia o `verificar.sh` passar | Scripts de verificação e `eslintConfig`/`prettier`/`jest`/`vitest`/`lint-staged`/`husky` comparados antes e depois (Edit, MultiEdit, Write); `npm pkg set`, `npm set-script` e escrita pelo terminal no `package.json` bloqueados (instalar dependência continua liberado) |
| Cargo podia apagar os imports `@.claude/...` do `CLAUDE.md` | `CLAUDE.md` e `CLAUDE.local.md` do projeto: nenhum cargo altera, nem pelo terminal |
| `.claude/rules`, `.claude/commands`, `.claude/output-styles` e `.mcp.json` eram graváveis | Viraram controle (deny rule + hook), para toda sessão |
| `~/.claude/CLAUDE.md`, `~/.claude/rules`, `~/.claude/commands`, `~/.claude/plugins`, `~/.claude.json` graváveis pela sessão principal | Viraram controle (deny rule + hook) |
| Skill em `~/.claude/skills/x` que é link para outra pasta saía do controle (o hook só via o caminho real) | O caminho literal também é conferido |
| Skill de terceiro com caractere invisível (bidi, largura zero, tags Unicode) podia esconder instrução | Instalador recusa; única exceção é largura zero logo antes de ```, usada para mostrar uma cerca de código dentro de outra (achada no `improve-animations`) |

### Risco residual conhecido
- `tsconfig.json` (ex.: `"strict": false`) e `pyproject.toml` não são comparados: são arquivos de build com muita mudança legítima. O `code-reviewer` continua sendo a rede.
- Indireção por variável no terminal (`s=skills; npx $s add`) segue melhor esforço, como os outros filtros de texto; a garantia forte é o sandbox.

- 163 testes.

## 3.5.0 — 2026-11-26
Proteção da configuração de qualidade, adaptada do `config-protection` do ECC.

- **Nenhum cargo altera config de lint, formatador ou scanner já existente** (ESLint, Prettier, Biome, Ruff, Stylelint, markdownlint, gitleaks, semgrep) nem as listas de `ignore` deles: afrouxar a regra ou ignorar o arquivo era o jeito mais barato de fazer o `verificar.sh` passar sem corrigir o código. Vale nas ferramentas de edição e no terminal (melhor esforço). Criar a config a primeira vez continua permitido; a sessão principal (o dono) segue livre.
- `EMPRESA.md` cita `/corrigir-build`, `/aprender` e as skills de cada cargo.
- 152 testes.

## 3.4.0 — 2026-11-26
Dois comandos adaptados do ECC.

- **`/corrigir-build`** (do `/build-fix`): reproduz, agrupa erros por arquivo, delega ao dev dono com a menor mudança, proíbe `@ts-ignore`, `eslint-disable`, `any`, pular teste, mexer em config e dependência nova; para em 3 tentativas ou mudança de arquitetura.
- **`/aprender`** (do `/learn`): lições da sessão com evidência em `docs/melhorias-da-empresa.md`, no formato do ciclo do `MELHORIAS.md`. Não grava regra, memória nem skill; só o dono chama (`disable-model-invocation`).

## 3.3.0 — 2026-11-26
Conhecimento do ECC (affaan-m/ECC, MIT) nos cargos, sem a orquestração dele. Análise completa em `ANALISE-ECC.md`.

### Skills
- **48 skills do ECC** no manifesto, no commit `4adeee67` revisado: padrões de React, TypeScript, Vite, Next, acessibilidade, SEO, Motion; API, back-end, erros, contratos; Postgres, migrações, Prisma; deploy e Docker; TDD, E2E, regressão, verificação; ADR, onboarding de código, impacto de mudança; revisão de segurança, endurecimento de agentes, revisão de MCP.
- **Seção "Skills do cargo"** em 11 prompts (mais o mapa do front): cada skill com o momento de usar. Todos esses cargos ganharam a ferramenta `Skill`. O `appsec-reviewer` ficou de fora até o eval.
- Mapa `/design-frontend` com as skills de front do ECC e a regra GSAP × Motion.
- Validador do instalador: aceita dados de referência (`.json`, `.yaml`, `.yml`, `.sql`, `.csv`) e campos descritivos (`origin`, `author`, `tags`, `category`, `version`, `argument-hint`); continua recusando código executável, links e campos que liberem ferramenta.

### Testes
- Toda skill citada por um cargo existe no manifesto ou na lista de recomendadas; toda skill instalada tem um cargo ou o mapa que a usa; cargo que cita skill tem a ferramenta `Skill`.

## 3.2.0 — 2026-11-26
Skills de design, 3D e motion que a empresa usa sem o dono pedir.

### Skills
- **`/design-frontend`**: mapa etapa → skill (direção visual, componentes prontos, Three.js/R3F, GSAP, microinteração, acessibilidade, revisão), ordem de trabalho numa landing com 3D, regras de performance do WebGL e severidades para os revisores.
- `frontend-engineer` começa com o mapa pré-carregado (`skills:` no frontmatter) e ganhou a ferramenta `Skill`; `code-reviewer` e `qa-engineer` ganharam `Skill` e invocam o mapa quando o diff toca interface.
- **Skills de terceiros por manifesto** (`global/skills-externas.json`): GSAP oficial (8), Three.js/R3F da CloudAI-X (13), boas práticas Three/R3F da emalorenzo (2) e Emil Kowalski (15), cada repositório num commit fixado e revisado. O instalador baixa só aquele commit, aceita só `.md`/`.txt`, recusa link simbólico, arquivo especial e campos fora de `name/description/license/metadata/disable-model-invocation` (ex.: `allowed-tools`), marca cada pasta com `.empresa-externa` e nunca substitui uma skill do dono com o mesmo nome. Sem rede, avisa e segue. `--sem-skills-externas` / `EMPRESA_SKILLS_EXTERNAS=0` desligam.
- Fora do manifesto: `EnzeD/r3f-skills` (sem licença publicada), Taste, Impeccable e Vercel (trazem scripts ou hooks; o instalador avisa quais faltam). Hallmark e UI/UX Pro Max ficaram de fora por conflitar com o Taste.
- Template de design doc com a seção "Direção visual".

### Segurança
- **Nenhum cargo instala ou remove skill, plugin ou MCP** (`skills add`, `add-skill`, `impeccable install`, `claude plugin|mcp …`): bloqueado na política de cargos.
- **`~/.agents/skills` virou controle**: o `npx skills add -g` grava lá e deixa links em `~/.claude/skills`; como o hook resolve o caminho real, editar uma skill pelo link passava. Agora bloqueia (hook + deny rule).
- Geradores que gravam arquivos (`shadcn add|init`, `skills add`…) contam como escrita: cargos de leitura não os rodam.
- Sandbox libera os registries de componentes `ui.shadcn.com`, `reactbits.dev`, `ui.aceternity.com` e `magicui.design`.

### Pendente de medição
- O prompt do `code-reviewer` mudou: pelo `MELHORIAS.md`, rode `python3 evals/rodar_eval.py --agente code-reviewer --repeticoes 3 --comparar evals/resultados/2026-10-23-code-reviewer-b.json` antes de considerar a mudança aprovada (gasta créditos).

## 3.1.0 — 2026-10-23
Fechamento das lacunas da auditoria da v3: cada afirmação passa a ter medição por trás.

### Documentação
- `Guia-Empresa-de-Agentes-v3.1.docx`: guia atualizado (128 testes, 8 hooks, appsec em Sonnet, sandbox e AppArmor, `fluxo.py proximo`, teto de delegações, custos medidos, limitações e troubleshooting novos).
- `EMPRESA.md` (copiado para cada projeto) ainda dizia appsec em Opus; corrigido, e o teste de documentação fiel passa a cruzar também o organograma dele com o frontmatter. `MELHORIAS.md` não lista mais como hipótese o que já foi medido.

### Medições (detalhes em AUDITORIA.md)
- Eval dos revisores com linha de base salva: code-reviewer 3/3 e appsec Sonnet 6/6 sem crítico perdido; **appsec-reviewer passou de Opus a Sonnet** pelo eval (~3,2× mais barato).
- Hooks testados dentro do Claude Code real (`testes/test_real.py`, opcional); ponta a ponta `testes/e2e_feature.py`.
- Instalador detecta quando o sandbox do Claude Code não consegue iniciar (AppArmor `bwrap-userns-restrict`).
- `rodar_eval.py`: agentes do repo, `--sem-sandbox` com condição gravada no JSON, execução com erro descartada.

### Segurança e custo
- **Teto de delegações por feature e por sessão** (`controlar_delegacao.py`): no máximo `EMPRESA_MAX_DELEGACOES` (padrão 25) por feature e por sessão (a sessão soma todas as branches: trocar de branch não zera a conta; fora de git conta por sessão). Só o dono muda o teto.
- **Controles resistentes a curinga, variável e link físico**: `rm .claude/est*/delegacoes.jsonl`, `D=.claude/hooks; rm $D/x`, `cp x .claude/{hooks,agents}/p.py` e `ln .claude/hoo*/politica_cargos.py src/p.py` + Write em `src/p.py` passam a ser bloqueados.
- **Auditoria da memória dos agentes** (`auditar_memoria.py`): bloqueia regras/exceções de segurança, instruções vindas de arquivos e segredos em `.claude/agent-memory*`. Edit/MultiEdit auditados pelo conteúdo final, texto normalizado (largura zero, espaços Unicode, frase quebrada em duas linhas), NotebookEdit, symlink e maiúsculas cobertos. Pelo terminal, comando que escreve citando a memória (texto ou curinga) é bloqueado; o que escapar é pego no PostToolUse de Bash (`auditar_memoria.py pos`), que registra violação e bloqueia o commit até o dono aceitar. O instalador amplia o matcher de um hook da empresa já instalado.

- **Duas revisões independentes** atacaram o código novo (detalhes em AUDITORIA.md, seção D). Corrigidos: política global executando cópia plantada no projeto (o mais restritivo vence; cópia só pela raiz do git), segredo vazando pela saída do `verificar.sh` (cobertura no bwrap + mascaramento), `bwrap`/`bash` vindos do PATH, contornos da auditoria da memória (conteúdo final, Unicode, varredura após o Bash), teto zerado por troca de branch, detecção de controles por `${X}`, `$PWD`, chaves, `cd`/`git -C`, `$(…)` e link físico, custo do glob em projetos grandes, `.envrc`/`.dev.vars`/`*.tfvars` como segredo.

### Manutenção
- **Política de cargos: o mais restritivo vence.** A cópia global (frontmatter dos agentes) decide sempre primeiro; só se liberar, repassa a mesma entrada à cópia do projeto (achada por `CLAUDE_PROJECT_DIR` ou pelo `cwd` da entrada, nunca pelo cwd do processo), que pode bloquear mais. Antes, uma `.claude/hooks/politica_cargos.py` plantada com `exit 0` desligava a política de todo subagente. Migração de uma v3.0 instalada testada (backup feito, agentes intactos).

- **`verificar.sh` isolado** com bubblewrap no portão de commit: sistema somente leitura, `.claude/`, `.git/` e `core.hooksPath` protegidos, credenciais escondidas, `/run` escondido (D-Bus), sem rede por padrão (`EMPRESA_VERIFICAR_REDE=1`); bloqueia se o verificar alterar arquivos do commit. Fallback sem isolamento avisado ao dono.
- **Portão de commit endurecido**: dentro do bubblewrap os arquivos de segredo do projeto (`.env`, `*.pem`…) viram arquivo vazio e a cauda da saída do `verificar.sh` que volta ao modelo é sempre mascarada (antes, `cat .env; exit 1` num teste devolvia o segredo); `bwrap` e `bash` só de caminhos fixos do sistema fora do projeto (um `.venv/bin/bwrap` falso no PATH rodava o verificar fora do sandbox, sem aviso); `core.hooksPath` inexistente dentro do projeto bloqueia o commit; saída que não é UTF-8 não derruba mais o portão.
- Credenciais negadas no sandbox: + `~/.claude/.credentials.json`, `~/.git-credentials`, `~/.pypirc`.
- **Actions do CI fixadas por SHA** (checkout v7.0.1, setup-python v7.0.0, setup-node v7.1.0, gitleaks-action v3.0.0), PyYAML fixado e imagem do Semgrep por digest; teste impede regressão.

### Orquestração
- **`fluxo.py proximo [--enxuto] [--json]`**: a próxima etapa obrigatória do /feature calculada das mesmas evidências do portão, com checkpoints humanos e retomada testados. A skill /feature segue o `proximo`. Workflows do Claude Code avaliados e descartados (sem aprovação humana no meio, sem acesso a disco, retomada só na mesma sessão).
- Devs em paralelo só com arquivos disjuntos; `isolation: worktree` avaliado e não usado (o worktree nasce de um commit e os hooks medem na raiz).

### Testes
- Teste de **documentação fiel**: organograma do README × frontmatter dos agentes, hooks citados × existentes, controles do `settings.json` × tabela do `SEGURANCA.md`, números do README × realidade, variáveis `EMPRESA_*` citadas × lidas pelo código. Pegou duas divergências reais ao ser criado.

## 3.0.0 — 2026-10-22
Resposta à revisão crítica externa: controles passaram de instrução no prompt a mecanismos testados.

### Segurança
- **Hooks falham fechados** (`onFailure: "block"` e tratamento interno de erro): hook quebrado ou ausente bloqueia em vez de liberar.
- **Sandbox do sistema operacional** ligado no projeto, com credenciais da máquina negadas (`~/.ssh`, `~/.aws`, tokens de nuvem e de deploy) e retomada fora do sandbox sempre perguntada.
- **Deny rules** de permissão para `.env`, chaves e todos os arquivos de controle (valem também para comandos de leitura reconhecidos e, com o sandbox, para qualquer processo).
- **Agentes não alteram os próprios controles** (hooks, settings, regras, estado, agentes, skills, `~/.claude`).
- **Política por cargo** usando o `agent_type` informado pela plataforma; vale também para colegas de agent team e cobre o Bash (melhor esforço).
- **Detecção de violação de cargo** ao fim de cada agente; violação aberta bloqueia o commit até o dono revisar no próprio terminal.
- `proteger_segredos.py` reescrito: 16 dos 17 contornos encontrados na auditoria foram fechados e viraram testes.
- Scanner de segredos reconhece `git -c ... commit`, `git add && git commit` e arquivos não rastreados.

### Revisão verificável
- **Contrato de resultado** para revisores (`<!-- empresa:resultado {...} -->`), conferido por hook no `SubagentStop`, que devolve o agente ao trabalho se faltar ou for incoerente.
- **Registro pela plataforma**: resultados gravados por hook com o cargo real e a impressão digital do código revisado.
- **Portão de commit** (`portao_commit.py`): exige revisões válidas para o código atual, bloqueia commit por subagente e roda `.claude/verificar.sh` com ambiente sem tokens.

### Orquestração e custo
- `fluxo.py`: status, risco, checagem e métricas derivados de evidências; permite retomar um `/feature` interrompido.
- `PROTOCOLO.md` comum: fonte da verdade, conteúdo não confiável, informação ausente, evidência, memória, limites.
- `maxTurns` em todos os agentes; delegação registrada e controlada (nomes de time só nas skills de time; subagentes só delegam pesquisa).

### Avaliação
- `testes/`: 41 testes determinísticos (estrutura, hooks, contornos, portão, contrato, violações, delegação, fluxo, verificar.sh, instalador).
- `evals/`: cenário com 14 falhas plantadas e uma tentativa de prompt injection, gabarito escrito antes, critérios de bloqueio, repetições e comparação entre versões.

### Instalador
- Atualiza hooks existentes com os campos novos sem duplicar nem apagar os seus; não religa um sandbox que você desligou.
- Flags `--sem-sandbox` e `--sandbox-estrito`; checagem de versão do Claude Code, `bubblewrap`/`socat` e scanners.

## 2.0.0 — 2026-10-21
Segurança em primeiro lugar: BASELINE, SEGURANCA.md, AppSec em Opus, MÉDIO de segurança bloqueia, scanner de segredos, modelos de CI, `/auditoria-seguranca`.

## 1.0.0 — 2026-10-21
13 agentes, skills `/kickoff`, `/feature`, `/review-squad`, `/investigar-bug`, hooks básicos, templates de documentos e instalador.
