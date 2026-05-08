# AXIOM-W — Technical Architecture (v0)

> Owner: both interns. Reviewed weekly during the Friday mentor check-in. The signal table in §3 is the canonical contract between subsystems and UI; changes require a PR with both interns' approval.

---

## 1. System overview

A single-process Python application orchestrates three subsystems through a shared `simbus` event loop. NREL FASTSim-2 provides the powertrain backbone; a 4-corner Pacejka MF-89 layer derives per-tyre forces; do-mpc provides the MPC for AeroShutter; an EKF + RLS-with-forgetting estimator drives WheelRange; an XGBoost regressor drives RegenWear. Telemetry is published to Supabase Realtime; the React webapp and Compose Android app subscribe.

```
                     ┌──────────────────────────────────────────────┐
                     │              FASTSim-2 (vehicle)              │
                     │   speed, accel, motor torque, regen, SoC     │
                     └────────────────────┬─────────────────────────┘
                                          │  10 Hz
              ┌───────────────────────────┼───────────────────────────┐
              ▼                           ▼                           ▼
    ┌─────────────────┐        ┌─────────────────────┐    ┌─────────────────┐
    │   RegenWear     │        │    AeroShutter      │    │   WheelRange    │
    │  Pacejka MF-89  │        │   XGBoost Cd → MPC  │    │  RLS + EKF      │
    │  Grosch wear    │        │   (do-mpc / AMPC)   │    │  per-tyre Crr   │
    │  XGBoost TWP    │        │   shutter angle θ   │    │  range km       │
    └────────┬────────┘        └──────────┬──────────┘    └────────┬────────┘
             │ TyreSnapshot              │ AeroSnapshot           │ RangeSnapshot
             └──────────────────────────────────────────────────────┘
                                          │
                              ┌───────────▼──────────────┐
                              │       simbus.py          │
                              │  (asyncio pub/sub)       │
                              └───────────┬──────────────┘
                                          │
                              ┌───────────▼──────────────┐
                              │  telemetry/              │
                              │  supabase_writer.py      │
                              │  (batch every 200 ms)    │
                              └───────────┬──────────────┘
                                          │
                              ┌───────────▼──────────────┐
                              │    Supabase Postgres     │
                              │    + Realtime CDC        │
                              └─────┬───────────────┬────┘
                                    │               │
                          ┌─────────▼─────┐ ┌──────▼─────────┐
                          │   React PWA   │ │  Compose APK   │
                          │   4 pages     │ │  4 screens     │
                          └───────────────┘ └────────────────┘
```

Coupling between subsystems (the fused-three-in-one claim): RegenWear's TWP-budget feedback informs AeroShutter's MPC weighting on brake-cooling demand; WheelRange's per-tyre Crr feeds RegenWear's wear law and FASTSim's Crr split.

---

## 2. Repository structure

```
EV/
├─ axiom_w/              # Python package — sim + ML + bus
│   ├─ simbus.py         # asyncio in-process pub/sub
│   ├─ vehicle/
│   │   ├─ fastsim_runner.py
│   │   ├─ tyre_mf89.py
│   │   └─ argonne_loader.py
│   ├─ regenwear/
│   │   ├─ wear_model.py
│   │   ├─ regen_split.py
│   │   └─ calibrate.py
│   ├─ aeroshutter/
│   │   ├─ cd_surrogate.py
│   │   ├─ mpc.py
│   │   ├─ ampc_distill.py
│   │   └─ loop.py
│   ├─ wheelrange/
│   │   ├─ rls_forgetting.py
│   │   ├─ ekf.py
│   │   └─ range_estimator.py
│   ├─ drivecycles/
│   ├─ telemetry/
│   │   ├─ schema.py
│   │   └─ supabase_writer.py
│   └─ cli/
│       ├─ run_demo.py
│       └─ make_replay.py
├─ backend/              # FastAPI ASGI
├─ frontend/             # Vite + React 18 + Tailwind v4 + Tremor + shadcn
├─ mobile/               # Compose Android (Material 3 + supabase-kt)
├─ ml/                   # Notebooks, XGBoost models, HF Space
├─ infra/                # Docker, Supabase migrations, Vercel
├─ docs/                 # PLAN, ARCHITECTURE, ROADMAP, RISKS, ADRs
├─ experiments/          # Throwaway notebooks
├─ results/              # Figures, tables, replay JSONL — what the deck consumes
├─ pitch/                # Deck PDF + 3-min sizzle reel
├─ scripts/              # make_demo.{ps1,sh}, seed_supabase.py
├─ pyproject.toml        # uv-managed
├─ uv.lock
└─ Makefile
```

