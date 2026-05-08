# AXIOM-W — Fully-Local Demo

The no-cloud path. **No Supabase account, no Vercel deploy, no Android Studio
required.** Everything runs on your machine.

## TL;DR

```bash
make local
```

That's it. One command boots:

1. Generates the deterministic 90-second replay JSONL if missing.
2. Starts the FastAPI backend on `http://127.0.0.1:8000`.
3. Starts the Streamlit dashboard on `http://127.0.0.1:8501`.
4. Prints a cheat sheet of URLs and `curl` examples.
5. Blocks until you press Ctrl+C.

## Prerequisites

The local demo needs only Python 3.11+ and the project's installed deps:

```bash
# One-time setup
uv sync --all-extras
```

That installs the pipeline (FASTSim, Pacejka, do-mpc, sklearn, XGBoost),
the FastAPI backend, and Streamlit.

If you don't have `uv`, plain pip works too:

```bash
python -m pip install -e ".[dashboard,backend,demo]"
```

## What you get

| URL | What lives there |
|---|---|
| `http://127.0.0.1:8000/healthz` | Build info + git SHA |
| `http://127.0.0.1:8000/overview/latest` | Aggregate KPIs (cum wear, Cd reduction, range) |
| `http://127.0.0.1:8000/tyres/latest` | 4-corner tyre snapshot |
| `http://127.0.0.1:8000/aero/latest` | Last AeroSnapshot (shutter angle, MPC solve, Cd) |
| `http://127.0.0.1:8000/range/latest` | Last RangeSnapshot (range, per-tyre Crr) |
| `http://127.0.0.1:8000/api/replay/<kind>` | Cursor-paginated replay records |
| `http://127.0.0.1:8501/` | Streamlit dashboard (4 sections) |
| `http://localhost:5173/` | React webapp (`pnpm dev` separately, see below) |

## Variants

```bash
# Just FastAPI, no Streamlit
make local-no-streamlit
# or:  python -m axiom_w.cli.local_demo --no-streamlit

# Custom ports
python -m axiom_w.cli.local_demo --port 8080 --streamlit-port 8502

# Force a fresh replay JSONL (different cycle / vehicle / duration)
python -m axiom_w.cli.local_demo --regenerate-replay --cycle udds --duration-s 60

# Health check while a stack is running
make local-health
# or:  scripts/local_health.sh
```

## Architecture in local mode

```
┌────────────────────────────────────────────────────────────────┐
│ python -m axiom_w.cli.local_demo                               │
│                                                                │
│   ┌──────────────────┐    generates    ┌─────────────────┐    │
│   │  make_replay.py  │  ─────────────▶ │  results/replay │    │
│   │ (90 s WLTC sim)  │                 │  /wltc_90s.jsonl│    │
│   └──────────────────┘                 └────────┬────────┘    │
│                                                 │              │
│            ┌────────────────────────────────────┘              │
│            ▼                                                   │
│   ┌──────────────────┐         ┌────────────────────────┐     │
│   │  FastAPI :8000   │ ◀───────│  Streamlit :8501       │     │
│   │  /healthz        │  reads  │  4 sections, charts    │     │
│   │  /<section>/...  │         └────────────────────────┘     │
│   │  /api/replay/<k> │                                        │
│   └────────┬─────────┘                                        │
└────────────┼───────────────────────────────────────────────────┘
             │  HTTP polling
   ┌─────────┼──────────────────────────┐
   ▼                                    ▼
┌──────────────┐                ┌─────────────────────┐
│ React webapp │                │  Compose Android    │
│ (pnpm dev)   │                │  (debug build)      │
│ status: local│                │  status: live       │
└──────────────┘                └─────────────────────┘
```

The React webapp's `useTelemetry` hook auto-detects "no Supabase configured"
and falls back to polling the FastAPI `/api/replay/<kind>` endpoint at
`VITE_API_URL` (default `http://localhost:8000`).

The Compose Android stub does the same: `SupabaseClient.provideRepository()`
falls through Supabase → `LocalHttpTelemetryRepository` → stub. Debug builds
default to `http://10.0.2.2:8000` (Android emulator's alias for the host's
localhost).

## Running the React webapp against local

While `make local` is running:

```bash
cd frontend
pnpm install      # one-time
pnpm dev          # http://localhost:5173
```

Open the app — top-right pill shows **`local`**. Data flows from
FastAPI's `/api/replay/<kind>` → React → live charts. No `?replay=1` flag
needed when Supabase is unconfigured: the hook auto-picks the local path.

If you want to *force* replay mode (e.g. to test the Wi-Fi-fail
mitigation), append `?replay=1` to the URL.

## Running the Compose APK against local

```bash
# First, set the backend URL in mobile/local.properties (optional —
# debug builds default to http://10.0.2.2:8000 already).
echo "LOCAL_BACKEND_URL=http://10.0.2.2:8000" >> mobile/local.properties

# Then, in Android Studio:
#   File → Open → mobile/
#   Run ▶ on Pixel 7 emulator (API 34+)

# Or from the command line:
cd mobile && ./gradlew :app:installDebug
```

The Status pill in the app's header reads **`live`** (because data is
flowing) but the underlying repository is `LocalHttpTelemetryRepository`
polling the FastAPI backend. No Supabase project needed.

## Cheat sheet (when local is running)

```bash
# Liveness
curl http://127.0.0.1:8000/healthz

# Latest aggregate KPIs (Overview page payload)
curl http://127.0.0.1:8000/overview/latest

# Last 8 tyre snapshots
curl 'http://127.0.0.1:8000/tyres/history?limit=8'

# Replay endpoint (cursor-paginated, used by React + Compose)
curl 'http://127.0.0.1:8000/api/replay/aero?after_idx=-1&limit=4'
curl 'http://127.0.0.1:8000/api/replay/range?since=30&limit=4'

# Run the full health-check
scripts/local_health.sh
```

## When you do want Supabase / Vercel later

Nothing locks you in. Just:

1. Provision Supabase Free, copy URL + anon key into `.env`.
2. Apply the migrations in `infra/supabase/migrations/`.
3. Run `python -m axiom_w.telemetry.supabase_writer …` (or wire the
   pipeline output through `SupabaseWriter`) — same code, different env.
4. `vercel deploy` — the `frontend/api/replay/[kind].ts` Edge Function is
   functionally identical to the FastAPI route, so the React app works
   either way.

The local path stays useful: it's the W7 dry-run failure-mode rehearsal,
the offline development loop, and the path you fall back to when the
pitch venue's Wi-Fi dies.

## Troubleshooting

**"replay JSONL missing"** — the local-demo CLI auto-generates it on first
run. To force regen: `python -m axiom_w.cli.local_demo --regenerate-replay`.

**"Address already in use" on :8000** — another process owns it. Either
stop it, or pass `--port 8001`.

**Streamlit won't start** — install it: `uv sync --extra dashboard`. The
demo continues without Streamlit and prints a warning.

**React shows `offline`** — check the FastAPI is actually running
(`curl http://127.0.0.1:8000/healthz`). The CORS allowlist already includes
`http://localhost:5173`.

**Compose APK can't reach the host** — the emulator alias is `10.0.2.2`,
not `localhost`. Make sure `BuildConfig.LOCAL_BACKEND_URL` is set to that
(it's the debug-build default).
