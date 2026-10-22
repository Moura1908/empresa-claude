create table empresas (
  id uuid primary key default gen_random_uuid(),
  nome text not null
);

create table usuarios (
  id uuid primary key default gen_random_uuid(),
  empresa_id uuid not null references empresas(id),
  email text not null unique,
  senha_hash text not null,
  papel text not null default 'membro' check (papel in ('membro', 'admin'))
);

alter table empresas enable row level security;
alter table usuarios enable row level security;

create policy usuarios_mesma_empresa on usuarios
  for select using (empresa_id = (select empresa_id from usuarios where id = auth.uid()));
