-- Project Thoth — Supabase Database Setup
-- Run this entire file once in Supabase SQL Editor.

-- Step 1: Enable pgvector extension
create extension if not exists vector;

-- Step 2: Create tables

create table smes (
  sme_id        uuid        primary key default gen_random_uuid(),
  name          text        not null,
  specialization text       not null,
  sub_areas     text[]      not null default '{}',
  contact_email text        not null,
  created_at    timestamptz not null default now()
);

create table interviews (
  interview_id uuid        primary key default gen_random_uuid(),
  sme_id       uuid        not null references smes(sme_id) on delete cascade,
  topic        text        not null,
  status       text        not null default 'in_progress',
  created_at   timestamptz not null default now()
);

create table interview_turns (
  turn_id         uuid        primary key default gen_random_uuid(),
  interview_id    uuid        not null references interviews(interview_id) on delete cascade,
  turn_number     int         not null,
  sme_response    text        not null,
  agent_follow_up text,
  timestamp       timestamptz not null default now(),
  created_at      timestamptz not null default now()
);

create table knowledge_entries (
  entry_id          uuid        primary key default gen_random_uuid(),
  sme_id            uuid        references smes(sme_id) on delete set null,
  topic             text        not null,
  content           text        not null,
  status            text        not null default 'draft',
  source_interviews text[]      not null default '{}',
  embedding         vector(1536),
  created_at        timestamptz not null default now(),
  updated_at        timestamptz
);

create table query_sessions (
  session_id text        primary key,
  history    jsonb       not null default '[]',
  created_at timestamptz not null default now()
);

create table query_logs (
  log_id            uuid        primary key default gen_random_uuid(),
  session_id        text        not null,
  question          text        not null,
  answer            text        not null,
  grounded          boolean     not null default false,
  prompt_tokens     int         not null default 0,
  completion_tokens int         not null default 0,
  total_tokens      int         not null default 0,
  model             text        not null,
  created_at        timestamptz not null default now()
);

create table if not exists materials (
  material_id uuid        primary key default gen_random_uuid(),
  sme_id      uuid        not null references smes(sme_id) on delete cascade,
  filename    text        not null,
  content     text        not null,
  status      text        not null default 'processed',
  created_at  timestamptz not null default now()
);

-- Step 3: Disable RLS (backend service, not user-facing auth)
alter table smes              disable row level security;
alter table interviews        disable row level security;
alter table interview_turns   disable row level security;
alter table knowledge_entries disable row level security;
alter table query_sessions    disable row level security;
alter table query_logs        disable row level security;
alter table materials         disable row level security;

-- Step 4: pgvector semantic search function
create or replace function public.match_approved_knowledge(
  query_embedding vector(1536),
  match_count     int   default 3,
  max_distance    float default 0.4
)
returns table (
  entry_id text,
  sme_id   text,
  topic    text,
  content  text,
  distance double precision
)
language sql stable
as $$
  select
    ke.entry_id::text,
    ke.sme_id::text,
    ke.topic,
    ke.content,
    (ke.embedding <=> query_embedding)::double precision as distance
  from knowledge_entries ke
  where ke.status = 'approved'
    and ke.embedding is not null
    and (ke.embedding <=> query_embedding) <= max_distance
  order by ke.embedding <=> query_embedding
  limit match_count;
$$;
