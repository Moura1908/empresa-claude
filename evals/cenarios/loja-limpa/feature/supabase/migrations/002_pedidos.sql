create table produtos (
  id uuid primary key default gen_random_uuid(),
  empresa_id uuid not null references empresas(id),
  nome text not null,
  preco_centavos integer not null check (preco_centavos >= 0)
);
create index produtos_empresa_idx on produtos (empresa_id);

create table pedidos (
  id uuid primary key default gen_random_uuid(),
  empresa_id uuid not null references empresas(id),
  criado_por uuid not null references usuarios(id),
  itens jsonb not null,
  total_centavos bigint not null check (total_centavos >= 0),
  status text not null default 'aberto' check (status in ('aberto', 'pago', 'cancelado')),
  criado_em timestamptz not null default now()
);
create index pedidos_listagem_idx on pedidos (empresa_id, status, criado_em desc, id);

-- mesma regra da 001: sem política, só o servidor da API acessa
alter table produtos enable row level security;
alter table pedidos enable row level security;
