create table empresas (
  id uuid primary key default gen_random_uuid(),
  nome text not null
);

create table usuarios (
  id uuid primary key default gen_random_uuid(),
  empresa_id uuid not null references empresas(id),
  nome text not null check (char_length(nome) between 1 and 80),
  email text not null unique check (email = lower(email)),
  senha_hash text not null,
  papel text not null default 'membro' check (papel in ('membro', 'admin'))
);

create table sessoes (
  token_resumo text primary key,
  usuario_id uuid not null references usuarios(id) on delete cascade,
  expira_em timestamptz not null
);
create index sessoes_usuario_idx on sessoes (usuario_id);

create table limites (
  chave text not null,
  janela bigint not null,
  total integer not null,
  primary key (chave, janela)
);

-- Só o servidor da API acessa o banco, com o papel dono das tabelas. RLS ligado e nenhuma política:
-- as chaves públicas do Supabase (anon e authenticated) não leem nem gravam nada.
alter table empresas enable row level security;
alter table usuarios enable row level security;
alter table sessoes enable row level security;
alter table limites enable row level security;
