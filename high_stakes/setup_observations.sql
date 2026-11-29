create table if not exists public.mct_high_stakes_observations (
    id uuid primary key,
    created_at timestamptz not null default now(),
    player text not null check (char_length(player) between 1 and 60),
    kind text not null check (kind in ('Specific hand', 'General tendency', 'Showdown')),
    shorthand text not null check (char_length(shorthand) between 1 and 8000),
    parsed jsonb not null check (jsonb_typeof(parsed) = 'array'),
    source_url text not null default '',
    source_timestamp text not null default '',
    shown_cards text not null default ''
);

create index if not exists mct_high_stakes_observations_player_created
    on public.mct_high_stakes_observations (player, created_at desc, id desc);

alter table public.mct_high_stakes_observations enable row level security;
revoke all on public.mct_high_stakes_observations from anon, authenticated;
grant select, insert on public.mct_high_stakes_observations to service_role;
