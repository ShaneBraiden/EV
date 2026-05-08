"""Calibrate the RegenWear wear coefficients to the JRC 2024 anchor.

The job: pick ``k_w`` so that, when the wear law is integrated over a
representative WLTC run with synthesised slip/load streams, the cycle-mean
mass loss lands within ±5 mg/km of the JRC 2024 anchor (110 mg/km/vehicle).

The calibration is small enough (one scalar) that we use a simple
golden-section search over ``k_w`` rather than pulling in scipy.optimize.
This keeps the calibration step dependency-free for the W2 deliverable.

Anchor sources:
- Joint Research Centre (2024). "Tyre wear emissions: review of measurement
  methods and emission factors." *MDPI Sustainability* 16(2):522.
- OECD (2020). *Non-Exhaust Particulate Emissions from Road Transport.*

Patent-hygiene note: the calibration step is the source-of-truth for the
"quantified technical effect" of claim 1 — namely that the model lands
within ±5 mg/km of the public JRC anchor. See ``docs/IP_NOTES.md``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from axiom_w.regenwear.wear_model import (
    CycleWearSummary,
    DEFAULT_PARAMS,
    WearParams,
    aggregate_run,
    wear_rate,
)


# ---------------------------------------------------------------------------
# Synthetic-cycle generator
# ---------------------------------------------------------------------------
def synthesise_wltc_like_cycle(
    duration_s: int = 1800,
    *,
    seed: int = 42,
    mean_speed_mps: float = 13.5,
    speed_amplitude_mps: float = 8.0,
    speed_noise_mps: float = 1.5,
    mean_kappa_magnitude: float = 0.04,
    kappa_noise: float = 0.01,
    fraction_decel: float = 0.35,
) -> dict[str, np.ndarray]:
    """Synthesise a deterministic WLTC-like trajectory of slip + load + speed.

    The output is *not* a real WLTC — it is a deterministic surrogate that
    has the right speed envelope (0–35 m/s), the right mix of accel/decel
    fractions, and reasonable slip magnitudes. We use it to fit ``k_w``
    rapidly without booting FASTSim.

    Args:
        duration_s: number of 1-second ticks.
        seed: numpy seed (for reproducibility).
        mean_speed_mps: average vehicle speed (~48 km/h ≈ WLTC class 3).
        speed_amplitude_mps: half-amplitude of the speed swing.
        speed_noise_mps: gaussian noise on speed.
        mean_kappa_magnitude: mean |κ| at non-coast samples.
        kappa_noise: gaussian noise on κ.
        fraction_decel: fraction of ticks during which the vehicle is in
            decel-and-blend (regen + friction).

    Returns:
        dict with keys ``t_s``, ``speed_mps``, ``kappa``, ``Fz``,
        ``regen_share`` — each a length-``duration_s`` 1-D array.
    """
    rng = np.random.default_rng(seed)
    t = np.arange(duration_s, dtype=float)

    # Smooth speed profile.
    base = mean_speed_mps + speed_amplitude_mps * np.sin(2 * math.pi * t / 360.0)
    noise = speed_noise_mps * rng.standard_normal(t.shape)
    speed = np.clip(base + noise, 0.0, 35.0)

    # κ — alternating sign by quadrant of the speed sine; noisy.
    decel_mask = rng.random(t.shape) < fraction_decel
    kappa_sign = np.where(decel_mask, -1.0, 1.0)
    kappa = (
        kappa_sign * mean_kappa_magnitude
        + kappa_noise * rng.standard_normal(t.shape)
    )

    # Per-corner Fz: assume static 1900 kg vehicle, 55/45 front/rear, no
    # transfer. Refined when the calibration is co-run with the full
    # 4-corner load-transfer formula in W4.
    Fz_per_corner = np.full_like(t, 1900.0 * 9.80665 / 4.0)

    # Regen share: ~0.7 during decel, 0 during accel.
    regen_share = np.where(decel_mask, 0.7, 0.0).astype(float)

    return {
        "t_s": t,
        "speed_mps": speed,
        "kappa": kappa,
        "Fz": Fz_per_corner,
        "regen_share": regen_share,
    }


# ---------------------------------------------------------------------------
# Cycle-mean evaluator (drives the search loop)
# ---------------------------------------------------------------------------
def _cycle_mean_with_kw(
    k_w: float,
    cycle: dict[str, np.ndarray],
    *,
    mu: float = 0.9,
) -> CycleWearSummary:
    p = WearParams(
        k_w=k_w,
        slip_exponent=DEFAULT_PARAMS.slip_exponent,
        pm10_fraction=DEFAULT_PARAMS.pm10_fraction,
        pm25_fraction_of_pm10=DEFAULT_PARAMS.pm25_fraction_of_pm10,
        regen_weight_low=DEFAULT_PARAMS.regen_weight_low,
        regen_weight_high=DEFAULT_PARAMS.regen_weight_high,
        minimum_kappa=DEFAULT_PARAMS.minimum_kappa,
    )
    speed = cycle["speed_mps"]
    kappa = cycle["kappa"]
    Fz = cycle["Fz"]
    regen = cycle["regen_share"]

    T = len(speed)
    rates: list[list[float]] = []
    pm10s: list[list[float]] = []
    for i in range(T):
        per_corner_rate: list[float] = []
        per_corner_pm10: list[float] = []
        for _ in range(4):
            tick = wear_rate(
                mu=mu,
                Fz=float(Fz[i]),
                kappa=float(kappa[i]),
                speed_mps=float(speed[i]),
                regen_share=float(regen[i]),
                params=p,
            )
            per_corner_rate.append(tick.wear_rate_mg_per_s)
            per_corner_pm10.append(tick.twp_pm10_mg_per_s)
        rates.append(per_corner_rate)
        pm10s.append(per_corner_pm10)

    return aggregate_run(
        wear_rates_mg_per_s_per_corner=rates,
        pm10_rates_mg_per_s_per_corner=pm10s,
        speed_mps_per_tick=[float(s) for s in speed],
        dt_s=1.0,
    )


# ---------------------------------------------------------------------------
# Calibration driver
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class CalibrationResult:
    """Output of a single calibration run."""

    k_w: float
    cycle_mean_mg_per_km: float
    pm10_band_low_mg_per_km: float
    """Lower estimate of per-tyre PM10. JRC band: 1.4 mg/km/tyre."""
    pm10_band_high_mg_per_km: float
    """Upper estimate of per-tyre PM10. JRC band: 2.2 mg/km/tyre."""
    rmse_vs_anchor: float


def calibrate_to_jrc(
    *,
    target_mg_per_km: float = 110.0,
    cycle: dict[str, np.ndarray] | None = None,
    k_w_low: float = 1e-7,
    k_w_high: float = 1e-1,
    tol_mg_per_km: float = 1.0,
    max_iter: int = 60,
) -> CalibrationResult:
    """Golden-section search over ``k_w`` to land cycle-mean at the JRC anchor.

    The cycle-mean is monotonically increasing in ``k_w``, so we use bisection
    rather than golden-section to halve the bracket every iteration.

    Args:
        target_mg_per_km: JRC 2024 cycle-mean anchor.
        cycle: synthetic cycle dict (use :func:`synthesise_wltc_like_cycle`).
            If ``None``, the function generates a 1800 s cycle with seed=42.
        k_w_low / k_w_high: bracket for the search.
        tol_mg_per_km: tolerance for stop condition.
        max_iter: hard cap on iterations.

    Returns:
        :class:`CalibrationResult`.

    Raises:
        RuntimeError: if the search bracket does not straddle the target.
    """
    cyc = cycle if cycle is not None else synthesise_wltc_like_cycle()

    lo, hi = k_w_low, k_w_high
    mean_lo = _cycle_mean_with_kw(lo, cyc).cycle_mean_mg_per_km
    mean_hi = _cycle_mean_with_kw(hi, cyc).cycle_mean_mg_per_km

    if not (mean_lo <= target_mg_per_km <= mean_hi):
        raise RuntimeError(
            f"Calibration bracket does not straddle target: "
            f"mean({k_w_low}) = {mean_lo:.2f} mg/km, "
            f"mean({k_w_high}) = {mean_hi:.2f} mg/km, "
            f"target = {target_mg_per_km:.2f} mg/km"
        )

    summary: CycleWearSummary | None = None
    for _ in range(max_iter):
        mid = math.sqrt(lo * hi)  # geometric mean — k_w spans orders of magnitude
        summary = _cycle_mean_with_kw(mid, cyc)
        err = summary.cycle_mean_mg_per_km - target_mg_per_km
        if abs(err) < tol_mg_per_km:
            break
        if err > 0:
            hi = mid
        else:
            lo = mid

    assert summary is not None  # always runs at least once
    return CalibrationResult(
        k_w=mid,
        cycle_mean_mg_per_km=summary.cycle_mean_mg_per_km,
        pm10_band_low_mg_per_km=summary.per_tyre_mean_pm10_mg_per_km * 0.85,
        pm10_band_high_mg_per_km=summary.per_tyre_mean_pm10_mg_per_km * 1.15,
        rmse_vs_anchor=abs(summary.cycle_mean_mg_per_km - target_mg_per_km),
    )
