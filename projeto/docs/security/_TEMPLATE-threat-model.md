# Threat model — <nome da feature>

- **Slug:** `<slug>` · **PRD:** `docs/prd/<slug>.md` · **Design:** `docs/design/<slug>.md`
- **Data:** AAAA-MM-DD

## Ativos
| Ativo | Por que importa |
|---|---|

## Fronteiras de confiança e fluxo de dados
<De onde vem cada dado, por onde passa, onde fica guardado. Diagrama Mermaid se ajudar.>

## Nível de risco da feature
<baixo | médio | alto> — <por quê, em linguagem simples>

## Controles do BASELINE aplicáveis
| Controle | Se aplica porque | Como será atendido |
|---|---|---|
| AZ-02 | | |

## Casos de abuso
| # | Como um atacante usaria a feature | Requisito que impede |
|---|---|---|
| AB-01 | | SEC-01 |

## Ameaças (STRIDE)
| Categoria | Cenário concreto | Probabilidade | Impacto | Mitigação | Requisito |
|---|---|---|---|---|---|
| Spoofing | | | | | SEC-01 |
| Tampering | | | | | |
| Repudiation | | | | | |
| Information disclosure | | | | | |
| Denial of service | | | | | |
| Elevation of privilege | | | | | |

## Requisitos de segurança verificáveis
| ID | Requisito | Como verificar (teste ou item de revisão) |
|---|---|---|
| SEC-01 | | |

## Privacidade (LGPD)
- **Dados pessoais coletados:**
- **Base legal provável:**
- **Minimização:**
- **Retenção e exclusão:**
- **Nunca registrar em log:**

## Segredos e dependências
<Onde ficam as chaves, como rotacionar, libs de risco.>

## Riscos aceitos
Só o dono do projeto aceita risco. Recomendações de agentes ficam com status "proposto".

| Risco | Explicação simples | Por que foi aceito | Status (proposto / aceito) | Aceito por e data |
|---|---|---|---|---|
