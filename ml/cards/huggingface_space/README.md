---
title: AXIOM-W Cd Surrogate
emoji: 🛞
colorFrom: gray
colorTo: emerald
sdk: gradio
sdk_version: "4.44.0"
app_file: app.py
pinned: false
license: other
---

# AXIOM-W Cd Surrogate

> **Status (W1):** placeholder. Real Gradio app + model card published in
> W5-A5.4 (6 h).

A learned drag-coefficient surrogate over (vehicle speed, yaw rate, ride-
height proxy, shutter angle) for the AXIOM-W AeroShutter MPC.

## Inputs

| Field | Range | Units |
|---|---|---|
| `speed_mps` | 0–60 | m/s |
| `yaw_rate_rps` | -0.3 — 0.3 | rad/s |
| `ride_height_proxy` | 0–1 | — |
| `shutter_angle_rad` | 0–π/2 | rad (0 = open, π/2 = closed) |

## Output

`Cd` ∈ approximately [0.20, 0.28].

## Training

Synthetic dataset of ~50 k rows generated around the analytical AGS
surrogate (SAE 2019); XGBoost regressor trained with 80/20 split. Held-out
MAE target ≤ 0.005.

The training data and the underlying analytical form are documented in
[`docs/MODEL_CARDS/cd_xgb.md`](../../docs/MODEL_CARDS/cd_xgb.md) (lands W3).

## Honest limitations

- This is a *surrogate* over published analytical theory, not a CFD or
  wind-tunnel result on a wheel-cover prototype.
- Extrapolation outside the documented input ranges is undefined.
- The surrogate is informative, not safety-rated.

## Licence

Proprietary; © 2026 Wheels India Limited.

## Contact

ip@wheelsindia.com
