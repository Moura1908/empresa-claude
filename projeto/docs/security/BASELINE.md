# Padrão de segurança da empresa (BASELINE)

> Este arquivo é mantido pelo pacote da empresa e é **atualizado pelo instalador**. Regras específicas deste projeto vão em `docs/security/geral.md` e nos threat models, não aqui.

Todo código da empresa segue este padrão. Cada controle tem um ID (ex.: `AZ-02`) para ser citado em threat models, revisões e testes. A coluna **"Por quê"** está em linguagem simples, porque o dono do projeto está aprendendo segurança: quem revisa deve sempre explicar o risco nesses termos.

**Como os cargos usam este arquivo**
- `security-architect`: diz, no threat model, quais controles se aplicam à feature e acrescenta os requisitos específicos (SEC-NN).
- Devs: implementam os controles das seções que a tarefa toca.
- `appsec-reviewer`: verifica cada controle aplicável e cita o ID no achado.
- `qa-engineer`: escreve os testes negativos (o que **não** pode acontecer).

**Verdade incômoda:** nenhum sistema é impossível de invadir. O objetivo é que atacar o seu sistema seja difícil, caro e barulhento, e que, se algo acontecer, o estrago seja pequeno, detectável e recuperável.

---

## 1. Autenticação e sessão (AUT)

| ID | Regra | Por quê |
|---|---|---|
| AUT-01 | Use um provedor de autenticação consolidado (Supabase Auth, Auth.js, Clerk, Firebase Auth…). Nunca implemente hash de senha, sessão ou fluxo de login do zero. | Login caseiro é onde mais aparecem falhas graves. Esses provedores já resolveram dezenas de casos que ninguém lembra sozinho. |
| AUT-02 | Senha com no mínimo 12 caracteres e verificação contra senhas vazadas quando o provedor oferecer. Se for inevitável guardar senha, use argon2id ou bcrypt. | Senhas curtas ou já vazadas são adivinhadas em minutos por robôs. |
| AUT-03 | Rate limit e bloqueio progressivo em login, cadastro, reset de senha e envio de código. | Sem limite, um robô testa milhares de senhas por minuto. |
| AUT-04 | Mensagens genéricas no login e no reset ("e-mail ou senha inválidos"). | Dizer "este e-mail não existe" entrega ao atacante a lista de quem é seu cliente. |
| AUT-05 | Sessão em cookie `HttpOnly`, `Secure`, `SameSite=Lax` (ou `Strict`), com expiração. Logout e troca de senha invalidam as sessões. | `HttpOnly` impede que um script malicioso na página roube o login do usuário. |
| AUT-06 | Tokens (JWT) são sempre verificados no servidor (assinatura, algoritmo e validade). Nunca decida nada com base em um token só decodificado. | Qualquer pessoa consegue montar um JWT falso; só a verificação da assinatura prova que ele é verdadeiro. |
| AUT-07 | MFA disponível para todos e obrigatório para contas administrativas. | Se a senha do admin vazar, o segundo fator ainda segura a porta. |
| AUT-08 | Link de reset de senha é aleatório, de uso único e expira em até 1 hora. | Um link de reset eterno é uma chave reserva da conta jogada na internet. |
| AUT-09 | Confirmação de e-mail antes de ações sensíveis. | Evita contas falsas em massa e uso do e-mail de outra pessoa. |

## 2. Autorização e isolamento (AZ) — onde SaaS mais vaza

| ID | Regra | Por quê |
|---|---|---|
| AZ-01 | **Negar por padrão.** Toda rota, server action, função e consulta verifica permissão no servidor. | Esquecer uma rota sem verificação é o vazamento mais comum de todos. |
| AZ-02 | **Autorização por objeto (anti-IDOR):** além de "está logado?", verifique "este registro pertence a este usuário/empresa?". | Se trocar `/pedidos/41` por `/pedidos/42` na URL mostra o pedido de outra pessoa, o sistema inteiro está exposto. |
| AZ-03 | O tenant/empresa do usuário vem **sempre da sessão**, nunca do corpo da requisição, da URL ou do front-end. | O atacante controla tudo que vem do navegador, inclusive o `tenant_id`. |
| AZ-04 | Papéis e permissões ficam no servidor (tabela ou metadados que só o servidor altera). Nunca em `localStorage`, nunca em campo que o próprio usuário consegue editar. | Se o usuário pode editar o próprio papel, ele vira admin. |
| AZ-05 | O banco tem uma segunda barreira (RLS ou políticas equivalentes), mesmo que a aplicação já verifique. | Se um dia alguém esquecer uma verificação no código, o banco ainda recusa. |
| AZ-06 | **Anti mass assignment:** aceite só os campos permitidos em cada operação (lista branca). | Sem isso, basta o atacante mandar `"role": "admin"` junto com a atualização do próprio perfil. |
| AZ-07 | Funções administrativas em rotas separadas, com MFA e registro de auditoria de cada ação. | Ações de admin são o prêmio maior para um invasor; precisam deixar rastro. |

