# AXIOM-W — Runbook

> Failure-mode playbook. Filled progressively from W1 through W6. By W7 dry-run #1, every entry must be either filled or marked "intentionally not handled".

---

## Quick reference

| Symptom | First action | See section |
|---|---|---|
| `make demo` fails immediately | `uv sync --all-extras` | §1 |
| Frontend shows "disconnected" | Check Supabase keepalive | §2 |
| MPC solve time spiking | Switch to `--fallback-100ms` | §3 |
| Compose APK won't install | Re-sign with debug key | §4 |
| Vercel preview is stale | Trigger redeploy from latest tag | §5 |
| Argonne MAPE drift | Re-run `vehicle/argonne_loader.py` | §6 |
| Pitch-day Wi-Fi fails | Switch UI to `?replay=1` | §7 |

---

## §1 — `make demo` fails

### Symptoms
- `python -m axiom_w.cli.run_demo` raises an `ImportError`.
- `uvicorn` fails to bind port 8000.
- Postgres connection times out.

### Diagnosis
1. `uv sync --all-extras` — re-resolve the lockfile.
2. `python -c "import fastsim, do_mpc, filterpy; print('ok')"` — verify Python packages load.
3. `lsof -i :8000` (Linux/macOS) or `netstat -ano | findstr 8000` (Windows) — find conflicting process.
4. `curl "$SUPABASE_URL/rest/v1/" -H "apikey: $SUPABASE_ANON_KEY"` — verify Supabase reachable.

### Fixes
- ImportError → `uv sync --reinstall-package <name>`.
- Port conflict → kill the offending process or set `BACKEND_PORT=8001`.
- Supabase unreachable → check the project isn't paused (see §2).

---

## §2 — Frontend shows "disconnected"

### Symptoms
- KPI cards stuck on placeholder values.
- Browser console: `WebSocket connection failed`.
- Heartbeat log shows last connection > 10 s ago.

### Diagnosis
1. Browser DevTools → Network → WS — is the Supabase Realtime WebSocket open?
2. Supabase dashboard → Project Settings → API — is the project active?
3. Run `make supabase-keepalive` — if 401, the anon key is wrong.

### Fixes
- Project paused → Supabase dashboard → "Restore" button. Then run `make supabase-keepalive`. Investigate why the keepalive cron didn't fire (`.github/workflows/keepalive-supabase.yml` runs every 6 days).
- Anon key wrong → re-copy from Supabase dashboard → Project Settings → API → anon/public key into the frontend `.env.local`.
- Backend down → `make backend` to restart FastAPI; the React app uses Supabase Realtime directly so the backend is *not* required for the live tile, only for the `/healthz` slide.

---

## §3 — MPC solve time spiking

### Symptoms
- `mpc_solve_ms` exceeds 50 ms P95 in the AeroShutter loop driver.
- `MpcLoopChart.tsx` histogram shifts right.
- `mpc_status` flips to `infeasible` repeatedly.

### Diagnosis
1. Check CPU usage — thermal throttling on a laptop?
2. Run the W3 benchmark from `experiments/2025-W3-mpc-cpu-budget/`.
3. Inspect the cost weights — has someone increased thermal violation penalty?

### Fixes
- Switch to AMPC: `AEROSHUTTER_USE_AMPC=true` in the env, restart the loop driver. Sub-1 ms median.
- Or relax to 100 ms: `AEROSHUTTER_LOOP_MS=100`. Documented in [`adr/0004-mpc-fallback-strategy.md`](adr/0004-mpc-fallback-strategy.md).
- Drop horizon `N=20` → `N=15` in `aeroshutter/mpc.py`. Last resort — needs PR review.

---

## §4 — Compose APK won't install

### Symptoms
- `adb install` fails with "INSTALL_FAILED_VERSION_DOWNGRADE" or similar.
- Pixel 7 emulator shows "App not installed".

