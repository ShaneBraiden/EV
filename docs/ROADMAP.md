# AXIOM-W — 8-Week Roadmap (UPDATED post-Wave-4)

> Working document. Both interns update this daily — what shipped, what slipped, what's blocked. The Friday mentor check-in walks the latest week's row.
>
> **Wave 4 pivot:** local-first is primary; Supabase, Vercel, and **Android Studio** install/build are W7-W8. See [`LOCAL_DEMO.md`](LOCAL_DEMO.md).

| Week | Status | Goal | Deliverable |
|---|---|---|---|
| W1 | ✅ **done** (1283bfd) | Repo skeleton | All scaffold, configs, stubs |
| W2 | ✅ **done** (b2d1d7c, cae7384) | Subsystems wired + RegenWear calibrated | 87 tests; cycle-mean 110.31 mg/km |
| W3 | ✅ **done** (b2d1d7c, cae7384) | AeroShutter MPC + AMPC + Cd surrogate | 0.8 ms MPC; sub-100 µs AMPC |
| W4 | ✅ **done** (cae7384) | WheelRange + integration + cycle anticipator | 92 tests; live WLTC end-to-end |
| Wave 4 | ✅ **done** (e9ff921) | **Fully-local pivot**: `make local` boots full stack | 102 tests; 9 health-check endpoints green |
| W5 | **active** | Argonne D3 + MIDC + replay polish + deck v1 | ≥2 vehicle MAPE rows; deck PDF v1 |
| W6 | pending | Sizzle reel v1 + deck v2 + IP claims-map | Sizzle MP4 v1; IP_NOTES.md filled |
| **W7** | pending | **Cloud upgrades + Android Studio install + APK build** + dry-runs | Supabase live; Vercel deploy; signed APK on emulator |
| W8 | pending | Freeze, ship, tag | `v0.3.0-pitch` tag + release artefact bundle |

---

## What W1–W4 actually delivered (single-session AI build)

| Subsystem | Originally W1-W4 | Status | Notes |
|---|---|---|---|
| `axiom_w.simbus` | W2 | ✅ | bounded asyncio pub/sub + drop-oldest backpressure |
| Pacejka MF-89 | W2 | ✅ | **from-scratch implementation** (no third-party copy) |
| RegenWear (split + wear + calibrate) | W2-W3 | ✅ | calibrated to 110.31 mg/km (target 110, RMSE 0.31) |
| AeroShutter (Cd surrogate + MPC + AMPC + loop) | W3 | ✅ | MPC P95 0.8 ms; AMPC ~83 µs warm |
| WheelRange (RLS + EKF + range + anticipator) | W4 | ✅ | recovers (1900, 0.23, 0.009) exactly |
| FastAPI backend + replay store + `/api/replay/<kind>` | W4-W5 | ✅ | 9-endpoint health-check green |
| React webapp (4 pages, real charts, 3-mode auto-fallback) | W3-W4 | ✅ | 14 TS files transpile clean |
| Streamlit engineering-view dashboard | W7+ stretch (Plan 2 hybrid) | ✅ | promoted into the local-first stack |
| Compose data layer + 4-corner Material 3 UI + Local HTTP repo | W2-W4 (code) + W7-W8 (build/install) | 🟡 | code shipped; **build/install moved to W7** |
| Vercel Edge Function `/api/replay/<kind>` | W6 | ✅ | code shipped; deploy moved to W7 |
| Cloud (Supabase migrations + push) | W1 | 🟡 | files shipped; provisioning moved to W7 |
| Android Studio install + emulator | W1-B1.6 | ❌→W7 | **deferred to W7** per the local-first pivot |

---

## Week 1 — Greenfield to first heartbeat

### Goals
- Repo scaffolded; FASTSim runs WLTC end-to-end on Intern A's laptop.
- Frontend boots with placeholder data.
- Compose stub installs on Pixel 7 emulator.
- Supabase project provisioned with schema migrations applied.

### Intern A (40h) — sim/ML/backend