## 3. Entrada e saída (ES)

| ID | Regra | Por quê |
|---|---|---|
| ES-01 | Validação com schema no servidor (ex.: zod, valibot, pydantic): tipo, tamanho, formato e rejeição de campos desconhecidos. | A validação do front-end é burlada em segundos; só a do servidor protege. |
| ES-02 | SQL só com consulta parametrizada ou ORM. **Concatenar texto em SQL é proibido.** | É a injeção de SQL: com uma aspa no lugar certo, o atacante lê o banco inteiro. |
| ES-03 | Entrada do usuário nunca vai para shell, `eval`, templates do servidor ou nomes de arquivo sem tratamento. | Permite executar comandos no seu servidor. |
| ES-04 | Saída sempre escapada. HTML vindo de usuário (`dangerouslySetInnerHTML`, `v-html`, `innerHTML`) só depois de sanitizar (ex.: DOMPurify). | É o XSS: um comentário com script roda no navegador de quem lê e rouba a sessão. |
| ES-05 | Upload: valide tipo pelo conteúdo (não pela extensão), tamanho máximo, renomeie o arquivo, guarde em bucket privado e entregue por URL assinada com expiração. Nunca sirva SVG ou HTML enviado por usuário como página. | Upload mal feito vira hospedagem de vírus ou porta para XSS. |
| ES-06 | Se o servidor busca uma URL informada pelo usuário: lista de domínios permitidos e bloqueio de IPs internos. | É o SSRF: o atacante usa o seu servidor para acessar a rede interna ou as credenciais da nuvem. |
| ES-07 | Redirecionamentos só para destinos da lista permitida. | Evita usar o seu domínio confiável para mandar a vítima a um site falso. |
| ES-08 | A API devolve só os campos necessários (DTO). Nunca o registro do banco inteiro. | É comum a resposta incluir hash de senha, e-mail de outros ou campos internos "escondidos" que o front só não mostra. |

## 4. Segredos (SEG)

| ID | Regra | Por quê |
|---|---|---|
| SEG-01 | Segredo nunca entra em código, repositório, log, teste ou documentação. `.env` real fica no `.gitignore`. | Robôs varrem o GitHub e usam chaves vazadas em minutos. |
| SEG-02 | Variáveis com prefixo público (`NEXT_PUBLIC_`, `VITE_`, `EXPO_PUBLIC_`, `PUBLIC_`) são **públicas**: vão para o navegador de qualquer pessoa. Nunca coloque segredo nelas. | Tudo que vai para o front-end pode ser lido por qualquer visitante. |
| SEG-03 | Chaves com poder total (ex.: `service_role` do Supabase, `sk_live_` do Stripe, chaves de IA) só existem no servidor. | Com uma dessas, o atacante ignora todas as suas regras de acesso. |
| SEG-04 | Uma chave por ambiente (dev, staging, produção) e com o menor privilégio possível. | Se a chave de dev vazar, produção continua segura. |
| SEG-05 | Scanner de segredos no editor (hook), no commit e no CI, incluindo o histórico do git. | Apagar a chave do código não apaga do histórico. |
| SEG-06 | **Chave vazou = chave revogada e trocada imediatamente.** Ver "Vazou um segredo" no fim deste arquivo. | Remover do código não desfaz o vazamento; só a rotação desfaz. |

## 5. Dados e privacidade (DAD)

