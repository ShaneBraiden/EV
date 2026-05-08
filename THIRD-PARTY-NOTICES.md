# Third-Party Notices

AXIOM-W incorporates the following open-source components as `pip` / `pnpm` / `gradle` dependencies, used through their published public APIs. **No source code from these projects is copied into this repository.** Each project retains its own license; the texts below are summary attributions only — refer to each upstream repository for the canonical license file.

This document is updated whenever a new dependency is added (W1, W3, W6 patent-hygiene pass).

---

## Python (managed via `pyproject.toml` + `uv.lock`)

| Component | Upstream | License | Purpose |
|---|---|---|---|
| **NREL FASTSim-2** | github.com/NREL/fastsim | BSD-3-Clause | Powertrain backbone simulation |
| **do-mpc** | github.com/do-mpc/do-mpc | LGPL-3.0 | Nonlinear MPC formulation (AeroShutter) |
| **CasADi** | github.com/casadi/casadi | LGPL-3.0 | Symbolic differentiation backend for do-mpc |
| **IPOPT** (via casadi-ipopt) | coin-or.github.io/Ipopt | EPL-2.0 | Nonlinear solver |
| **Magic-Formula-89** (mechmotum) | github.com/mechmotum/Magic-Formula-89 | MIT | Pacejka MF-89 tyre model |
| **filterpy** | github.com/rlabbe/filterpy | MIT | Kalman / EKF / RLS estimators |
| **XGBoost** | github.com/dmlc/xgboost | Apache-2.0 | Gradient-boosted Cd surrogate + RegenWear regressor |
| **scikit-learn** | github.com/scikit-learn/scikit-learn | BSD-3-Clause | MLP for ApproxMPC distillation, utilities |
| **NumPy / SciPy / pandas** | numpy.org / scipy.org / pandas.pydata.org | BSD-3-Clause | Numerics |
| **FastAPI** | github.com/tiangolo/fastapi | MIT | ASGI backend |
| **asyncpg** | github.com/MagicStack/asyncpg | Apache-2.0 | PostgreSQL async driver |
| **supabase-py** | github.com/supabase-community/supabase-py | MIT | Supabase Realtime client |
| **pydantic** | github.com/pydantic/pydantic | MIT | Schema validation |
| **pytest** | github.com/pytest-dev/pytest | MIT | Test runner |
| **ruff** | github.com/astral-sh/ruff | MIT | Linter / formatter |
| **uv** | github.com/astral-sh/uv | Apache-2.0 OR MIT | Package manager |

LGPL note (do-mpc, CasADi): we use these libraries as dynamically-linked dependencies, never modifying their source. The IP committee approved this in W1 — see `docs/adr/0002-lgpl-dependencies.md`.

---

## JavaScript / TypeScript (managed via `frontend/package.json` + `pnpm-lock.yaml`)

| Component | Upstream | License | Purpose |
|---|---|---|---|
| **Tremor Dashboard OSS template** | github.com/tremorlabs/template-dashboard-oss | Apache-2.0 | Forked as starting scaffold; `frontend/LICENSE-third-party/tremor-dashboard.txt` retained |
| **Tremor** | github.com/tremorlabs/tremor | Apache-2.0 | Dashboard chart components |
| **shadcn/ui** | github.com/shadcn-ui/ui | MIT | Headless component primitives |
| **Tailwind CSS** | github.com/tailwindlabs/tailwindcss | MIT | Utility-first CSS |
| **Vite** | github.com/vitejs/vite | MIT | Build tool |
| **React** | github.com/facebook/react | MIT | UI framework |
| **TypeScript** | github.com/microsoft/TypeScript | Apache-2.0 | Language |
| **@supabase/supabase-js** | github.com/supabase/supabase-js | MIT | Realtime + Postgres client |
| **zod** | github.com/colinhacks/zod | MIT | Runtime schema validation |
| **TanStack Table** | github.com/TanStack/table | MIT | Headless table |
| **Recharts** | github.com/recharts/recharts | MIT | Charting (transitive via Tremor) |

---

## Kotlin / Android (managed via `mobile/gradle/libs.versions.toml`)

| Component | Upstream | License | Purpose |
|---|---|---|---|
| **Jetpack Compose BOM** | developer.android.com/jetpack/compose | Apache-2.0 | UI toolkit |
| **Material 3** | github.com/material-components/material-components-android | Apache-2.0 | Design system |
| **supabase-kt** | github.com/supabase-community/supabase-kt | MIT | Supabase Realtime/Postgrest client for Kotlin |
| **Ktor** | github.com/ktorio/ktor | Apache-2.0 | HTTP transport for supabase-kt |
| **kotlinx-coroutines** | github.com/Kotlin/kotlinx.coroutines | Apache-2.0 | Concurrency |
| **kotlinx-serialization** | github.com/Kotlin/kotlinx.serialization | Apache-2.0 | JSON |

---

## Datasets and reference cycles

These are public reference data, **not code**:

- **EPA dynamometer drive schedules** — WLTC, UDDS, HWFET, US06 — public domain (US Govt work).
- **Argonne D3 Downloadable Dynamometer Database** — public, free download (Argonne National Laboratory).
- **JRC 2024 tyre-wear review** (MDPI Sustainability 2024, 16(2):522) — calibration anchors only, no figures reproduced.
- **OECD 2020 NEE report** — calibration anchors only.
- **MIDC trace** — digitised from IIT-Kanpur 2021 publication; source cited inline in `axiom_w/drivecycles/midc.py`.

---

## Updates

This file is regenerated whenever a dependency is added or removed. Run `make notices` (W6) to verify it matches `pyproject.toml` + `pnpm-lock.yaml` + `gradle.lockfile`.