| ID | Task | Hrs | Status |
|---|---|---|---|
| A1.1 | `pyproject.toml` + uv lockfile with all Python deps | 4 | pending |
| A1.2 | `axiom_w/` package skeleton (stubs return `NotImplementedError`) | 3 | pending |
| A1.3 | `vehicle/fastsim_runner.py`: load Tesla Model 3, run WLTC, dump DataFrame | 8 | pending |
| A1.4 | Drop EPA cycle CSVs; parse to common schema | 4 | pending |
| A1.5 | `telemetry/schema.py`: pydantic models + roundtrip tests | 4 | pending |
| A1.6 | Provision Supabase Free; `0001_init_schema.sql`; `supabase db push` | 5 | pending |
| A1.7 | `keepalive-supabase.yml` cron + tag-stamped no-op Edge Function | 3 | pending |
| A1.8 | FastAPI `/healthz`; asyncpg pool to Supabase pooler | 5 | pending |
| A1.9 | Slack + W1 mentor retro | 4 | pending |

### Intern B (40h) — frontend/Compose/design

| ID | Task | Hrs | Status |
|---|---|---|---|
| B1.1 | Vite+React+TS+Tailwind v4 scaffold; verify `pnpm dev` | 3 | pending |
| B1.2 | Fork Tremor Dashboard OSS template; strip to 4 pages; rename brand | 6 | pending |
| B1.3 | `lib/supabase.ts` + `hooks/useChannel.ts`; subscribe `pitch_demo` | 5 | pending |
| B1.4 | `lib/schemas.ts`: zod mirrors of pydantic | 4 | pending |
| B1.5 | `Sidebar.tsx`, `KpiCard.tsx`, page shells with placeholders | 6 | pending |
| B1.6 | `mobile/` Compose project with Material 3 + supabase-kt v3 | 4 | pending |
| B1.7 | `feature/status/StatusScreen.kt` shell + BottomNavBar | 4 | pending |
| B1.8 | `docs/ARCHITECTURE.md` v0: subsystem diagram + signal table | 4 | pending |
| B1.9 | Mentor retro | 4 | pending |

### Dependencies
- A1.5 → B1.4 (zod mirrors need pydantic models).
- A1.6 → B1.3 (Supabase URL + anon key needed).

### W1 deliverables
- `git init` + first commit.
- `python -m axiom_w.cli.run_demo --cycle wltc --vehicle 2020_tesla_model_3 --mock` prints DataFrame.
- `pnpm dev` boots all 4 pages with placeholders.
- Compose stub installs on Pixel 7 emulator.
- Supabase keepalive cron has run successfully ≥1×.
- `docs/PLAN.md`, `ARCHITECTURE.md` v0, `ROADMAP.md` v0 committed.

### W1 mentor agenda
- Repo walkthrough.
- Confirm descope list ([`PLAN.md`](PLAN.md) §2).
- Approve no-PyTorch ADR.
- Approve Vercel hosting tier (Hobby vs Pro).

### Risks raised this week
- Attorney unavailable in < 2 weeks → escalate to IP committee.
- Mahindra/Tata vehicle CSV unavailable → anchor on Tesla Model 3 (R5).

### Decisions
| Date | Decision | Rationale | Reversible? |
|---|---|---|---|
| 2026-05-06 | Adopt FASTSim-2 over fastsim-3 | No Rust toolchain dependency | Yes |
| 2026-05-06 | do-mpc over acados | Pure Python; lower learning curve | Yes |
| 2026-05-06 | Forked Tremor Dashboard template | Apache-2.0; saves ~30h of layout work | Yes |
| 2026-05-06 | Plan 3 OEM-pitch track chosen over Plan 2 | User priority is OEM pitch readiness | Yes (mentor can swap to Plan 2 at W4) |

---

## Week 2 — RegenWear vertical slice + Cd dataset

### Goal
RegenWear computes per-axle wear + TWP from a real WLTC sim, calibrated to JRC 110 mg/km. Cd surrogate dataset assembled, v0 XGBoost trained. Frontend Tyres page shows real wear values.

