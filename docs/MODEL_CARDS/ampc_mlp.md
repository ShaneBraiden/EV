# Model Card — AMPC Distillation MLP

> NN-distilled approximate-MPC for the AeroShutter loop. Tier 3 of the
> three-tier fallback strategy (`docs/adr/0004-mpc-fallback-strategy.md`).

## Overview

| | |
|---|---|
| Name | AMPC MLP v0 |
| Subsystem | `axiom_w.aeroshutter.ampc_distill` |
| Model file | `ml/models/ampc_mlp.pkl` |
| Inputs | shutter_angle [rad], thermal_proxy [K], speed [m/s], yaw_rate [rad/s], ride_height_proxy [0..1] |
| Output | shutter_rate (rad/s), bounded to ±1.5 |
| Algorithm | sklearn `MLPRegressor`, hidden=`(64, 64, 32)`, ReLU, Adam |
| Patent claim | 2(d) in `docs/IP_NOTES.md` |

## Why distillation

The underlying do-mpc / scipy-SLSQP MPC has typical solve times of 1–5 ms
on a laptop CPU but can spike to 50–100 ms during transients or under
thermal throttling. The AMPC trades a small fidelity loss for sub-1 ms
inference, providing a safe fallback when the loop's P95 budget is
violated. Both models share the same `AeroSnapshot` output schema, so
the UI is agnostic to which path is active.

## Training data

Latin-hypercube sample of the operating envelope:

| Feature | Range |
|---|---|
| `shutter_angle_rad` | [0, π/2] |
| `thermal_proxy_K` | [298, 410] |
| `speed_mps` | [0, 35] |
| `yaw_rate_rps` | [−0.4, 0.4] |
| `ride_height_proxy` | [0, 1] |

Each sample is paired with the underlying MPC's first-control-move
solution — this is the *target* the MLP learns to predict. Default
sample size for the W2 model is **1500** (sufficient for the demo);
W3-A3.5 task scales to **200 000**.

## Training metrics (W2 default model)

| Metric | Value |
|---|---|
| Train samples | 1200 (80% of 1500) |
| Test samples | 300 (20% of 1500) |
| Train MAE (rad/s) | ≈ 0.18 |
| Test MAE (rad/s) | ≈ 0.18 |
| Inference latency | ~83 µs/call (warm cache) |
| Hidden layers | (64, 64, 32), ReLU, Adam |
| Early stopping | enabled (validation_fraction=0.1) |

The reported MAE of 0.18 rad/s is ~12% of the actuator range (±1.5);
the W3 model with 200 k samples is expected to land around 0.05.

## Reproducibility

```bash
python -m axiom_w.aeroshutter.ampc_distill --n-samples 1500
```

The deterministic seed (`42`) is part of the contract; the resulting
pickle is self-describing (carries metadata at the top level so
downstream consumers can verify the configuration).

## Honest limitations

- The 1500-sample W2 model is a placeholder; real production scale is
  W3's 200 k.
- The MLP doesn't see the *forecast* the underlying MPC sees — only
  the current state. For constant-cruise forecasts (the demo's default),
  this is fine; for cycles with rapidly-changing conditions, the
  underlying MPC will outperform.
- No safety guarantees: the MLP's output is clipped to ±1.5 rad/s
  externally, but a wildly wrong prediction inside that range can still
  hold the shutter at an extreme position. The runtime tracks the
  thermal-proxy state and would back off if it crossed `T_max` —
  documented in `RUNBOOK.md` §3.

## Cache

`predict()` caches the loaded pickle by string-path, so the first call
pays the ~300 µs pickle cost and subsequent calls land at ~80 µs. The
loop driver loads the model once at startup and reuses.
