# 06 — Oportunidades, propostas e roadmap (fases 13 a 18)

Confiança e esforço são meus. Esforço: **P** até 1 h, **M** meio dia, **G** dias, para você com IA. Nada foi implementado.

## 1. Propostas aprovadas

| ID | Proposta | Resolve | Decisão | Prior. | Esforço |
|---|---|---|---|---|---|
| **P-01** | Nomes de arquivo robustos (`-z`, bytes, prefixo fixo no diff) e slug com acento | D-01, D-31, D-34 | planejamento | P0 | P |
| **P-02** | Conferir a revisão num **`pre-commit` do git**, sobre o índice | D-02, D-04, D-29 | planejamento | P0 | M |
| **P-03** | Impressão digital no início da revisão | D-03 | planejamento | P0 | P |
| **P-04** | `verificar.sh` honesto: conta o que rodou e avisa quando foi zero | D-05, D-20 | planejamento | P0 | P |
| **P-05** | Registrar aprovações do dono por hook | D-13 | planejamento | P1 | M |
| **P-06** | Corrigir o avaliador e refazer a decisão da v3.9.0 | D-07, D-08, D-09 | planejamento | P1 | M |
| **P-07** | Skills externas por escolha e por projeto; atualizar ou trocar a `security-review` | D-11, D-12 | planejamento | P1 | P |
| **P-08** | Piloto empresa × Claude Code sozinho | D-10 | experimento | P1 | M + até US$ 36 |
| **P-09** | Contrato confere relatório, tipos e comandos no transcript | D-16, D-33 | planejamento (transcript: experimento) | P2 | P/M |
| **P-10** | Portão avisa quando não exigiu revisão; `/investigar-bug` e `/corrigir-build` criam `fix/<slug>` + mini-PRD | D-06 | planejamento | P1 | P |
| **P-11** | Faxina: Dockerfile, `__pycache__`, versão instalada, backup, documentos, versão mínima, órfão | D-14, D-15, D-17 a D-19, D-22, D-25, D-26, D-28 | planejamento | P2 | M |
| **P-12** | Uma base só para Claude e Codex | D-27 | experimento | P1 | G |
| **P-13** | Harness de teste com modelo falso, no CI | evita regressão como D-03 | planejamento | P2 | M |
| **P-14** | `security-architect`, `sre-reviewer` e `tech-writer` só quando o risco ou a mudança pedem | custo | experimento, depois de P-08 | P3 | P |
| **P-15** | "3 decisões que você precisa saber defender" na entrega do `/feature` | aprendizado e portfólio | experimento | P3 | P |

## 2. As quatro que mudam o projeto

### P-02 — A conferência sai do texto do comando e vai para o git
- **Hoje:** `portao_commit.py` procura "git … commit" no texto e confere o disco **antes** da linha rodar.
- **Causa (confirmada):** o texto não é o commit. Aspas, alias, formatador na mesma linha e índice escapam por definição.
- **Alternativas:** manter e aceitar; melhorar a expressão (o protótipo fez: resolve D-02, não resolve D-04 nem D-29, e sempre haverá outra forma); conferir depois do commit (detecta, não impede, e um `grep "git commit"` geraria violação falsa); **`pre-commit`**.
- **Recomendada:** um `pre-commit` que só age com `CLAUDECODE` no ambiente. Ele calcula a impressão do **índice** e compara com as revisões. O `PreToolUse` continua rodando o `verificar.sh` e o veto a subagente.
- **Evidência de viabilidade:** no Claude Code real, com sandbox, ele viu **5 de 5** formas (aspas, alias, edição na mesma linha, índice diferente do disco) e não incomodou o commit do dono (`cc_t8_precommit.txt`).
- **Riscos:** projeto com husky usa outra pasta de hooks (encadear, não substituir); `--no-verify` precisa ser barrado no filtro; sem sandbox, um script pode apagar o hook.
- **Reversão:** apagar um arquivo.
- **Rejeitar se:** atrapalhar commit seu no terminal, ou se não der para conviver com husky.

### P-05 — Aprovação registrada
- **Causa:** premissa antiga ("a documentação não garante"). Testei: garante a pergunta e a resposta.
- **Recomendada:** `PostToolUse` do AskUserQuestion grava em `.claude/estado/aprovacoes.jsonl` a etapa, a resposta e a **impressão digital do documento aprovado**. `fluxo.py proximo` só passa se a resposta foi "Aprovar" e o documento não mudou depois.
- **Cuidado:** o rótulo da pergunta precisa de marca fixa (por exemplo `[empresa:design]`). Quando o dono escreve texto livre, conta como **não aprovado**, por segurança.
- **Limite honesto:** prova que você clicou, não que leu.
- **Bônus:** histórico de decisões verificável, que nenhuma frase de README substitui.