### Headline tasks
- A2.1 MF-89 wrapper + axle-load + slip API + reference-figure tests (6h).
- A2.3 `wear_model.py`: abrasion law + calibration to land WLTC at 110 ± 5 mg/km (10h).
- A2.5 `simbus.py` v1; RegenWear publishes `TyreSnapshot` at 10 Hz (4h).
- A2.7 Cd dataset synthesis (50k rows from AGS literature features) + model card (5h).
- B2.1 Tyres page: 4-corner layout, hover-to-detail, Tremor `Tracker` + `LineChart` (8h).
- B2.4 Compose `CornerTyre.kt` mirroring React (6h).
- B2.6 Design tokens + `design/TOKENS.md` (4h).

### W2 deliverables
- `pytest axiom_w/regenwear` green; calibration delta < 5 mg/km.
- 90 s WLTC clip publishes 900 tyre snapshots; frontend Tyres page shows them live.
- Cd EDA notebook in `experiments/2025-W2-cd-feature-search/`.
- Compose Tyres view rendering placeholder data styled identically to React.

### W2 mentor agenda
- Review JRC numbers.
- Sign off on Cd synthesis approach.
- Confirm Realtime works on planned demo Wi-Fi.

---

## Week 3 — AeroShutter MPC + Cd surrogate productionised

### Goal
XGBoost Cd surrogate v1 deployed and inferring online. do-mpc problem solves at ≤ 100 ms on Intern A's laptop. Aero page shows live Cd, shutter angle, MPC solve time. Overview page renders three live KPIs.

### Headline tasks
- A3.1 Train XGBoost Cd surrogate; target MAE ≤ 0.005 (6h).
- A3.3 `mpc.py` do-mpc problem (12h).
- A3.4 Benchmark; if P95 > 50 ms → A3.5 (2h).
- A3.5 `ampc_distill.py`: 200k MPC samples → 3-layer MLP, sub-1 ms (6h).
- A3.6 `loop.py`: 50 ms driver with `--fallback-100ms` (4h).
- B3.1 Aero page: shutter gauge, Cd vs time, `MpcLoopChart.tsx` solve histogram (10h).
- B3.2 Overview page: 3 KPI cards (8h).

### W3 deliverables
- `cd_xgb.json` checked in with model card.
- `loop.py --fallback-100ms` runs continuously, < 2% solver-fail rate.
- Aero + Overview pages live on Vercel preview.

### W3 mentor agenda
- Honest MPC P95 review.
- Ship 50 ms or 100 ms decision → [`adr/0004`](adr/0004-mpc-fallback-strategy.md).

---

## Week 4 — MID-CHECKPOINT

### Goal
WheelRange shipped. All 3 subsystems publish to Supabase. Frontend (4 pages) and Compose (4 screens) render real Realtime data. `make demo` brings the whole stack up locally. 5-min Loom sent to mentor.

### Headline tasks
- A4.1 `rls_forgetting.py` (8h).
- A4.2 `ekf.py` (8h).
- A4.3 `range_estimator.py` (5h).
- A4.4 Argonne D3 ingest 2020 Tesla Model 3; energy MAPE < 8% (6h).
- A4.5 `Dockerfile.demo` + `docker-compose.demo.yml` (6h).
- B4.1 Range page (10h).
- B4.3 Compose Range screen v1 (8h).
- B4.5 Sizzle storyboard finalised + voiceover script first draft (4h).

### W4 mid-checkpoint definition of "working end-to-end"
See [`PLAN.md`](PLAN.md) §5 — the 6 explicit checkboxes.

### W4 mentor agenda
- Demo walkthrough.
- Honest MPC + Argonne MAPE review.
- Decide: keep MPC vs fall back to saturation-PID (frees ~25h for W5–W6).
- Lock W5–W8.

---

## Week 5 — Validation, ML model card, real drive cycles

### Goal
Argonne D3 validation broadened. MIDC drive cycle ingested. HuggingFace Spaces model card live. Frontend gets a Validation tab gated behind `?expert=1`.

### Headline tasks
- A5.1 Argonne D3 ingest 2023 Hyundai Ioniq 5; recompute MAPE (8h).
- A5.2 MIDC digitisation (6h).
- A5.4 HuggingFace Spaces Gradio app + model-card README (6h).
- A5.6 Determinise demo: `cli/make_replay.py` writes 90 s JSONL (5h).
- B5.1 Validation panel with MAPE table + JRC band overlay (8h).
- B5.2 Replay-mode toggle: frontend reads from JSONL (8h).
- B5.6 Pitch deck v1 (5h).

