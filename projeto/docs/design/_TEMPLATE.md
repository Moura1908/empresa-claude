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

## Direção visual (só se a feature tem interface)
- **Estilo:** <uma frase concreta, ex.: "editorial escuro com objeto 3D cromado líquido no hero">; skill de direção usada ou `DESIGN.md` seguido.
- **Paleta e fontes:** <tokens ou referência ao design system.>
- **Referências:** <2 a 5 links ou prints.>
- **3D e motion:** <o que é 3D, o que é shader, o que anima no scroll; dependências previstas (three, @react-three/fiber, gsap, lenis…).>
- **Orçamento:** <peso máximo do 3D na primeira dobra, fallback para celular fraco e para `prefers-reduced-motion`.>
- **Componentes de terceiros:** <registries e itens do shadcn que serão copiados.>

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