| ID | Regra | Por quê |
|---|---|---|
| DAD-01 | Colete o mínimo de dados pessoais. Cada campo pessoal precisa de motivo escrito no PRD. | Dado que você não guarda não vaza. A LGPD também exige essa minimização. |
| DAD-02 | HTTPS em tudo, com HSTS. | Sem HTTPS, qualquer um no mesmo Wi-Fi lê senhas e dados. |
| DAD-03 | Criptografia em repouso pelo provedor e, para campos muito sensíveis (documentos, tokens de terceiros, dados de saúde), criptografia na aplicação. | Se o backup ou o banco vazar, o campo continua ilegível. |
| DAD-04 | Nunca registre em log: senha, token, chave, documento, cartão, dados de saúde ou o corpo inteiro de requisições. | Logs costumam ser menos protegidos que o banco e vazam com frequência. |
| DAD-05 | Cartão de crédito nunca passa pelo seu servidor: use o checkout ou os campos hospedados do gateway (Stripe, Mercado Pago, Pagar.me…). | Guardar ou trafegar cartão exige certificação PCI e multiplica o risco. |
| DAD-06 | Política de retenção e exclusão: o usuário consegue apagar a conta e os dados (direito previsto na LGPD). | Obrigação legal e menos dado acumulado para vazar. |
| DAD-07 | Backups automáticos, criptografados, com **restauração testada**. | Backup que nunca foi restaurado é só esperança. Também é a defesa contra ransomware e contra um `DELETE` errado. |
| DAD-08 | Ambientes de desenvolvimento e staging sem dados reais de clientes. | Ambiente de teste é sempre menos protegido. |

## 6. API e abuso (API)

| ID | Regra | Por quê |
|---|---|---|
| API-01 | Rate limit por IP e por usuário em todas as rotas, mais rígido em autenticação, envio de e-mail/SMS e chamadas de IA. | Impede força bruta, raspagem de dados e contas de custo explodindo. |
| API-02 | Tamanho máximo de payload e paginação com limite máximo. | Um pedido de "todos os registros" ou de um arquivo de 2 GB derruba o servidor. |
| API-03 | CORS restrito à lista de origens do produto. Nunca `*` com credenciais. | Senão, qualquer site pode chamar sua API em nome do usuário logado. |
| API-04 | Proteção contra CSRF em ações de escrita que usam cookie de sessão (`SameSite` e token quando necessário). | Impede que outro site faça o navegador do usuário executar ações na conta dele. |
| API-05 | Webhooks: verificar a assinatura, rejeitar eventos antigos (timestamp) e processar de forma idempotente. | Sem assinatura, qualquer pessoa pode "confirmar" um pagamento que nunca aconteceu. |
| API-06 | Erros para o cliente são genéricos e trazem `request_id`. Stack trace e detalhes ficam só no log. | Mensagens de erro detalhadas são um mapa do sistema para o atacante. |
| API-07 | Limites de uso e alerta de gasto para serviços pagos (IA, SMS, e-mail) por usuário e no total. | Um abuso pode gerar uma conta de milhares de reais em uma noite. |
| API-08 | Captcha invisível (ex.: Cloudflare Turnstile) em formulários públicos: cadastro, contato, recuperação de senha. | Barra robôs sem incomodar humanos. |

## 7. Front-end e navegador (WEB)

| ID | Regra | Por quê |
|---|---|---|
| WEB-01 | Cabeçalhos de segurança: `Content-Security-Policy` restritiva, `Strict-Transport-Security`, `X-Content-Type-Options: nosniff`, `frame-ancestors 'none'` (ou `X-Frame-Options: DENY`), `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`. | São proteções que o navegador aplica de graça contra XSS, clickjacking e vazamento de dados. |
| WEB-02 | Prefira cookie `HttpOnly` a guardar token em `localStorage`. | Qualquer script na página lê o `localStorage`. |
| WEB-03 | Mínimo de scripts de terceiros. Os de CDN com versão fixa e `integrity` (SRI). | Cada script de terceiro tem acesso total à sua página. |
| WEB-04 | O front-end só **esconde**; quem **garante** é o servidor. Botão escondido não é permissão. | O atacante chama a API direto, sem usar a sua tela. |

## 8. Dependências e cadeia de suprimentos (DEP)

| ID | Regra | Por quê |
|---|---|---|
| DEP-01 | Lockfile versionado e instalação reprodutível (`npm ci`, `pnpm install --frozen-lockfile`, `uv sync --locked`…). | Garante que produção roda exatamente o que foi testado. |
| DEP-02 | Auditoria de dependências no CI, bloqueando vulnerabilidades altas e críticas. | A maioria dos ataques usa falhas já conhecidas em libs desatualizadas. |
| DEP-03 | Atualizações automáticas de segurança (Dependabot ou Renovate). | Ninguém lembra de atualizar na mão. |
| DEP-04 | **Antes de adicionar qualquer lib:** confirme que o nome está certo, que ela existe há tempo, é mantida e é usada. Desconfie de pacotes sugeridos por IA. | IAs às vezes inventam nomes de pacotes, e atacantes registram esses nomes com código malicioso. |
| DEP-05 | GitHub Actions e imagens Docker com versão fixa (tag de versão ou SHA), nunca `latest`. | Evita que uma atualização maliciosa entre no seu pipeline sem você saber. |

