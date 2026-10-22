# Design doc — <nome da feature>

- **Slug:** `<slug>` · **PRD:** `docs/prd/<slug>.md` · **Threat model:** `docs/security/<slug>.md`
- **Status:** rascunho | aprovado | implementado
- **Data:** AAAA-MM-DD

## Contexto e objetivos
<O que este design resolve, ligado aos critérios de aceite do PRD.>

**Não objetivos:** <o que este design deliberadamente não resolve.>

## Arquitetura
<Componentes envolvidos e como se conectam.>

```mermaid
flowchart LR
  Cliente --> API --> Banco
```

## Modelo de dados
| Tabela/entidade | Campo | Tipo | Regras (PK, FK, NOT NULL, UNIQUE, índice) |
|---|---|---|---|

**Acesso aos dados:** <políticas de acesso / RLS / isolamento por tenant.>
**Migração e rollback:** <como aplicar e como desfazer; passos destrutivos separados.>

## Contratos de API
### `MÉTODO /rota`
- **Autenticação/autorização:** <quem pode chamar>
- **Entrada:** <payload / parâmetros>
- **Saída (sucesso):** <payload>
- **Erros:** <código → motivo>
- **Idempotência:** <se aplicável>

## Observabilidade
<Logs, métricas e pontos de falha que precisam ser instrumentados.>

## Alternativas consideradas
| Alternativa | Por que foi descartada |
|---|---|

## Riscos técnicos
| Risco | Mitigação |
|---|---|

## Plano de implementação
Posse exclusiva: dois devs nunca tocam o mesmo arquivo na mesma rodada.

| # | Tarefa | Dono | Arquivos que pode tocar | Depende de | Pronto quando |
|---|---|---|---|---|---|
| T1 | | `database-engineer` | | — | |
