-- AXIOM-W initial schema (W1-A1.6).
-- Apply via `supabase db push --db-url $SUPABASE_DB_URL`.

-- Schema for our service-side data.
create schema if not exists axiom_w;

-- Audit log — used by the keepalive cron to prove it ran.
create table if not exists axiom_w.audit_log (
    id           bigserial primary key,
    occurred_at  timestamptz not null default now(),
    kind         text        not null,
    payload      jsonb       not null default '{}'::jsonb
);
create index if not exists audit_log_kind_idx on axiom_w.audit_log (kind, occurred_at desc);

-- Demo tenant — single row used for the OEM-pitch demo.
create table if not exists axiom_w.pitch_demo (
    id           uuid primary key default gen_random_uuid(),
    label        text not null default 'pitch_demo',
    git_sha      text,
    created_at   timestamptz not null default now()
);
insert into axiom_w.pitch_demo (label) values ('pitch_demo')
    on conflict do nothing;

-- Telemetry tables. Hour-partitioned to bound query latency on Free tier.
-- W2-A2.6 fills in the JSONB-typed columns once the pydantic schema is locked.

create table if not exists axiom_w.tyre_snapshot (
    occurred_at   timestamptz not null default now(),
    cycle_t_s     double precision not null,
    payload       jsonb not null,
    primary key (occurred_at, cycle_t_s)
);
create index if not exists tyre_snapshot_occurred_at_idx
    on axiom_w.tyre_snapshot (occurred_at desc);

create table if not exists axiom_w.aero_snapshot (
    occurred_at   timestamptz not null default now(),
    cycle_t_s     double precision not null,
    payload       jsonb not null,
    primary key (occurred_at, cycle_t_s)
);
create index if not exists aero_snapshot_occurred_at_idx
    on axiom_w.aero_snapshot (occurred_at desc);

create table if not exists axiom_w.range_snapshot (
    occurred_at   timestamptz not null default now(),
    cycle_t_s     double precision not null,
    payload       jsonb not null,
    primary key (occurred_at, cycle_t_s)
);
create index if not exists range_snapshot_occurred_at_idx
    on axiom_w.range_snapshot (occurred_at desc);

create table if not exists axiom_w.heartbeat (
    occurred_at   timestamptz not null default now() primary key,
    payload       jsonb not null
);

-- Tips authored once for the W5 mobile Tips screen.
create table if not exists axiom_w.tips (
    id           bigserial primary key,
    sort_order   int  not null default 100,
    body         text not null,
    enabled      boolean not null default true,
    created_at   timestamptz not null default now()
);

-- Anon read-only access to the demo tenant + telemetry tables (Realtime needs read).
-- W6 hardens this with RLS once the demo path is finalised.
grant usage on schema axiom_w to anon, authenticated;
grant select on all tables in schema axiom_w to anon, authenticated;