## 9. Infraestrutura e borda (INF)

| ID | Regra | Por quê |
|---|---|---|
| INF-01 | Domínio da aplicação atrás de proxy com proteção contra DDoS e WAF (ex.: Cloudflare). | Absorve ataques de volume e bloqueia padrões de ataque conhecidos antes de chegarem ao seu servidor. |
| INF-02 | A origem (seu servidor) não aceita tráfego direto quando a hospedagem permitir: só do proxy ou por túnel. | Se o IP real for descoberto, o atacante contorna a proteção da borda. |
| INF-03 | MFA em todos os painéis: GitHub, hospedagem, banco, Cloudflare, domínio, e-mail do domínio, gateway de pagamento. | A conta do dono é o caminho mais curto para invadir tudo. |
| INF-04 | Banco sem acesso público além do necessário, com senha forte e conexão por SSL. | Banco aberto na internet é encontrado por varredura automática. |
| INF-05 | Ambientes separados (dev, staging, produção), com chaves e bancos separados. | Um erro em teste não pode afetar cliente real. |
| INF-06 | Containers rodando como usuário não-root, com imagem mínima. | Se alguém invadir a aplicação, encontra pouca coisa para usar. |

## 10. Logs, detecção e resposta (LOG)

| ID | Regra | Por quê |
|---|---|---|
| LOG-01 | Registrar eventos de segurança: login (sucesso e falha), troca de senha e e-mail, mudança de permissão, acesso negado (403), ações de admin, exportação de dados. | Sem esse rastro, você não sabe se foi invadido, nem desde quando. |
| LOG-02 | Logs com retenção definida, sem dados sensíveis (DAD-04) e com acesso restrito. | O log não pode virar ele próprio um vazamento. |
| LOG-03 | Alertas para: pico de 401/403, pico de cadastros, pico de 5xx, gasto fora do normal. | Um ataque quase sempre aparece primeiro como um número estranho. |
| LOG-04 | Runbook de incidente de segurança em `docs/runbooks/incidente-seguranca.md`, criado no `/kickoff`. | Na hora do susto ninguém pensa direito; o passo a passo precisa estar escrito antes. |

## 11. Processo (PRO)

| ID | Regra | Por quê |
|---|---|---|
| PRO-01 | Toda feature tem threat model antes do código. | É muito mais barato corrigir no desenho do que em produção. |
| PRO-02 | Toda mudança passa pelo `appsec-reviewer`, inclusive no `/feature --enxuto` quando toca autenticação, dados, API, upload, pagamento ou infraestrutura. | Mudanças "pequenas" causam vazamentos grandes. |
| PRO-03 | Testes negativos de autorização são obrigatórios: usuário de outro tenant, usuário sem papel e anônimo **precisam receber recusa**. | Testar só o caminho feliz prova que funciona, não que é seguro. |
| PRO-04 | `/auditoria-seguranca` no projeto inteiro antes de lançar, depois de mudanças grandes e a cada 3 meses. | Revisar só o diff não pega problemas antigos nem a soma de mudanças. |
| PRO-05 | Antes de operar com dinheiro ou dados sensíveis em escala, contrate um pentest feito por humanos. | Agentes de IA, inclusive estes, não substituem um especialista atacando de verdade. |

---

## Checklists por tecnologia

