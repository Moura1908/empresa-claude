# Runbook — incidente de segurança

> MODELO: o `/kickoff` copia para `docs/runbooks/incidente-seguranca.md` e preenche os campos entre `< >`.

## Sinais de que pode ser um incidente
- Alerta de pico de 401/403, de cadastros, de erros 5xx ou de gasto.
- Cliente relatando ver dados que não são dele.
- Aviso de vazamento de chave (GitHub, provedor de nuvem, gitleaks).
- Ações de admin ou alterações de dados que ninguém fez.

## Primeira hora — conter
1. **Não apague nada.** Logs e registros são a prova do que aconteceu.
2. Se houver chave envolvida: **revogue e troque agora** (ver "Vazou um segredo" em `docs/security/BASELINE.md`).
3. Se o problema for uma funcionalidade: desligue-a (feature flag) ou reverta o último deploy: `<comando de rollback>`.
4. Se for ataque de volume: ative o modo de proteção reforçada na borda (`<ex.: "Under Attack" na Cloudflare>`) e endureça o rate limit.
5. Troque as senhas e encerre as sessões das contas administrativas se houver suspeita de acesso indevido.

## Investigar
- Desde quando? Que dados? Quantos usuários? Por qual caminho?
- Onde olhar: `<logs da aplicação>`, `<logs do banco / Supabase>`, `<logs da borda>`, `<logs do provedor de hospedagem>`.
- Use `/investigar-bug` para organizar as hipóteses.

## Comunicar
- Dono do projeto: `<contato>`.
- Se dados pessoais podem ter sido acessados: avaliar com apoio jurídico a comunicação à **ANPD** e aos titulares, conforme a LGPD e o regulamento de incidentes vigente.
- Clientes afetados: mensagem clara, sem minimizar, dizendo o que aconteceu, o que foi feito e o que eles devem fazer.

## Depois
- Postmortem sem culpados em `docs/reviews/<data>-incidente-<slug>.md`: linha do tempo, causa raiz, o que funcionou, o que falhou.
- Ações preventivas viram tarefas com dono e prazo.
