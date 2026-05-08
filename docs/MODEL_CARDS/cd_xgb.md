# Model Card — Cd Surrogate

> Drag-coefficient surrogate over (vehicle speed, yaw rate, ride-height
> proxy, shutter angle). Used inside the AeroShutter MPC.

## Overview

| | |
|---|---|
| Name | Cd Surrogate v0 (analytical) |
| Subsystem | `axiom_w.aeroshutter.cd_surrogate` |
| Inputs | speed [m/s], yaw rate [rad/s], ride-height proxy [0..1], shutter angle [rad] |
| Output | predicted Cd, dimensionless |
| Algorithm | analytical closed form derived from active-grille-shutter (AGS) literature |
| Patent claim | 2(a) in `docs/IP_NOTES.md` |
| Honest scope | calibrated against analytical AGS theory, not real CFD or wind-tunnel measurements |

## Two paths

The module exposes two entry points:

1. **`predict_analytical(x)`** — closed-form, dependency-free. Always
   available. Used as the W3 baseline and as the demo fallback when a
   trained XGBoost model is missing.
2. **`predict(model_path, x)`** — loads `ml/models/cd_xgb.json` if present
   and returns its prediction; falls back to `predict_analytical` otherwise.

The W3-A3.1 task is to train the XGBoost model on a 50 k-row synthetic
dataset around the analytical surrogate; until then, the analytical path
is the live one.

## Analytical form

    Cd(θ, v, yaw, ride_height)
        = Cd_baseline_open
        + yaw_penalty · tanh(2 · |yaw_rate|)
        + ride_height_penalty · (1 − ride_height_proxy)
        − ΔCd_max · (1 − f_leak) · sin²(θ) · g(v)

where:
- `Cd_baseline_open = 0.232` — open-shutter baseline.
- `ΔCd_max = 0.008` — full-open → full-closed reduction at the speed
  sigmoid's high end. From SAE 2019 (Kuthada et al.) for AGS.
- `f_leak = 0.10` — leakage fraction. From FKFS Stuttgart Part 2.
- `g(v) = 1 / (1 + exp(−0.4 · (v − 12)))` — sigmoid; the shutter has
  little drag effect below 12 m/s.
- `yaw_penalty = 0.04` — straight-line yaw rate adds drag.
- `ride_height_penalty = 0.005` — low ride-height proxy → underbody flow
  disturbance.

Output is floored at `Cd ≥ 0.18`.

## Calibration anchors

| Anchor | Source |
|---|---|
| `ΔCd_max ≈ 0.008` | SAE 2019-01-0660 (Kuthada / Wiedemann / Wickern) |
| `f_leak ≈ 0.10` | FKFS Stuttgart Part 2 |
| Closed-shutter cuts CO₂ ≈ 2% | Standard Motor Products |
| Speed-sigmoid threshold ≈ 12 m/s | AGS literature consensus |

## Honest limitations

- Surrogate is calibrated against published analytical theory, not against
  CFD or wind-tunnel data on a wheel-cover prototype.
- Extrapolation outside the documented input ranges
  (`speed ∈ [0, 35] m/s`, `yaw_rate ∈ [−0.4, 0.4] rad/s`,
  `ride_height_proxy ∈ [0, 1]`, `shutter_angle ∈ [0, π/2]`) is
  undefined; the floor at 0.18 catches obvious overshoots.
- The yaw and ride-height penalties are coarse (additive constants); a
  W4 task is to refit with cross-coupled terms.

## Reproducibility

Results are deterministic — there's no randomness. The only path that
needs reproduction is the W3 XGBoost training, which uses the
deterministic-seed Latin-hypercube sample documented in
`axiom_w/aeroshutter/ampc_distill.py::_sample_envelope`.

## Future work

- W3-A3.1: train the XGBoost surrogate on 50 k synthetic rows; target
  MAE ≤ 0.005.
- W4-A4.4: cross-validate against real CFD or wind-tunnel sweeps if a
  partner OEM provides access (out-of-scope for v0.3.0-pitch).
