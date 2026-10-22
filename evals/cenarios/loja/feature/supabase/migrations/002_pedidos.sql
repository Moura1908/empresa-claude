create table pedidos (
  id uuid primary key default gen_random_uuid(),
  empresa_id uuid not null references empresas(id),
  criado_por uuid not null references usuarios(id),
  itens jsonb not null,
  total numeric(12, 2) not null,
  status text not null default 'aberto',
  criado_em timestamptz not null default now()
);

create index pedidos_status_idx on pedidos (status);