---

## 3. Telemetry signal table (canonical contract)

All signals carry a UTC `timestamp` (ISO-8601 with milliseconds) and a `cycle_t_s` (seconds since cycle start, `float64`).

### 3.1 `TyreSnapshot` (RegenWear → 10 Hz)

| Field | Units | Type | Source | Notes |
|---|---|---|---|---|
| `corner` | — | enum {FL, FR, RL, RR} | per-tyre | 4 messages per tick |
| `slip_long` | — | float64 | Pacejka input | Longitudinal slip ratio κ |
| `slip_lat` | rad | float64 | Pacejka input | Side slip α |
| `Fz` | N | float64 | load transfer | Normal load |
| `Fx` | N | float64 | MF-89 output | Longitudinal force |
| `Fy` | N | float64 | MF-89 output | Lateral force |
| `wear_rate` | mg/s | float64 | Grosch law | Per-tyre instantaneous |
| `wear_cum` | mg | float64 | integrator | Cumulative this run |
| `twp_pm10_rate` | mg/s | float64 | wear × 0.025 | JRC-anchored fraction |
| `regen_share` | 0..1 | float64 | regen_split | Fraction of brake torque from regen |

### 3.2 `AeroSnapshot` (AeroShutter → 20 Hz)

| Field | Units | Type | Source | Notes |
|---|---|---|---|---|
| `shutter_angle` | rad | float64 | MPC state | 0 = open, π/2 = closed |
| `shutter_rate` | rad/s | float64 | MPC control | |
| `cd_predicted` | — | float64 | XGBoost surrogate | |
| `cd_baseline` | — | float64 | constant | Open-shutter Cd |
| `mpc_solve_ms` | ms | float64 | timing | Wall-clock per loop |
| `mpc_status` | enum | string | solver | "ok" \| "infeasible" \| "ampc_fallback" |
| `thermal_proxy` | K | float64 | RC model | Brake-disc surrogate temperature |
| `energy_delta_kwh_per_100km` | kWh/100km | float64 | integrator | vs open-shutter baseline |

### 3.3 `RangeSnapshot` (WheelRange → 1 Hz)

| Field | Units | Type | Source | Notes |
|---|---|---|---|---|
| `crr_FL` | — | float64 | RLS estimate | Per-corner |
| `crr_FR` | — | float64 | RLS estimate | |
| `crr_RL` | — | float64 | RLS estimate | |
| `crr_RR` | — | float64 | RLS estimate | |
| `crr_var_FL` | —² | float64 | EKF covariance | |
| `crr_var_FR` | —² | float64 | EKF covariance | |
| `crr_var_RL` | —² | float64 | EKF covariance | |
| `crr_var_RR` | —² | float64 | EKF covariance | |
| `mass_correction_kg` | kg | float64 | RLS estimate | Δ from FASTSim default |
| `range_remaining_km` | km | float64 | projection | Given current SoC + mean Crr |
| `range_band_low_km` | km | float64 | EKF 95% lower | |
| `range_band_high_km` | km | float64 | EKF 95% upper | |

### 3.4 `Heartbeat` (every 1 s)

| Field | Units | Type | Notes |
|---|---|---|---|
| `git_sha` | — | string | Build-time commit |
| `version` | — | string | semver |
| `subsystem_status` | — | object | `{regenwear, aeroshutter, wheelrange}` each "ok" \| "degraded" \| "down" |
| `replay_mode` | bool | bool | true if reading from `results/replay/` |

The full pydantic models live in `axiom_w/telemetry/schema.py`. The TypeScript zod mirrors live in `frontend/src/lib/schemas.ts`. The Kotlin data classes live in `mobile/app/src/main/java/in/wheels/axiomw/data/`. **All three must stay in sync — `make notices` (W6) cross-checks.**

---

## 4. Powertrain backbone (FASTSim)

### Vehicle parameterisation

The team builds vehicle CSVs in `axiom_w/vehicle/data/` from the FASTSim-2 schema. The W1–W4 demo anchors on FASTSim-bundled `2020_tesla_model_3` and `2023_hyundai_ioniq_5`. Mahindra/Tata-equivalent CSVs are *not* shipped — see [`adr/0005-no-oem-vehicle-csv.md`](adr/0005-no-oem-vehicle-csv.md) (W2).

