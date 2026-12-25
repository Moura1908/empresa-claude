# 05 — Plataforma, ECC, outras referências e autoria (fases 11 e 12)

Consultado em 24/12/2026. Só comecei depois de fechar o mapa e os experimentos locais.

## 1. Recursos nativos do Claude Code

| Recurso | Efeito no seu projeto | Classificação |
|---|---|---|
| `PostToolUse` do AskUserQuestion traz a resposta (testado) | permite registrar aprovação; derruba o risco residual nº 4 do `AUDITORIA.md` | **Conceito aplicável** (P-05) |
| `agent_transcript_path` no SubagentStop | permite conferir se o comando citado rodou | Requer experimento (P-09) |
| Subagentes em segundo plano por padrão | torna D-03 mais provável | Altera premissa |
| Bash no PreToolUse cobre Monitor desde a 2.1.314 | mínimo de 2.1.295 está baixo (D-22) | Altera premissa |
| Relatório por `SubagentHandback`: `last_assistant_message` traz só o texto de fechamento | se seus revisores passarem a usar essa ferramenta, o contrato não acha o bloco. Não apareceu no meu teste | Vigiar |
| Credenciais comuns escondidas por padrão no sandbox (SSH desde a 2.1.341) | parte da sua lista virou redundante; manter custa pouco | Já implementada |
| `skillOverrides` por projeto (`off`, `name-only`) | reduz as 86 descrições sem desinstalar | Conceito aplicável (P-07) |
| `omitClaudeMd` por agente | corta ~4 mil tokens de quem não precisa | Requer experimento |
| `/code-review`, plugins `security-guidance` e `claude-security` | concorrem com seus revisores; servem de **linha de base** barata | Requer experimento |
| `claude plugin eval` | compara com e sem skill | Requer experimento; não substitui seu gabarito |
| Distribuir como plugin | agentes de plugin ignoram `hooks:` do frontmatter | Incompatível hoje; sua análise continua certa |
| Sandbox "não é fronteira de segurança", segundo a própria documentação | ajustar o texto do README (D-25) | — |

