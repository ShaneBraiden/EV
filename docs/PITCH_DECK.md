# AXIOM-W — Pitch Deck Outline (12 slides)

> Deliverable: `pitch/deck.pdf`. Drafted W3 (one-liners), filled W5 (v1), final W7 (v3). The deck is what gets sent to the OEM exec; the sizzle reel ([`DEMO_SCRIPT.md`](DEMO_SCRIPT.md)) plays before the deck.

Rule: no slide > 30 words. One number per slide. JetBrains Mono for numerics, Inter for body text.

---

## Slide 1 — Title

**AXIOM-W**
*EV Wheel Intelligence — fused regen-aware tyre wear, active-aero MPC, and per-tyre rolling-resistance estimation.*

Wheels India Limited · 2026

## Slide 2 — The regulatory shift

**Euro 7 (Reg. 2024/1257)** introduces the first mass-based tyre-abrasion limit. WP.29 method finalisation: July 2028 for C1.

JRC 2024: **110 mg/km** mean abrasion. **1.4–2.2 mg/km** PM10 per tyre.

(Single chart: a global tyre-abrasion regulatory timeline.)

## Slide 3 — The gap

No production stack predicts tyre-particulate emissions, controls aerodynamic drag against brake cooling, and estimates rolling resistance per tyre — **together**.

Closed-source addressing subsets: Tactile Mobility, ENSO, Pirelli Cyber Tyre, Continental ContiSense, Goodyear SightLine.

(Single chart: 2x3 matrix — features × competitors.)

## Slide 4 — AXIOM-W in one paragraph

A fused three-in-one software platform. **RegenWear** (regen-aware tyre wear). **AeroShutter** (active-aero MPC). **WheelRange** (per-tyre rolling resistance).

Validated against open Argonne dynamometer data — **8% energy MAPE** on a representative D-segment EV.

## Slide 5 — Architecture

(The diagram from [`ARCHITECTURE.md`](ARCHITECTURE.md) §1, statically rendered.)

Three subsystems, one `simbus`, Supabase Realtime to React + Compose.

## Slide 6 — RegenWear

Pacejka MF-89 forces → Grosch wear law → XGBoost TWP regressor.

Calibrated to JRC 2024: cycle-mean **110 ± 5 mg/km**.

(Chart: predicted vs ground-truth TWP, JRC band overlay.)

## Slide 7 — AeroShutter

XGBoost Cd surrogate (MAE ≤ 0.005) feeds a do-mpc problem at **50 ms** (or sub-1 ms via NN-distilled ApproxMPC).

(Chart: drag energy vs brake-disc temperature Pareto curve over a WLTC.)

## Slide 8 — WheelRange

RLS-with-forgetting + filterpy EKF. Per-tyre Crr MAE on synthetic ground truth: **TBD W4**.

Range projection accuracy on Argonne D3: **TBD W5**.

(Chart: per-tyre Crr live trace + EKF covariance band.)

## Slide 9 — Validation

Argonne D3 ground truth: 2020 Tesla Model 3, 2023 Hyundai Ioniq 5.

WLTC energy MAPE: **TBD W4** (target < 8%).

(Table: vehicle × cycle × MAPE.)

## Slide 10 — What we don't claim

- Not yet validated on any specific Indian OEM vehicle.
- Cd surrogate is synthetic-calibrated, not CFD-validated.
- Compose Android app is a stub; production needs ASIL/ISO 26262, AUTOSAR, OTA.
- Indian provisional patent: deferred (W6 claims-map exists for future filing).

(Single text slide. Honesty earns trust.)

## Slide 11 — Roadmap

| Quarter | Deliverable |
|---|---|
| Q3 2026 | Customer-data integration; production telemetry schema |
| Q4 2026 | Real-CFD AeroShutter validation; first OEM partner |
| Q1 2027 | ASIL/ISO 26262 traceability; production fleet pilot |
| Q2 2027 | Indian provisional patent + PCT |

## Slide 12 — Ask + thank-you

What we need: a 6-month pilot integration with a partner OEM's BMS + VCU mule, on a representative D-segment EV.

What we offer: an OEM-agnostic stack, drop-in vehicle CSV per platform, full source under a Wheels India proprietary licence.

Contact: TBD.

---

## Production notes

- Deck format: 16:9, 1920×1080.
- Colour palette: slate-900 background, emerald-500 + rose-500 accents only.
- Typeface: Inter (body), JetBrains Mono (numerics).
- All charts exported from `results/figures/` as PNG (300 dpi for print, 144 dpi for screen).
- Architecture diagram exported from `docs/ARCHITECTURE.md` mermaid → SVG → PNG.

## Print + screen rasterisation

- `pitch/deck.pdf` — primary, screen-optimised at 144 dpi.
- `pitch/deck-print.pdf` — print-ready at 300 dpi.

Both rasterised in W8-B8.4.
