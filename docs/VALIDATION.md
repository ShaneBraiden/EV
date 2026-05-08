# AXIOM-W — Validation Report

> Sim-vs-ground-truth comparison. Filled progressively; locked in W8.

## 1. Vehicles validated

| Vehicle | Source | Cycle | Energy MAPE | Status |
|---|---|---|---|---|
| 2020 Tesla Model 3 (75 kWh) | Argonne D3 | WLTC | TBD (target < 8%) | W4 |
| 2020 Tesla Model 3 (75 kWh) | Argonne D3 | UDDS | TBD | W4 stretch |
| 2023 Hyundai Ioniq 5 | Argonne D3 | WLTC | TBD | W5 |
| 2019 Nissan Leaf ePlus | Argonne D3 | WLTC | TBD | W5 stretch |

## 2. Subsystem validation

### 2.1 RegenWear

| Metric | Target | Achieved | Cycle |
|---|---|---|---|
| Cycle-mean wear | 110 ± 5 mg/km | TBD | WLTC |
| PM10 fraction per tyre | 1.4–2.2 mg/km | TBD | WLTC |
| Held-out R² | ≥ 0.85 | TBD | All cycles |

Source of truth anchor: JRC 2024 review (MDPI Sustainability 16(2):522).

### 2.2 AeroShutter

| Metric | Target | Achieved |
|---|---|---|
| Cd surrogate MAE | ≤ 0.005 | TBD |
| MPC P95 solve time | ≤ 50 ms (or 100 ms fallback) | TBD |
| Solver-fail rate | < 2% | TBD |
| Drag-energy delta vs open-shutter baseline | TBD | TBD |

Source-of-truth anchor: Active-grille-shutter literature (SAE 2019).

### 2.3 WheelRange

| Metric | Target | Achieved |
|---|---|---|
| Per-axle Crr MAE on synthetic GT | TBD | TBD |
| Per-tyre Crr MAE on synthetic GT | TBD | TBD |
| Range km projection accuracy | TBD | TBD |

Source-of-truth anchor: Vahidi (2005), filterpy reference results.

## 3. Reproducibility

Each row above is reproducible by:

```bash
make replay        # generates the deterministic 90 s JSONL
make sim-wltc      # runs the full WLTC pipeline
make figures       # regenerates all charts in results/figures/
```

Commit hashes for each reported number live in `results/tables/<metric>.csv` alongside the metric value.

## 4. Honest limitations

- All numbers are simulated against open dyno ground truth; no on-vehicle road tests.
- The Cd surrogate is calibrated against analytical AGS theory, not CFD.
- The synthetic data generator for RegenWear assumes JRC mean is correct on average; per-scenario error is unbounded.
- Per-tyre Crr disaggregation uses simulated load-transfer rather than real IMU/suspension-travel sensors.
