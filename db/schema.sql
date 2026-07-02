create extension if not exists pgcrypto;

create table if not exists conversations (
  id uuid primary key default gen_random_uuid(),
  thread_id text unique not null,
  title text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists messages (
  id bigserial primary key,
  conversation_id uuid not null references conversations(id) on delete cascade,
  role text not null,
  content text not null,
  created_at timestamptz not null default now()
);

create table if not exists services (
  id text primary key,
  name text not null,
  owner text,
  tier text
);

create table if not exists incidents (
  id text primary key,
  service_id text references services(id),
  title text not null,
  severity text not null,
  status text not null,
  summary text not null,
  started_at timestamptz not null
);

create table if not exists deployments (
  id text primary key,
  service_id text references services(id),
  version text not null,
  environment text not null,
  status text not null,
  summary text not null,
  deployed_at timestamptz not null
);

create table if not exists tickets (
  id text primary key,
  service_id text references services(id),
  customer text,
  priority text,
  status text not null,
  title text not null,
  body text not null,
  created_at timestamptz not null
);

create table if not exists knowledge_docs (
  id text primary key,
  service_id text references services(id),
  doc_type text not null,
  title text not null,
  body text not null,
  tags text[] not null default '{}',
  updated_at timestamptz not null
);

create index if not exists messages_conversation_created_idx
  on messages (conversation_id, created_at);

create index if not exists incidents_service_started_idx
  on incidents (service_id, started_at desc);

create index if not exists deployments_service_deployed_idx
  on deployments (service_id, deployed_at desc);

create index if not exists tickets_service_created_idx
  on tickets (service_id, created_at desc);

create index if not exists tickets_search_idx
  on tickets using gin (
    to_tsvector('english', coalesce(title, '') || ' ' || coalesce(body, ''))
  );

create index if not exists incidents_search_idx
  on incidents using gin (
    to_tsvector('english', coalesce(title, '') || ' ' || coalesce(summary, ''))
  );

create index if not exists knowledge_docs_search_idx
  on knowledge_docs using gin (
    to_tsvector('english', coalesce(title, '') || ' ' || coalesce(body, ''))
  );
