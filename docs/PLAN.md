# AXIOM-W — 8-Week Build Plan (Plan 3, OEM-Pitch Track) — UPDATED

> Canonical copy of the approved plan from `~/.claude/plans/a-start-the-build-partitioned-wind.md`. Committed to the repo so every team member sees the same source of truth.
>
> **Updated after Wave 4** to reflect the **fully-local-first pivot**: Supabase, Vercel, and Android Studio are now W7-W8 *upgrades*, not W1 prerequisites. See [`LOCAL_DEMO.md`](LOCAL_DEMO.md) for the no-cloud path.

## Context

AXIOM-W is a fused three-in-one EV Wheel Intelligence platform built as a 2-month internship at Wheels India Limited (TVS group, Chennai) by 2 CSE interns.

**Plan pivot — "fully local first".** The original Plan 3 was cloud-first (Supabase + Vercel + Android Studio on the W1 critical path). Wave 4 pivoted to **fully local first, cloud and APK as upgrades**:

- A single `make local` boots the entire stack (sim + replay + FastAPI + Streamlit) on the dev's machine in ~10 s — zero accounts, zero installs beyond Python deps.
- Supabase (`live` mode) and Vercel (`replay` via Edge Function) remain wired in code; they switch on automatically when env vars are populated. Same code, same React app, same Compose APK.
- **Android Studio install + APK build are W7-W8 stretch tasks**, not W1 prerequisites. The Compose source code is shipped (real `LocalHttpTelemetryRepository`, real Material 3 4-corner UI) — only the build/install step is deferred.

This reduces R1 (40% budget overrun) materially: ~40 person-hours of account/install work move out of the W1-W6 critical path.

**What's being built.** Three subsystems running end-to-end in one process exchanging real telemetry through `axiom_w.simbus` and `/api/replay/<kind>`:

- **RegenWear** — regen-aware tyre-wear + TWP estimation, **calibrated** to JRC 2024 (110 mg/km mean, 1.4–2.2 mg/km PM10/tyre — landed at **110.31 mg/km** with PM10 in **1.41–1.90 mg/km/tyre**).
- **AeroShutter** — MPC (50 ms target, 100 ms fallback, AMPC sub-ms tier 3) on a learned Cd surrogate. Live solve P95 0.8 ms in the demo.
- **WheelRange** — per-tyre Crr from RLS-with-forgetting + 6-D EKF. Recovers (mass=1900 kg, Cd=0.23, Crr=0.009) **exactly** from the synthetic cycle.

