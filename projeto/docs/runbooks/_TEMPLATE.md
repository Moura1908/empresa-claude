# Runbook — <serviço ou feature>

## SLOs
| SLI | Meta | Janela | Orçamento de erro |
|---|---|---|---|

## Alertas
| Alerta | Condição | Severidade | Seção deste runbook |
|---|---|---|---|

## Como saber que quebrou
<Sintomas visíveis para o usuário e onde olhar: dashboard, logs, health check.>

## O que olhar primeiro
1. Health check: `<rota>`
2. Logs filtrando por `request_id` ou `service=<nome>`
3. Dependências externas: <quais e como checar>

## Mitigação
<Desligar feature flag, escalar recurso, limpar fila…>

## Rollback
<Passo a passo para reverter código e, se houver, migração.>

## Contatos e acessos
<Onde ficam os painéis e quem tem acesso. Nunca coloque senhas aqui.>