### P-06 + P-08 — Medir antes de crescer
P-06 vem primeiro: medir com régua torta gasta crédito à toa. Regra até lá: **nenhuma versão nova se justifica pelo eval atual.** Detalhes em `04`.

### P-07 — Skills por escolha
- **Alternativas:** manter 86; desinstalar todas; **pacotes por projeto** (`web`, `3d`, `supabase`), com `skillOverrides` para o resto.
- **Recomendada:** padrão sem skill externa. As 38 de 3D e motion (GSAP, Three.js, Emil Kowalski) só entram em projeto que usa isso.
- **Medir:** contexto fixo cai de ~24,3 para menos de ~20 mil tokens na sessão, sem piorar o piloto.
- **Agora, em qualquer cenário:** tirar ou atualizar a `security-review`, porque ela contradiz o seu BASELINE.

## 3. Interações

| Combinação | Efeito |
|---|---|
| P-01 antes de P-02 e P-03 | todas usam a mesma impressão digital; fazer fora de ordem é retrabalho |
| P-03 + REPROVADO | se o código mudou no meio, corrigir vem antes de rever; senão gasta revisão a mais |
| P-04 bloqueando + projeto só HTML | quebraria landing page: por isso **avisa**, não bloqueia |
| P-02 + P-10 | aviso repetido irrita; um só, no `pre-commit` |
| P-07 durante P-08 | muda a condição no meio; fazer P-07 antes |
| Tudo + P-12 | sem base única, cada item custa o dobro |

## 4. Contestação (fase 17)

| Proposta | Objeção mais forte | Resultado |
|---|---|---|
| P-01 | "é raro" | não para quem escreve em português; mantida |
| P-02 | "mais um mecanismo" | substitui filtros, não soma; mantida |
| P-03 | "a skill já proíbe sobreposição" | regra em texto, e o padrão da plataforma mudou; mantida por ser barata |
| P-09 (transcript) | formato interno pode mudar | rebaixada a experimento, com desligamento se o formato não bater |
| P-12 | pode custar mais do que economiza | experimento: começar só pelo núcleo `_empresa.py` |
| P-14 | cortar segurança por palpite | só depois de medir |
| P-15 | vira ruído | 3 linhas; se você pular 3 vezes seguidas, remover |

### Rejeitadas ou adiadas

| Ideia | Decisão | Motivo |
|---|---|---|
| Novos agentes | rejeitada | nenhuma tarefa sem dono |
| Reescrita | rejeitada | o núcleo é bom e testado; as falhas são locais |
| Mais filtros de texto no Bash | rejeitada | o sandbox já cobre; cada filtro traz falso bloqueio (D-21) |
| Painel visual | adiada | faltam dados que mereçam painel |
| Escolha automática de modelo | adiada | sem histórico confiável |
| Memória mais elaborada | adiada | nem a atual tem utilidade medida |
| Mais skills | rejeitada | D-11 |
| Virar plugin | adiada | agentes de plugin perdem os hooks |
| Bloquear todo commit fora de `feat|fix` | rejeitada | atrapalha uso normal; basta avisar (P-10) |

## 5. As hipóteses da fase 13

| Hipótese | Situação |
|---|---|
| Classificar complexidade; agentes por risco | `fluxo.py risco` já faz metade; estender em P-14 |
| Roteamento por evidência; modelo por histórico; qualidade por agente | dependem de P-06 e P-08 |
| Orçamento por tarefa | já há teto por contagem; a plataforma informa tokens só de agente em primeiro plano |
| Retrabalho recorrente; gargalos | já dá: `resultados.jsonl` tem reprovações por cargo; falta um resumo entre features |
| Recuperação de sessão | já implementada; falta salvar o modo enxuto |
| Decisões humanas verificáveis | **P-05** |
| Aprendizado supervisionado | já existe (`/aprender`); falta fechar a entrada |
| Conhecimento por projeto; informação obsoleta | sem problema demonstrado, exceto skills (D-12) |
| Avaliar planejamento e visual | fase 3 do benchmark, com você pontuando |
| Diagnóstico de instalação; integridade | juntar num `instalar.py --conferir` (dentro de P-11) |
| Relatórios reproduzíveis; comparar versões | P-06 e P-13 |
| Perfis por projeto | P-07 |
| Opcional ausente | já funciona |
| **Não estava na lista:** harness com modelo falso | **P-13**. Achou D-03 e provou P-02 e P-05 sem gastar crédito |