### W5 deliverables
- HuggingFace Space live and linkable from deck.
- Replay-mode survives Wi-Fi kill.
- [`VALIDATION.md`](VALIDATION.md) v2 with ≥ 2 vehicle rows.
- Pitch deck v1 PDF exported.

---

## Week 6 — Polish, the Sizzle Reel, the Deck

### Goal
3-minute Screen Studio sizzle reel locked. Pitch deck v2. APK release-signed. Vercel split into preview/pitch-prod. CI green every commit.

### Headline tasks
- A6.1 CI matrix: ruff/pytest/vitest/ktlint + main protection (4h).
- A6.4 Telemetry hardening: backpressure on Supabase write latency > 500 ms (4h).
- A6.5 Failure-mode rehearsal + [`RUNBOOK.md`](RUNBOOK.md) (4h).
- A6.7 Patent hygiene pass: technique citations in every subsystem file → [`IP_NOTES.md`](IP_NOTES.md) (6h).
- B6.1 Sizzle reel cut v1 in Screen Studio (14h).
- B6.2 APK release config + signing key + draft release artefact (5h).
- B6.5 Pitch deck v2 (6h).

### W6 deliverables
- `pitch/sizzle/axiom-w-3min-1080p.mp4` v1.
- Signed APK in `pitch/release/` (or attached to whatever release host the team uses).
- `pitch/deck.pdf` v2.
- Local CI scripted via `make ci` runs clean.

---

## Week 7 — Dry-run week, freeze list, polish

### Goal
Two full dry-runs end-to-end on a hotspot. Bug bash. Deck v3. Sizzle reel v2 (final).

### Headline tasks
- A7.1 Mon dry-run: `make demo` from clean clone on fresh Windows VM (4h).
- A7.2 Tue–Wed bug bash: 16h cap, overflow → `post-pitch` label (16h).
- A7.4 Thu dry-run #2 with mentor live (4h).
- B7.1 Sizzle reel v2 incorporating W6 feedback (10h).
- B7.2 Pitch deck v3 (6h).
- B7.5 Pitch dry-run #2 — Intern B drives laptop while Intern A narrates (4h).

### W7 deliverables
- Two recorded dry-runs in `pitch/dryruns/`.
- Sizzle final.
- Deck PDF final-1.
- All `pitch_blocking` issues closed.

---

## Week 8 — Freeze, ship, tag

### Goal
Deliver v0.3.0-pitch. Tag the freeze commit. Hand deck and sizzle to org owner. **Stop touching code by Wednesday EOD.**

### Mon–Wed (28h each)
- A8.1 Final reproducibility check on fresh Windows machine (4h).
- A8.2 Tag `v0.3.0-pitch` (1h).
- A8.3 Release artefact bundle (zip or remote-host release) with all artefacts (4h).
- A8.6 [`POSTMORTEM_PRE.md`](POSTMORTEM_PRE.md) (4h).
- B8.1 Visual QA on pitch-prod across 3 viewports (4h).
- B8.5 [`DELIVERABLES.md`](DELIVERABLES.md) site map (2h).

### Thu–Fri (12h each)
Both available; respond only to mentor; do **not** push code without mentor sign-off; record live pitch with permission; after pitch, write [`POSTMORTEM.md`](POSTMORTEM.md) together (50/50).

### W8 deliverables
1. Vercel-hosted React webapp at custom subdomain (or `*.vercel.app` if domain didn't land).
2. Compose Android APK, signed, installable on Pixel emulator.
3. 3-minute Screen Studio sizzle reel, 1080p, voiceover.
4. 12-slide pitch deck PDF.
5. HuggingFace Spaces model card with Gradio API.
6. Private repo (team's git host of choice), `make local` reproducible from a fresh clone.
7. `v0.3.0-pitch` tag at the demo-locked commit.

---

## Risk register (rolling, owned by Intern A)

See [`RISKS.md`](RISKS.md).

## Decision log

See the per-week "Decisions" sections above and [`adr/`](adr/) for architecturally significant decisions.

## Definition of "ready to ship"

See [`PLAN.md`](PLAN.md) §5.
