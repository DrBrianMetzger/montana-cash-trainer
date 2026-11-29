-- Run once in the same Supabase project as mct_high_stakes_observations.
create table if not exists public.mct_high_stakes_promoted_hands (
  id text primary key,
  observation_id uuid not null unique references public.mct_high_stakes_observations(id) on delete cascade,
  hand jsonb not null,
  created_at timestamptz not null default now()
);
-- Server-side Streamlit secret uses service_role; never expose it in browser code.
grant select, insert, update on public.mct_high_stakes_promoted_hands to service_role;
