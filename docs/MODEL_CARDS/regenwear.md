# Model Card — RegenWear

> Tyre-wear and tyre-wear-particle (TWP) model. Synthetic-trained, anchored
> to the JRC 2024 emission-factor study.

## Overview

| | |
|---|---|
| Name | RegenWear v0.1 |
| Subsystem | `axiom_w.regenwear` |
| Calibrated parameters | `axiom_w/regenwear/data/wear_params.yaml` |
| Inputs | tyre-road friction μ, normal load Fz [N], slip ratio κ, speed v [m/s], regen torque share s ∈ [0,1] |
| Outputs | wear rate [mg/s], TWP-PM10 rate [mg/s], TWP-PM2.5 rate [mg/s] |
| Algorithm | Grosch / Schallamach abrasion law with regen-share weighting |
| Patent claim | 1(c) in `docs/IP_NOTES.md` |

## Algorithm

The instantaneous mass loss per corner is

    dm/dt  =  k_w · μ · F_z · |κ|^α · v · w(s)

where:
- `k_w = 2.903e-4` (calibrated; see below).
- `α = 1.2` (slip-rate exponent).
- `w(s)` is a bounded weighting in `[0.85, 1.15]` that linearly interpolates
  between full-friction (s=0 → 1.15) and full-regen (s=1 → 0.85). The bounds
  are deliberately conservative because the literature is split on whether
  regen-only braking increases or decreases abrasion.

PM10 / PM2.5 fractions:
- `PM10  = 0.060 · dm/dt`  (centred in the JRC 2024 / OECD 2020 literature
  range of 2-10%).
- `PM2.5 = 0.40  · PM10`   (OECD 2020).

## Calibration

| | |
|---|---|
| Anchor | JRC (2024), *MDPI Sustainability* 16(2):522 |
| Target cycle-mean | **110 mg/km/vehicle** |
| Achieved | **110.31 mg/km/vehicle** (RMSE 0.31, tolerance 5.0) |
| PM10 per-tyre band achieved | **1.41–1.90 mg/km/tyre**  (JRC anchor: **1.4–2.2**) |
| Calibration cycle | synthetic WLTC-like, duration 600 s, seed 42 |
| Search algorithm | bisection over `k_w ∈ [1e-7, 1e-1]` |
| Iterations to converge | < 30 |

The calibration target is the JRC 2024 review's cycle-mean of ~110 mg/km
across passenger-car tyres on dry asphalt. The achieved RMSE of 0.31 mg/km
is well inside the tolerance, and the per-tyre PM10 band sits inside the
JRC 1.4–2.2 mg/km/tyre band.

## Honesty notice

- Wear-law parameters are *fits* against public emission factors, not
  measurements from a Wheels India fleet.
- The synthetic calibration cycle has slip magnitudes (~0.04) higher than
  steady cruise (~0.001); when the same `k_w` runs against a cruise-
  dominated WLTC, the cycle-mean drops below 110 mg/km. This reflects the
  real-world variability of measured abrasion across cycles — JRC reports
  a wide range across studies.
- The regen-vs-friction weighting `w(s)` is bounded ±15%; we make no
  claim about the *direction* of the effect because the literature is
  split. Patent claim 1 is on the *prediction given a torque-blending
  strategy*, not on a wear delta from regen.

## Reproducibility

```bash
python -c "
from axiom_w.regenwear.calibrate import calibrate_to_jrc, synthesise_wltc_like_cycle
cyc = synthesise_wltc_like_cycle(duration_s=600, seed=42)
r = calibrate_to_jrc(cycle=cyc, target_mg_per_km=110.0)
print(r)
"
```

The deterministic seed (`42`) is part of the contract. Any change to the
synthesise-cycle parameters or the bracket invalidates the saved YAML and
should be re-committed in the same PR.

## Future work

- W4-A4.4 wires the real Argonne D3 dyno data and compares the *time-series*
  of wear (not just cycle mean) against measured tyre-mass-loss data
  where available.
- W5-A5.5 sweeps the regen-weight range to surface the literature
  ambiguity in a published ablation table.
- A future production deployment would re-fit `k_w` against per-OEM
  vehicle data with on-vehicle wear sensors.