### Diagnosis
1. `aapt dump badging app-release.apk | grep versionCode` — is the version code monotonically increasing?
2. Is there a previous version installed? `adb uninstall in.wheels.axiomw`.
3. Is the signing key consistent? If the dev rebuilt with a different keystore, uninstall first.

### Fixes
- Uninstall + reinstall: `adb uninstall in.wheels.axiomw && adb install app-release.apk`.
- For the demo, fall back to debug build: `./gradlew :app:installDebug`.
- Pitch-day rule: always demo from the **emulator on Intern A's laptop** as the primary path; real phones are bonus.

---

## §5 — Vercel preview is stale

### Symptoms
- Pitch-prod URL shows old data shape.
- Network tab shows JS bundle from a previous commit.

### Diagnosis
1. Check Vercel dashboard → Deployments — is the latest tag deployed?
2. The pitch-prod environment is **locked to a specific commit SHA**, not "latest main". This is intentional.

### Fixes
- For preview: the PR auto-deploys on push.
- For pitch-prod: update the SHA in Vercel project settings → Environment → "Production Branch / Deployment". This requires explicit mentor sign-off after W7 freeze.

---

## §6 — Argonne MAPE drift

### Symptoms
- `docs/VALIDATION.md` shows MAPE > 8% on a previously-passing vehicle.
- New PR claims to "improve" the energy model.

### Diagnosis
1. Did `axiom_w/vehicle/fastsim_runner.py` change?
2. Did `vehicle/data/<car>.csv` change?
3. Did the FASTSim version pin move?

### Fixes
- Revert the offending change.
- Re-run `axiom_w/vehicle/argonne_loader.py --vehicle 2020_tesla_model_3 --cycle wltc`.
- If FASTSim upgrade is desired, run a full validation matrix and update [`VALIDATION.md`](VALIDATION.md) in the same PR.

---

## §7 — Pitch-day Wi-Fi fails

### Symptoms
- Vercel URL doesn't load.
- Realtime WebSocket cannot connect.
- The room's Wi-Fi or the demo phone's hotspot is the problem.

### Fixes (in order)
1. Switch UI to `?replay=1` — it reads from a deterministic local JSONL bundled with the build. Works fully offline if the Vercel SSR shell loaded.
2. If Vercel is unreachable, bring up the dev build locally: `cd frontend && pnpm dev` from Intern A's laptop. Compose APK can also point at `localhost` via emulator.
3. Last resort: play the W7 dry-run #2 Loom recording on a loop while answering Q&A live.

---

## §8 — Catastrophic data loss

### Symptoms
- Supabase project deleted, remote repo wiped, laptop bricked.

### Mitigations (proactive)
- Repo mirrored to a second private remote (any host the team uses; Intern A's personal account is fine) — **with mentor permission**, configured in W8.
- All replay JSONLs and pitch artefacts are in the repo (gitignored, but tracked via `MANIFEST.csv`).
- Final pitch artefacts (deck PDF, sizzle MP4, APK) are also in the release artefact bundle attached to `v0.3.0-pitch` on whatever host the team picked.

### Recovery
- Clone from the mirror.
- Re-create Supabase project; apply migrations from `infra/supabase/migrations/`.
- Re-run `make replay` to regenerate the deterministic JSONL.

---

## §9 — Intentionally not handled

These are **known fail-modes we choose not to recover from**, by design (per the descope list):

- Production OAuth/SSO outage during the demo — the demo doesn't use auth.
- iOS device support — there's no iOS app.
- Real CAN bus disconnect — there's no real CAN connection.
- Pirelli / Michelin tyre-coefficient API — we use synthetic-calibrated MF-89 only.
- A second OEM's vehicle data file — we use Argonne D3 only.

If a stakeholder asks about any of these during Q&A: say "post-pitch sprint" and refer them to the architecture diagram in [`ARCHITECTURE.md`](ARCHITECTURE.md).
