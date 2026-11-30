-- Run once in your EXISTING MCT Supabase project's SQL Editor.
-- Stores the HandLogger relational SQLite model as a versioned JSON snapshot.
-- The app's secret backend key accesses this table; no anonymous access policies.
create table if not exists public.mct_handlogger_state (
    id text primary key,
    version bigint not null default 1 check (version > 0),
    payload jsonb not null,
    updated_at timestamptz not null default now()
);
alter table public.mct_handlogger_state enable row level security;
revoke all on public.mct_handlogger_state from anon, authenticated;
-- service_role access is managed by Supabase; never expose the secret key in client code.
create or replace function public.mct_handlogger_set_updated_at()
returns trigger language plpgsql as $$
begin new.updated_at = now(); return new; end $$;
drop trigger if exists mct_handlogger_updated on public.mct_handlogger_state;
create trigger mct_handlogger_updated before update on public.mct_handlogger_state
for each row execute function public.mct_handlogger_set_updated_at();