Páginas: [hooks](https://code.claude.com/docs/en/hooks.md) · [subagentes](https://code.claude.com/docs/en/sub-agents.md) · [skills](https://code.claude.com/docs/en/skills.md) · [sandbox](https://code.claude.com/docs/en/sandboxing.md) · [problemas do sandbox, com o perfil AppArmor para Ubuntu](https://code.claude.com/docs/en/sandbox-troubleshooting.md) · [code review](https://code.claude.com/docs/en/code-review.md). Li por resumo automático de trechos, não as páginas inteiras.

## 2. ECC

| | Analisado antes | Agora |
|---|---|---|
| Commit | `4adeee67` (26/11/2026) | `88e768f5` (23/12/2026) |
| Versão | 2.2.3 | 2.2.3 |
| Commits entre os dois | — | 790, dos quais 417 começam com "fix" |
| Skills / agentes / comandos | 328 / 72 / 99 | 329 / 72 / 99 |
| Das suas 48 skills | — | **8 mudaram**: `security-review`, `verification-loop`, `tdd-workflow`, `e2e-testing`, `search-first`, `react-performance`, `typescript-patterns`, `web-perimeter-owasp-2025-audit` |

### Sua análise anterior continua válida?
Quase toda. A decisão de não trazer a orquestração e de fixar commit se sustenta. Dois pontos mudam:

1. **Escapou o que o ECC tem de mais útil para você:** `docker/context-profiles/complex-eval/`, que já existia no commit analisado e não aparece no `ANALISE-ECC.md`. É um benchmark com corretor escondido e executável, condição sem harness, solução de referência que precisa tirar 1,0 e metodologia escrita antes de rodar.
2. **O próprio ECC relata saturação:** na primeira rodada todas as condições tiraram 1,000, inclusive a **sem nenhum harness**; na segunda, 30 de 30. É o mesmo problema do seu cenário "loja", e um aviso: em tarefa bem especificada, skill e harness podem não mudar o resultado.

| Mecanismo | ECC | Empresa | Classificação para você |
|---|---|---|---|
| Orquestração | muitos agentes, por instrução | estado derivado de evidência | Melhor resolvida internamente |
| Roteamento de contexto | perfis (completo, enxuto, automático), com medição | todas as skills em todo lugar | **Conceito aplicável** (P-07) |
| Avaliação de resultado | corretor executável, preregistro, nota parcial | palavra-chave | **Conceito aplicável** (P-06, P-08) |
| Agente avaliador com notas de 1 a 5 | modelo julgando texto | — | Desnecessária: é opinião de modelo |
| `/model-route` | heurística em texto | modelo fixo por cargo, um decidido por eval | Melhor resolvida internamente |
| Bloqueio de comando destrutivo | opcional desde 22/12 | padrão, falha fechada | Já implementada, melhor na empresa |
| Aprendizado contínuo | observa ferramentas e cria "instincts" | evidência → hipótese → teste | Melhor resolvida internamente |
| Testes do próprio pacote | ~690 arquivos | 165 testes | incomparável por tamanho |
| Alcance | 15+ harnesses | Claude Code, e Codex em branch separada | Requer decisão (P-12) |

Onde a empresa é superior, e em que condição: **imposição de regra e revisão ligada ao código**, com sandbox ativo e dentro de `feat|fix/<slug>` com PRD. Onde o ECC é superior: **medir se o harness ajuda**.

## 3. Outras referências

| Referência | O que traz | Limite | Uso |
|---|---|---|---|
| [Evaluating AGENTS.md](https://arxiv.org/abs/2602.11988) (ETH, 2026) | arquivos de contexto não melhoraram a taxa de sucesso e encareceram a inferência em mais de 20% | tarefas de issue em Python; o resumo da v1 fala em queda, o do workshop em "sem melhora" | hipótese forte contra os ~17 mil caracteres de regras em todo agente |
| [SkillsBench](https://arxiv.org/abs/2602.12670v2) | skills curadas ajudam em média; o menor ganho foi em engenharia de software (+4,5 pontos) e 16 de 84 tarefas pioraram; focadas vencem documentação extensa | benchmark novo, versões com números diferentes | apoia P-07 |
| [Science of Scaling Agent Systems](https://arxiv.org/abs/2512.08296) | multiagente ajuda no paralelizável e piora o sequencial (39 a 70% na v1) | nenhuma das tarefas é de programação | apoia o `--enxuto` como padrão; não decide |
| [Benchmark de spec-driven da Uvik](https://uvik.net/?p=7598) | com especificação, mais tickets aceitos (80 a 84% × 72%); **nenhum ganho** em bug e em mudança de 1 a 2 arquivos | empresa que vende serviço; 50 tickets; ruído declarado de ±10 pontos; números internos inconsistentes | mesma direção: PRD só quando a tarefa é grande |
| Spec Kit, BMAD, OpenSpec, Superpowers | processo por especificação ou por papéis | só vi material secundário; não auditei código | não uso como prova |

Nada disso mede **o seu** sistema.

## 4. Autoria

| Categoria | O que é |
|---|---|
| **Implementação própria** | `instalar.py`, os 8 hooks, `fluxo.py`, `verificar.sh`, avaliador, cenário e testes. Pelo histórico e conteúdo; não fiz busca de plágio |
| **Decisão própria** | estado derivado de evidência; revisão ligada à impressão digital; violação que só o dono aceita; validador de skills; ciclo do `MELHORIAS.md` |
| **Domínio público** | STRIDE, OWASP, ADR, PRD, SLO, Conventional Commits |
| **Inspirado** | proteção de config de lint, `/corrigir-build` e `/aprender` (ECC, com crédito) |
| **Terceiro, baixado do original** | 86 skills MIT, por commit, sem redistribuir |
| **Dependência essencial** | Claude Code, python3, git |
| **Opcional** | bubblewrap, gitleaks, semgrep, osv-scanner, skills |
| **Não determinado** | quanto foi escrito por você e quanto por IA. O repositório não diz; em portfólio, diga |

1. **Diferença de instalar o ECC:** o ECC dá conhecimento; a empresa dá controle: quem escreve onde, quem aprovou o quê, sobre qual versão do código.
2. **Problema que resolve:** impedir que "aprovado" seja só uma frase do modelo.
3. **Sem as skills externas:** tudo funciona; os prompts mandam seguir sem elas.
4. **Conhecimento a internalizar:** RLS e autorização no Supabase. Você já tem o BASELINE; uma skill sua, curta, substituiria a `security-review` do ECC (P-07).
5. **Dependências justificadas:** Claude Code, git, bubblewrap, gitleaks. As 86 skills, ainda não.
6. **Proposta própria:** *revisão verificável*, uma aprovação amarrada ao código exato e conferida pelo git.
7. **Já dá para divulgar:** hooks no Claude Code real, sandbox com isca, suíte, testes de mutação.
8. **Ainda não:** "produtividade", "qualidade maior", "time completo", "única". Não busquei anterioridade.

**Núcleo × integrações:** a separação já existe (manifesto e flag). Falta inverter o padrão: skills externas como escolha, não como instalação automática.

**Estado:** fase 11 APROVADA COM RESSALVAS (documentação lida por trechos; concorrentes só por fonte secundária) · fase 12 APROVADA.