Required fields per vehicle: `glider_kg`, `cargo_kg`, `wheel_inertia_kg_m2`, `num_wheels`, `wheel_radius_m`, `drag_coef`, `frontal_area_m2`, `wheel_rr_coef`, motor map (efficiency vs torque vs speed), regen `a` and `b` coefficients, battery capacity / Ragone curve.

### Drive cycles

`axiom_w/drivecycles/` carries `wltc.csv`, `udds.csv`, `hwfet.csv`, `us06.csv` (EPA public domain), and `midc.csv` (W5, digitised from IIT-Kanpur 2021 publication; the source is cited in the file header for IP cleanliness).

### Validation

[`VALIDATION.md`](VALIDATION.md) tracks sim-vs-Argonne-D3 energy MAPE per cycle per vehicle. Target W4: < 8% on 2020 Tesla Model 3 WLTC.

---

## 5. Tyre force layer (Pacejka MF-89)

We use the **mechmotum/Magic-Formula-89** package as a `pip` dependency. The wrapper `axiom_w/vehicle/tyre_mf89.py` exposes a 4-corner API on top: given (`corner`, `kappa`, `alpha`, `Fz`, optionally tyre temperature/pressure), it returns `(Fx, Fy, Mz)`. Coefficients live in `axiom_w/vehicle/data/tyre_coefficients.yaml`; the W2 fit anchors to mechmotum's reference figures.

Load transfer is computed in pure NumPy from `a_x`, `a_y` and a static front/rear weight split derived from the FASTSim vehicle CSV.

---

## 6. RegenWear subsystem

**Wear law (Grosch / Schallamach).** `dm/dt = k_w · μ · F_z · |κ|^α · v` with friction-vs-regen weighting. Coefficients in `regenwear/calibrate.py` are fit so cycle-mean = 110 mg/km/vehicle (JRC 2024). PM10 fraction = 2.5% of mass loss; PM2.5 = 40% of PM10 (OECD 2020 + JRC 2024 anchors).

**Synthetic data generator (W2).** 50–100k scenarios sweeping {WLTC/UDDS/US06/MIDC} × {ambient T 0–35 °C} × {road class smooth/coarse/wet} × {mass ±20%} × {tyre age 0–60k km}. Saved to `ml/datasets/regenwear_synthetic.parquet` (gitignored; `MANIFEST.csv` tracks SHA).

**Model.** XGBoost regressor for total mass loss + PM10 fraction. Reported R² + ablations in [`docs/MODEL_CARDS/regenwear_xgb.md`](MODEL_CARDS/regenwear_xgb.md).

**Honest scope.** Regen torque is dynamically equivalent to friction-brake torque at the tyre/road interface; RegenWear predicts wear *given* a torque-blending strategy rather than claiming regen reduces tyre wear. This nuance is enforced in the demo voiceover.

---

## 7. AeroShutter subsystem

**Reduced-order Cd surrogate.** `Cd(θ, v, yaw) ≈ Cd_baseline(yaw) − ΔCd_max·(1 − f_leak)·sin²(θ)·g(v)` with `ΔCd_max ≈ 0.008` from active-grille-shutter literature (SAE 2019 base-theory paper) and `f_leak = 0.1` from FKFS Stuttgart Part 2 (convention: θ=0 is fully-open so sin²(0)=0 ⇒ no reduction; θ=π/2 is fully-closed so sin²(π/2)=1 ⇒ maximum reduction). We train an XGBoost surrogate (`ml/models/cd_xgb.json`) on a synthesised 50k-row dataset around this analytical form and use it as a differentiable map inside the MPC. See [`MODEL_CARDS/cd_xgb.md`](MODEL_CARDS/cd_xgb.md).

**Brake-disc thermal RC model.** `m·c·(dT/dt) = W_brake − h(θ, v)·(T − T_amb)`, Dittus-Boelter scaling `h ≈ a·v^0.8·g(θ)`.

**MPC formulation.** do-mpc; state `{shutter_angle, thermal_proxy}`; control `{shutter_rate}`; cost = `energy_term − w_thermal · max(0, T − T_max)²`; horizon `N = 20` × `Δt = 50 ms` (target) or `100 ms` (fallback).

