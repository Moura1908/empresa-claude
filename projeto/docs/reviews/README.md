# Relatórios de revisão

Nomes dos arquivos: `AAAA-MM-DD-<slug>-<tipo>.md`

| Tipo | Quem gera |
|---|---|
| `code` | `code-reviewer` |
| `appsec` | `appsec-reviewer` |
| `qa` | `qa-engineer` |
| `prr` | `sre-reviewer` (Production Readiness Review) |
| `squad` | `/review-squad` (relatório consolidado do time) |
| `bug-<slug>` | `/investigar-bug` (causa raiz e postmortem) |

Severidades: **CRÍTICO** e **ALTO** bloqueiam sempre. **MÉDIO** do `appsec-reviewer` também bloqueia, a menos que o dono aceite o risco por escrito; **MÉDIO** dos outros revisores e **BAIXO** viram dívida registrada.