## 6. Uso diário (fase 14)

| Perfil | Trava onde |
|---|---|
| Iniciante | 297 linhas de saída, 15 avisos, 3 arquivos de regra para entender; não sabe se deu certo. Falta um "está pronto / falta isto" |
| Você, todo dia | bloqueio em `echo .env >> .gitignore`; violação por `coverage/`; `/feature` completo para coisa pequena; duas branches |
| Colaborador | sem CONTRIBUTING, sem tag, sem release; a suíte ajuda muito |

Controle e compreensão: bom em segurança (os achados explicam o risco em linguagem simples), fraco em arquitetura: você aprova o design, mas nada pede que explique o porquê. P-15 ataca isso com três linhas.

## 7. Portfólio (fase 15)

| Quem olha | Gosta | Desconfia |
|---|---|---|
| Tech lead, sênior | testes, estado por evidência, limitações honestas | "melhora o quê?" sem número |
| Plataforma | instalador idempotente, CI por SHA | sem release |
| Segurança | ameaças, sandbox testado | lista de bloqueio por texto; furos D-01 e D-02 |
| Open source | licença, changelog | sem CONTRIBUTING, SECURITY nem inglês |
| Recrutador | "13 agentes" | não entende em 30 s |

- **30 segundos:** uma frase e um GIF: o revisor aprova, o código muda, o commit é barrado.
- **5 minutos:** esse roteiro rodando com o modelo falso, sem conta nem crédito (P-13).
- **30 minutos:** `AUDITORIA.md`, esta auditoria, o eval antigo **com o erro que ele tinha** e a correção. Mostrar que você achou um falso negativo na própria régua vale mais que recall 1,0.

## 8. Arquiteturas

| | Atual | Mínima necessária | **Recomendada** | Longo prazo |
|---|---|---|---|---|
| Portão | texto do comando | + P-01, P-03 | `pre-commit` no índice | igual |
| Aprovação | prompt | prompt | registrada | histórico entre projetos |
| Skills | 86 globais | tirar a desatualizada | por projeto | próprias, medidas |
| Avaliação | palavra-chave | sinônimos | estruturada + executável | validação reservada |
| Plataformas | duas branches | duas | núcleo único | adaptadores |

**Ficam estáveis:** `fluxo.py` por evidências, contrato por bloco, validador de skills, política por cargo, BASELINE, ciclo do `MELHORIAS.md`.

## 9. Roadmap

Troquei a ordem sugerida: medir (onda 2) vem antes de eficiência, e a base única entra cedo, porque dobra o custo de tudo.

| Onda | Objetivo | Inclui | Não inclui | Pronto quando | Parar se | Estimativa |
|---|---|---|---|---|---|---|
| **0** | O portão cumpre o que promete | P-01, P-02, P-03, P-04, Dockerfile | novos recursos | `exp_hooks` e `exp_revisor` sem FALHA nesses itens; suíte verde; seu commit no terminal intacto | P-02 brigar com husky → usar só detecção pós-commit | 2 a 3 dias |
| **1** | Consolidar | P-05, P-10, P-11, P-12 (só o núcleo) | porte completo do Codex | aprovação aparece no `fluxo.py status`; um arquivo de núcleo para as duas versões | o núcleo exigir muitos "se Codex" | 3 a 5 dias |
| **2** | Saber se ajuda | P-06, P-07, P-08, P-13 | ajustar prompt | avaliador acerta 12 de 12; cenário limpo; piloto publicado, dê o que der | US$ 36 ou 3 falhas de ambiente | 3 a 5 dias + créditos |
| **3** | Gastar menos | P-14, `omitClaudeMd`, prompts | — | mesma taxa de sucesso, custo menor | qualquer crítico perdido | depende da 2 |
| **4** | Identidade | revisão verificável como tema; skill própria de RLS; P-09, P-15 | — | demo sem conta | — | 2 dias |
| **5** | Produto | tag, release, CONTRIBUTING, SECURITY, README curto, inglês, desinstalar | — | alguém instala sem ajuda | — | 2 dias |

As estimativas são de ordem de grandeza: o protótipo de 53 linhas dá base só para a onda 0. Reversão de cada onda: um commit por proposta, `git revert`, e reinstalar.

**Caminho crítico:** P-01 → P-02/P-03 → P-06 → P-08 → tudo da onda 3.

**Três primeiras intervenções:**
1. **P-01 + P-02 + P-03**, o portão de verdade.
2. **P-06**, a régua.
3. **P-08**, a resposta que falta.

**Estado:** fases 13 a 18 APROVADAS.