**Final deliverables (W8).** Local-first stack reproducible from a fresh clone via `make local`; React webapp (4 pages, real charts, 3-mode auto-fallback); **Compose APK** (build + emulator install in W7-W8); Streamlit engineering-view dashboard; 12-slide pitch deck PDF; 3-min Screen Studio sizzle reel; private repo (the team's choice of git host) at `v0.3.0-pitch` tag.

Cloud upgrades (Supabase + Vercel + HuggingFace Spaces) become W7-W8 stretches; the local stack is a drop-in fallback if any single one slips.

**Library policy.** Pip-install OK (FASTSim-2, do-mpc, filterpy, scikit-learn, XGBoost). Frontend forks the Tremor Dashboard OSS template (Apache-2.0). **No copy-paste of source files** — Pacejka MF-89, the EKF, the simbus, and a scipy-SLSQP MPC are all from-scratch implementations.

**What this plan deliberately does not do.** No Indian provisional patent filing inside the 8 weeks (downgraded to a W6 claims-map). No real OAuth/Supabase Auth flows. No background sync, FCM, biometric auth, or Bluetooth-OBD on Android. No PyTorch. No real CFD validation. No Mahindra/Tata-specific vehicle CSV (anchor on Argonne D3, present as "representative D-segment EV").

---

## 0. As-built inventory

5 commits on `main`. **All 3 subsystems implemented end-to-end. 102 pytest cases pass. Live WLTC pipeline runs. `make local` boots the full stack in <10 s.**

| Commit | Wave | Highlights |
|---|---|---|
| `1283bfd` | W1 scaffold | Repo skeleton; 132 files |
| `b2d1d7c` | Wave 1 | All 3 subsystems wired end-to-end; Pacejka MF-89 from scratch; 59 tests |
| `cae7384` | Wave 2 | Real drive-cycle CSVs; calibrated wear params (110.31 mg/km); AMPC distillation; FastAPI; 87 tests |
| `37fa8ae` | Wave 3 | React webapp (4 pages, real charts); Compose data layer + 4-corner UI; Streamlit dashboard; Vercel Edge Function; 92 tests |
| `e9ff921` | Wave 4 | **Fully-local pivot**: `make local`, FastAPI `/api/replay/<kind>`, Compose `LocalHttpTelemetryRepository`, three-mode auto-fallback; 102 tests |

Remaining work (W5–W8) is **integration / polish / cloud upgrades**, not subsystem implementation.

---

## 1. Repo structure (monorepo, greenfield)

See [`ARCHITECTURE.md`](ARCHITECTURE.md) §1 for the canonical tree.

---

## 2. Locked descope decisions

Wave 4 reduced R1 (40% budget overrun) materially by going local-first. The descope list reflects that.

### Critical-path descopes (locked from W1, never reopened)

| Cut | Reason |
|---|---|
| Compose: background sync, FCM, biometric auth, Bluetooth-OBD ingest | Mobile is a stub by user constraint |
| Compose: dark/light theme toggle | Material 3 dynamic colour is fine; one theme |
| Frontend: user accounts / multi-tenant | Demo uses anon key + single `pitch_demo` row (or local replay) |
| Frontend: settings page beyond a unit toggle | Not on the demo path |
| ML: PyTorch, deep RL, transformer Cd surrogate | Stack lock — XGBoost + 3-layer MLP only |
| MPC: hard 50 ms target on guaranteed CPUs | AMPC NN-distill OR do-mpc at 100 ms — **both shipped**, both credible |
| Tyre: thermal coupling, full Pacejka 2002, camber-flex | MF-89 is by lock |
| WheelRange: per-corner camera-derived road grade | Out — ingest grade from cycle |
| HiveMQ MQTT actually wired | Talking-point only |
| Indian provisional patent inside 8 weeks | Downgraded to W6 claims map |

### Moved to W7-W8 stretch (was W1-W4)

The pivot lifted these off the early weeks:

| Item | Was | Now |
|---|---|---|
| Supabase Free project + migrations applied | W1-A1.6 | W7-W8 stretch — `make local` works without it |
| Vercel deploy + custom domain | W6-B6.3 | W7-W8 stretch — local FastAPI's `/api/replay/<kind>` is functionally identical |
| **Android Studio install + APK build** | W1-B1.6 + W6-B6.2 | **W7-W8** — Compose code is committed; build/install is a finishing task, not a prereq |
| Remote git host (GitHub/GitLab/Bitbucket) + CI secrets push | W1-A1.7 | **handled by the team out-of-band** |
| HuggingFace Spaces model card | W5-A5.4 | W7-W8 stretch |
| Argonne D3 CSV downloads + ingest | W4-A4.4 | W5+ stretch (license-gated download) |

### Fallback ladder (if anything else slips)

1. Descope MIDC (use WLTC alone).
2. Drop the Range page to a single big number.
3. Ship Streamlit dashboard *only* (skip React build).
4. Ship the React dev-server build only (skip Vercel deploy).
5. Ship `make local` only (skip the React webapp).

---

## 3. Week-by-week ledger

See [`ROADMAP.md`](ROADMAP.md) for the executable per-week task ledger with hour budgets, owners, and dependencies. This PLAN is the immutable contract with the mentor.

| Week | Goal | Status |
|---|---|---|
| W1 | Greenfield to first heartbeat | ✅ done (commit 1283bfd) |
| W2 | RegenWear + drive cycles + FastAPI backend | ✅ done (b2d1d7c, cae7384) |
| W3 | AeroShutter MPC + AMPC + Cd surrogate + KPIs | ✅ done (b2d1d7c, cae7384) |
| W4 | WheelRange + integration + cycle anticipator | ✅ done (b2d1d7c, cae7384) |
| **Wave 4 (NEW)** | Fully-local pivot — `make local` boots the stack | ✅ done (e9ff921) |
| W5 | Argonne D3 + MIDC + replay polish + deck v1 | pending |
| W6 | Sizzle reel v1 + deck v2 + IP claims-map pass | pending |
| **W7** | **Cloud upgrades + Android Studio install + APK build** + dry-runs | pending |
| W8 | Freeze, ship, tag `v0.3.0-pitch` | pending |

**W7 is the Android Studio week.** Every Compose-build task that was deferred during the local-first weeks lands there:

- Install Android Studio Hedgehog + SDK 34 + Pixel 7 emulator (3h).
- `./gradlew :app:assembleDebug` succeeds (3h).
- APK installs on Pixel 7 emulator; 4-corner Status screen polls `make local` over `http://10.0.2.2:8000` and shows live values (5h).
- Release-signed APK + Vercel deploy (8h).

---

## 4. Critical files (the backbone)

See [`ARCHITECTURE.md`](ARCHITECTURE.md) §6.

---

## 5. Verification — Definition of Done for v0.3.0-pitch

The local-first path is the **primary** DoD; cloud + APK are stretch upgrades scheduled for W7-W8.

**5.1 Reproducibility — local-first (PRIMARY)**
- [x] On a clean Windows machine with Python 3.11+: `git clone <repo> && cd EV && uv sync --all-extras && make local` boots the full stack in < 60 s. ✅ verified Wave 4
- [x] `make local-health` returns 9 green checks (`/healthz`, 4 sections, 4 replay kinds). ✅ verified Wave 4
- [x] `python -m axiom_w.cli.run_demo --cycle wltc --vehicle 2020_tesla_model_3` runs the pipeline end-to-end without any external service. ✅ verified Wave 2

**5.2 Reproducibility — cloud (STRETCH, W7-W8)**
- [ ] `docker compose -f infra/docker-compose.demo.yml up demo` brings up sim + backend; `curl localhost:8000/healthz` returns `{"status":"ok"}` within 30 s.
- [ ] Vercel pitch-prod URL loads under 2 s on 4G; React status pill reads `live` (Supabase wired) or `replay` (`?replay=1`).

**5.3 Frontend**
- [x] Each of `/`, `/tyres`, `/aero`, `/range` renders with no TypeScript errors. ✅ verified Wave 3 (14 TS files transpile clean)
- [ ] Tickering verified on `make local`: a value on every page changes within 3 s of page-load. (W7)
- [ ] Replay-mode (`?replay=1`) plays the deterministic 90 s clip from `results/replay/`. (W7)
- [ ] Status pill correctly reads one of `live` / `replay` / `local` / `connecting` / `offline`. (W7)

**5.4 Mobile (W7-W8 stretch — Android Studio install lands W7)**
- [ ] Android Studio installed; `./gradlew :app:assembleDebug` succeeds.
- [ ] APK installs on Pixel 7 emulator (API 34).
- [ ] BottomNavBar shows Status / Range / Tips / Settings.
- [ ] **Status screen shows 4-corner tyre values updating without restart, polled from `make local`** at `http://10.0.2.2:8000`.
- [ ] APK signed with release key; `aapt dump badging` shows `versionName=0.3.0-pitch`.

**5.5 ML**
- [x] AMPC distillation model (`ml/models/ampc_mlp.pkl`) loads + predicts in <100 µs (warm cache). ✅ verified Wave 2
- [x] RegenWear params YAML (`axiom_w/regenwear/data/wear_params.yaml`) loads + cycle-mean lands at 110.31 mg/km. ✅ verified Wave 2
- [ ] (Stretch) HuggingFace Space accepts JSON request, returns Cd value < 200 ms median.
- [ ] (Stretch W3+) `ml/models/cd_xgb.json` loads with `xgboost.Booster`; held-out MAE ≤ 0.005.

**5.6 Validation**
- [x] [`docs/VALIDATION.md`](VALIDATION.md) framework in place; calibrated wear params land in JRC band. ✅ Wave 2
- [ ] (W5) Tesla Model 3 row with Argonne D3 WLTC energy MAPE < 8% — **needs the team to download the D3 CSV**.
- [ ] (W5 stretch) At least one additional vehicle row (Ioniq 5 or Leaf ePlus).

**5.7 Pitch artefacts (W6-W8)**
- [ ] `pitch/deck.pdf` exactly 12 pages; renders identically in Acrobat, Preview, Chrome PDF viewer.
- [ ] `pitch/sizzle/axiom-w-3min-1080p.mp4` plays in QuickTime + VLC; audio at -14 LUFS; runtime 2:50–3:10.
- [ ] [`DEMO_SCRIPT.md`](DEMO_SCRIPT.md) has a timestamped voiceover script matching MP4 within ±2 s per beat.

**5.8 Tests / hygiene**
- [x] **102 pytest cases pass** (was 87 in W2). ✅ Wave 4
- [x] Coverage ≥ 80% on `regenwear`, `aeroshutter`, `wheelrange`. ✅ Wave 1-2
- [x] 14 frontend TypeScript files transpile clean against `tsc`. ✅ Wave 3
- [ ] `ruff check .` clean. (W6 sweep)
- [ ] `pnpm test` (vitest) clean — needs `pnpm install` first run (W7).
- [ ] `./gradlew test` clean for `mobile/` — needs Android Studio install (W7).

**5.9 Release (W8)**
- [ ] Tag `v0.3.0-pitch` exists, signed, points at the freeze commit.
- [ ] Release artefact bundle (zip or remote-host release): `axiom-w-0.3.0-pitch.apk`, `deck.pdf`, `axiom-w-3min-1080p.mp4`, `sha256.txt`.

If any of **5.1** (local-first) fails, the build is not Done. If **5.4** (mobile) fails, the demo falls back to web-only — a stretch deliverable missed but not a blocker.

---

## 6. Risks

See [`RISKS.md`](RISKS.md) for the canonical risk register. Top-5 summary:

1. **R1** — Plan 3 is ~40% over budget → W1 descope list (locked, section 2).
2. **R2** — "Demo magic" trap (hardcoded values detected) → CI grep job, replay JSONL is real-model output.
3. **R3** — MPC fails 50 ms target → AMPC NN-distill fallback, 100 ms relaxed loop both in scope from W1.
4. **R4** — Supabase Free auto-pause → 6-day cron (any scheduler the team uses) + Pro for pitch week.
5. **R5** — No Mahindra/Tata vehicle in FASTSim → frame as "representative D-segment EV", Argonne D3 ground truth.

---

## 7. Communication & cadence

- **Daily standup:** 09:30 IST, 10 min; async OK if both interns posted in `#axiom-w-daily` Slack.
- **Weekly demo to mentor:** Friday 16:00 IST, 30 min; agenda in [`MENTOR_LOG.md`](MENTOR_LOG.md).
- **PR policy:** each PR touches at most one of {sim, backend, frontend, mobile, infra, docs}. PRs > 400 LOC get split. Same-day code review SLA.
- **Branch strategy:** `main` always green. `pitch/freeze` cut at W7-end; only takes pitch-blocking fixes after that. `v0.3.0-pitch` tag cut from `pitch/freeze`.

---

## 8. Pitch-day pre-mortem

- **Wi-Fi dies on stage** → already on replay mode; deterministic same payload; phone hotspot tested in W7.
- **Vercel deploy stale** → pitch-prod environment locked to a specific commit SHA, not "latest main". Late W7 push cannot break it.
- **APK won't install on venue's loaner phone** → pitch with Pixel emulator on Intern A's laptop as primary; real phone as bonus.
- **Exec asks for the underlying RLS code** → [`IP_NOTES.md`](IP_NOTES.md) claims map + show `axiom_w/wheelrange/rls_forgetting.py` directly. Citation comments already in file.
- **Exec asks "is this a real Mahindra eVerito?"** → R5 mitigation: *"We calibrated on open Argonne D3 ground truth so the methodology drops onto any OEM CSV. Yours, in particular, in a day."*

---

## 9. Open verification items

After the local-first pivot, most W1 prereqs collapsed. The remaining items split by week:

### Resolve before W7 (cloud-upgrade week)

1. Vercel Hobby vs Pro decision (R3) — Pro needed for actual pitch use ($20/mo). Skippable if `make local` is the demo path.
2. Supabase Free vs Pro decision (R4) — Free's 7-day auto-pause needs a 6-day cron; Pro for the pitch month is $25 of "pitch insurance". Skippable if cloud is descoped.
3. Mentor's preferred Friday standup format + Slack channel.

### Resolve before W7 (Android Studio week)

4. Pixel 7 (API 34) emulator profile — verify the team's machines have 8 GB+ free RAM.
5. Real phone available for B7 demo — optional; emulator is the primary path either way.

### IP track (resolve before any provisional filing)

6. Wheels India IP committee timeline — does the W6 claims-map suffice as the bridge?
7. Intern engagement-letter IP-assignment clause — confirmed in writing? (Section 68 deed needed if absent.)

### Already resolved by the local-first pivot

- ~~Demo Wi-Fi conditions~~ → not a constraint; `make local` works offline.
- ~~Supabase project provisioning before W4~~ → moved to W7-W8 stretch.
- ~~Android Studio install before W4 mid-checkpoint~~ → moved to W7.
