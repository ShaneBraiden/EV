# ADR-0003 — Supabase Free over self-hosted Postgres

| | |
|---|---|
| Status | Accepted |
| Date | 2026-05-06 |
| Decider | Both interns + mentor (W1) |

## Context

The platform needs a Postgres-compatible store + a real-time push channel for telemetry → React/Compose. The choice is between:

- **A. Supabase Free** — managed Postgres + Realtime over WebSocket + Auth + Edge Functions.
- **B. Self-hosted Postgres + a manual WebSocket broadcaster** in FastAPI.
- **C. Firebase / Firestore.**
- **D. Realtime DB or AWS DynamoDB Streams.**

## Decision

**A — Supabase Free.**

## Rationale

1. **Realtime is solved for us.** Supabase's Postgres logical-replication-to-WebSocket bridge is production-grade. Building this in FastAPI from scratch for a 2-month internship is time we don't have.
2. **Generous free tier.** 500 MB database, 5 GB egress, 50K MAU, 2 projects. The pitch demo footprint is < 20 MB; egress is dominated by the dashboard subscribers (≤ 10 of them).
3. **Postgres semantics.** Real Postgres, not a NoSQL toy. We can use partitioning, foreign keys, RLS — and a future production deployment can run Supabase self-hosted (open-source) or migrate to RDS/Aurora without rewriting the schema.
4. **First-class TypeScript and Python clients.** `@supabase/supabase-js` for React, `supabase-py` for FastAPI, `supabase-kt` for Compose — all maintained, all tested.
5. **Migration tooling.** `supabase db push` is well-trodden; CI integration is one workflow file.

## Consequences

- **Negative.** Free tier auto-pauses after 7 days of inactivity. Mitigated by [`.github/workflows/keepalive-supabase.yml`](../../.github/workflows/keepalive-supabase.yml) running every 6 days and by upgrading to Pro ($25/mo) for the pitch month if needed.
- **Negative.** Vendor lock-in — but the schema is standard Postgres and Realtime is a thin abstraction over logical replication, so migration cost is bounded.
- **Negative.** Free-tier shared CPU — for our workload (10 inserts/s) this is fine.
- **Positive.** Auth, Storage, and Edge Functions are all sitting there if a future feature needs them.

## Alternatives considered

- **B (self-host Postgres + custom WebSocket).** Rejected — too much engineering for the realtime layer; budget should go to subsystem ML and MPC.
- **C (Firebase).** Rejected — NoSQL, doesn't compose with our analytical SQL queries; vendor lock-in to Google.
- **D (DynamoDB Streams + AWS).** Rejected — multi-service AWS setup is a 1–2 week sink for a 2-CSE-intern team.

## Reversal cost

Migrating off Supabase to self-hosted Postgres is straightforward — `pg_dump` + restore, plus rewriting the React `useChannel.ts` hook and Compose `SupabaseClient.kt` to point at a different broker. Reversal cost: ~12 person-hours; manageable for a future production push.
