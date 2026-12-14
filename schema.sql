-- Rode no Supabase: SQL Editor > New query
create table if not exists public.aportes (
  id            text primary key,              -- tg-<chat_id>-<message_id>
  date          date        not null,
  person        text        not null,
  amount        numeric(12,2) not null check (amount > 0),
  description   text,
  source        text        not null default 'bot',
  status        text        not null default 'ativo' check (status in ('ativo', 'cancelado')),
  tg_chat_id    bigint,
  tg_message_id bigint,
  created_at    timestamptz not null default now()
);

create index if not exists aportes_ativos_idx
  on public.aportes (status, date desc, created_at desc);

-- RLS ligado e sem policies: ninguém acessa pela chave pública,
-- só o bot com a chave secreta (que ignora RLS).
alter table public.aportes enable row level security;

-- Se a tabela já existia, basta:
-- alter table public.aportes add column if not exists tg_chat_id bigint;