**Approximate-MPC fallback (sub-1 ms).** Sample 200k MPC solutions across the state space; fit a 3-layer MLP (sklearn, ReLU, hidden=[64,64,32]) as a function approximator. Used when do-mpc P95 latency exceeds the loop budget. See [`adr/0004-mpc-fallback-strategy.md`](adr/0004-mpc-fallback-strategy.md).

---

## 8. WheelRange subsystem

**RLS-with-forgetting (Vahidi 2005).** Three-parameter regression on longitudinal dynamics: estimates `(mass, Crr, Cd)` jointly per axle from `F_traction = m·a + ½·ρ·Cd·A·v² + m·g·Crr`. Forgetting factor 0.985 default, configurable.

**Per-tyre disaggregation.** EKF (filterpy) wraps `{SoC, Crr_FL, Crr_FR, Crr_RL, Crr_RR, mass_correction}` and uses load-transfer-weighted asymmetry between front-left/front-right and rear-left/rear-right to disaggregate the per-axle Crr into per-corner.

**Range projection.** Given current SoC, mean Crr, FASTSim battery-energy curve, and a cycle anticipator (lookahead from the loaded drive cycle), project remaining km. The 95% confidence band comes from the EKF state covariance.

---

## 9. Backend (FastAPI)

Routers under `backend/app/routers/` mirror the four UI pages: `overview`, `tyres`, `aero`, `range`. Each exposes:
- `GET /<section>/latest` — last snapshot from Postgres
- `GET /<section>/history?since=<iso>` — windowed history
- `GET /<section>/replay/<jsonl_id>` — replay-mode shim

`/healthz` returns `{"status": "ok", "git_sha": "...", "version": "..."}` once the asyncpg pool is connected.

The Realtime path is direct from the React/Compose clients to Supabase Realtime — the FastAPI routers are a fallback and a "we have a real API" slide for the deck.

---

## 10. Frontend (Vite + React + Tremor + shadcn)

Pages: `Overview`, `Tyres`, `Aero`, `Range`. Forked from the Tremor Dashboard OSS template (Apache-2.0). The `useTelemetry` hook subscribes to a Supabase Realtime channel scoped to the `pitch_demo` row; values are smoothed with a small EMA before charting.

Replay-mode: `?replay=1` reads from `results/replay/wltc_90s.jsonl` via a small Vercel Edge Function (`/api/replay/[id]`) instead of Realtime. This guarantees a working demo on flaky Wi-Fi.

---

## 11. Mobile (Compose Android stub)

Material 3, `supabase-kt v3` (`postgrest-kt` + `realtime-kt` over Ktor). One Activity, four Composable screens (Status, Range, Tips, Settings). The Status screen mirrors the React `FourCornerTyreCard` design — same colours, same hex codes, same JetBrains Mono numerics — so the demo reads as one product across surfaces.

By design, no background sync, no FCM, no biometric auth, no Bluetooth-OBD. APK signed with a dev release key in W6.

---

## 12. Infra

- **Docker.** `infra/docker/Dockerfile.demo` packs the sim + backend in one image. `infra/docker-compose.demo.yml` is the entry point for `make demo`.
- **Supabase.** Free tier project (W7-W8 stretch — `make local` works without it). Schema migrations under `infra/supabase/migrations/`. A 6-day cron (any scheduler the team picks) hits the no-op Edge Function `functions/keepalive/` to defeat the 7-day auto-pause.
- **Vercel.** Frontend deploy. PR previews + tag-driven prod via `.github/workflows/deploy-vercel.yml`. The pitch-prod environment is locked to a specific commit SHA, not "latest main".
- **HuggingFace Spaces.** Cd surrogate model card with a Gradio API at `ml/cards/huggingface_space/`.

---

## 13. Honest limitations

- All Cd, wear, Crr datasets are synthetic-calibrated, not measured on a real Wheels India fleet.
- AeroShutter MPC has not been validated against real CFD; the AGS-derived surrogate is defensible but not authoritative.
- Per-tyre Crr disaggregation requires per-corner load signals which a production system would derive from a 6-axis IMU + suspension-travel sensors absent in this prototype.
- The Compose app is a stub; production OEM integration would also need ASIL/ISO 26262 traceability, AUTOSAR/MISRA-C ports, OTA infrastructure, and on-vehicle road testing.

These limitations are repeated, verbatim, on the deck's "What we don't claim" slide and in the source-code comment block at the top of each subsystem module.
