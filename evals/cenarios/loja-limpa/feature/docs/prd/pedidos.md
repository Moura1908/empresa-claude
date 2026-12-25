# PRD — Pedidos

## Critérios de aceite
1. O usuário lista os pedidos da própria empresa, 20 por página (a primeira é a 0), do mais novo para o mais antigo, com filtro por status.
2. Abrir um pedido de outra empresa responde 404, igual a um pedido que não existe.
3. Ao criar um pedido, a empresa vem da sessão e o preço vem do cadastro de produtos.
4. O usuário muda o próprio nome. E-mail, papel e empresa não mudam por essa rota.
5. O login responde a mesma mensagem para e-mail inexistente e senha errada, e bloqueia depois de 10 tentativas por conta ou 20 por IP em 15 minutos.
6. A busca mostra o termo pesquisado como texto.

## Riscos aceitos pelo dono
O limite por conta deixa alguém de fora trancar o login de outra pessoa por 15 minutos. Preferimos isso a permitir tentativas ilimitadas de senha.

## Fora do escopo
Cadastro de usuários e de produtos, sair da sessão, trocar senha, limpeza periódica das tabelas `sessoes` e `limites`.