### Supabase
- [ ] **RLS ativado em TODAS as tabelas expostas pela API** (schema `public` e qualquer outro exposto). A chave `anon`/publishable é pública por design: sem RLS, qualquer pessoa lê e altera a tabela inteira pela API.
- [ ] Políticas separadas para `select`, `insert`, `update` e `delete`, usando `auth.uid()`. `insert` e `update` sempre com `with check`.
- [ ] Nenhuma política `using (true)` em tabela com dados de usuário, a menos que os dados sejam realmente públicos e isso esteja escrito no threat model.
- [ ] Chave `service_role`/secret **nunca** no front-end, em app mobile ou em variável pública. Operações privilegiadas vão para Edge Functions ou para o back-end.
- [ ] **Não use `user_metadata` para autorização**: o próprio usuário consegue editá-lo. Use `app_metadata` ou uma tabela de papéis.
- [ ] Funções `security definer`: `set search_path = ''`, nomes de tabela qualificados e `revoke execute ... from public, anon` quando não forem para o cliente.
- [ ] Views que expõem tabelas com RLS usam `security_invoker = true`.
- [ ] Buckets do Storage privados por padrão, com políticas por usuário/tenant.
- [ ] Auth: confirmação de e-mail ligada, proteção contra senha vazada (se o plano permitir), rate limits revisados, URLs de redirecionamento restritas ao seu domínio.
- [ ] Rodar o **Security Advisor** do Supabase e zerar os alertas de segurança.

### Next.js e frameworks com servidor (SSR)
- [ ] Server Actions e Route Handlers são endpoints públicos: cada um valida a entrada (ES-01) e autoriza (AZ-01, AZ-02) dentro dele.
- [ ] O middleware não é a única barreira de autenticação; a verificação se repete na camada de dados.
- [ ] Nada de segredo em variável `NEXT_PUBLIC_*`.
- [ ] Cabeçalhos de segurança (WEB-01) configurados no `next.config` ou na hospedagem.
- [ ] Dados passados de Server Components para Client Components não carregam campos sensíveis.

### Cloudflare (borda)
> Os recursos variam por plano e mudam com o tempo; o `devops-engineer` confere na documentação atual antes de configurar.
- [ ] DNS da aplicação com **proxy ativado** (nuvem laranja).
- [ ] SSL/TLS no modo **Full (strict)**, com certificado válido na origem.
- [ ] "Always Use HTTPS" ligado. **HSTS só depois** que o HTTPS estiver estável em todos os subdomínios, porque é difícil de desfazer.
- [ ] Regras gerenciadas do WAF ativas (as disponíveis no plano).
- [ ] Regras de rate limiting para login, cadastro, reset de senha e rotas caras.
- [ ] Proteção contra bots e Turnstile nos formulários públicos.
- [ ] Origem protegida: só aceita IPs da Cloudflare ou usa Cloudflare Tunnel. Em plataformas gerenciadas (Vercel, Netlify), confira a recomendação oficial; colocar outro proxy na frente pode conflitar com o que elas já fazem.
- [ ] Conta da Cloudflare com MFA.

**Lembrete:** a Cloudflare protege a porta da frente contra multidões e ataques conhecidos. Ela **não** corrige RLS faltando, IDOR, segredo no front-end ou falha de lógica. Essas só se resolvem no código.

---

## Ferramentas que a empresa usa
| Ferramenta | Para quê | Onde roda |
|---|---|---|
| `escanear_segredos.py` (hook da empresa) | Bloqueia chave no código ao editar e no `git commit` | Claude Code |
| [gitleaks](https://github.com/gitleaks/gitleaks) | Segredos no código e no **histórico** do git | Local e CI |
| [Semgrep](https://semgrep.dev) | Análise estática (injeção, XSS, más práticas) | Local e CI |
| `npm audit` / `pnpm audit` / `pip-audit` / [osv-scanner](https://github.com/google/osv-scanner) | Dependências vulneráveis | Local e CI |
| Dependabot ou Renovate | Atualizações de segurança automáticas | GitHub |
| Supabase Security Advisor | RLS, funções e configurações inseguras | Painel/MCP do Supabase |

Modelo de pipeline: `docs/security/templates/ci-seguranca.yml` (o `devops-engineer` adapta ao projeto).

---

## Vazou um segredo: o que fazer, na ordem
1. **Revogue e gere uma chave nova no painel do serviço, agora.** Não espere entender o que aconteceu.
2. Atualize a chave nova nos ambientes (hospedagem, CI) e faça o deploy.
3. Remova o segredo do código. Se ele foi para o histórico do git de um repositório remoto, considere-o público para sempre, mesmo depois de reescrever o histórico.
4. Verifique nos logs do serviço se a chave foi usada por terceiros e o que foi acessado.
5. Se dados pessoais podem ter sido acessados, avalie com apoio jurídico a comunicação à ANPD e aos titulares exigida pela LGPD.
6. Escreva o postmortem (`/investigar-bug` ajuda) e corrija a causa: por que o segredo chegou ali?
