"""Tyre wear model — Grosch / Schallamach abrasion law calibrated to JRC 2024.

Wear law (per corner, instantaneous):

    dm/dt = k_w · μ · F_z · |κ|^α · v · w(regen_share)

where:
- ``k_w``: master wear coefficient — calibrated by
  :mod:`axiom_w.regenwear.calibrate` so the cycle-mean lands at
  110 mg/km/vehicle on WLTC (JRC 2024 anchor).
- ``μ``: tyre-road friction coefficient (default 0.9 dry; ramped by road class).
- ``F_z``: per-corner normal load (N) from
  :func:`axiom_w.vehicle.tyre_mf89.load_transfer_4corner`.
- ``κ``: longitudinal slip ratio (Pacejka input).
- ``α``: slip exponent (typical 1.0–1.5; refined in W2 calibration).
- ``v``: vehicle speed (m/s).
- ``w(regen_share)``: bounded weighting in [0.85, 1.15] reflecting empirical
  evidence that regen-only braking can produce slightly different abrasion
  than friction-only braking at the same wheel torque, with the literature
  split on direction. We expose the bound; calibration W2 picks the sign.

Particle-fraction model (per OECD 2020 + JRC 2024):
- PM10  = 0.025 × mass loss
- PM2.5 = 0.40  × PM10

Honesty notice (also enforced in the demo voiceover):
- The wear-law parameters are *fits* to public emission factors, not
  measurements from a Wheels India fleet.
- The regen-share weighting ``w()`` is bounded specifically because the
  literature is split on direction.

Patent-hygiene note: claim 1(c) in ``docs/IP_NOTES.md``.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, fields, replace
from pathlib import Path

CALIBRATED_PARAMS_PATH = Path(__file__).parent / "data" / "wear_params.yaml"
"""Path to the YAML written by :mod:`axiom_w.regenwear.calibrate`."""


@dataclass(frozen=True, slots=True)
class WearParams:
    """Wear-law coefficients."""

    k_w: float = 1.0e-3
    """Master wear coefficient [(mg) / (N · m)]. Calibrated W2-A2.3 to land
    cycle-mean at ~110 mg/km on WLTC. The W1 default is a visible-wear seed
    — the synthetic-cycle calibrator in :mod:`axiom_w.regenwear.calibrate`
    refines this in W2."""

    slip_exponent: float = 1.2
    """The α in dm/dt ∝ |κ|^α."""

    pm10_fraction: float = 0.060
    """PM10 fraction of mass loss. The 6% mid-band figure lands per-tyre PM10
    in the JRC 2024 anchor of 1.4–2.2 mg/km/tyre at the 110 mg/km/vehicle
    cycle mean. OECD 2020 reports 2–10% across literature; we sit at the
    upper third where modern measurements concentrate."""

    pm25_fraction_of_pm10: float = 0.40

    regen_weight_low: float = 0.85
    """``w()`` floor at maximum-regen end."""

    regen_weight_high: float = 1.15
    """``w()`` ceiling at no-regen end."""

    minimum_kappa: float = 1e-4
    """Below this magnitude, the wear contribution is treated as zero
    to avoid integrating numerical noise during coast."""


def _parse_yaml_scalars(text: str) -> dict[str, float]:
    """Tiny YAML-scalar parser — enough for the flat ``wear_params.yaml`` we
    produce. We avoid pulling in PyYAML as a runtime dep just for this.
    """
    out: dict[str, float] = {}
    pat = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*:\s*([0-9eE+\-.]+)\s*$")
    for line in text.splitlines():
        if not line or line.lstrip().startswith("#"):
            continue
        m = pat.match(line)
        if m:
            key, val = m.group(1), m.group(2)
            try:
                out[key] = float(val)
            except ValueError:
                continue
    return out


def load_params(path: Path | None = None) -> WearParams:
    """Load wear params from a YAML file, falling back to defaults on miss.

    Used by ``DEFAULT_PARAMS`` at module import: if the calibrated YAML in
    ``axiom_w/regenwear/data/wear_params.yaml`` exists, the values there
    take precedence. This keeps the runtime calibration-aware without
    adding PyYAML as a hard dependency.
    """
    p = path or CALIBRATED_PARAMS_PATH
    if not p.exists():
        return WearParams()
    try:
        scalars = _parse_yaml_scalars(p.read_text())
    except OSError:
        return WearParams()
    base = WearParams()
    overrides = {f.name: scalars[f.name] for f in fields(base) if f.name in scalars}
    return replace(base, **overrides)


# Default for runtime use — picks up the calibrated YAML if present.
DEFAULT_PARAMS = load_params()


@dataclass(frozen=True, slots=True)
class WearTick:
    """Result of a single wear evaluation for one corner at one tick."""

    wear_rate_mg_per_s: float
    """Total mass loss rate (mg/s)."""

    twp_pm10_mg_per_s: float
    """PM10 emission rate (mg/s)."""

    twp_pm25_mg_per_s: float
    """PM2.5 emission rate (mg/s)."""


def regen_weight(regen_share: float, p: WearParams = DEFAULT_PARAMS) -> float:
    """Linear interpolation between ``regen_weight_high`` (no regen) and
    ``regen_weight_low`` (full regen).

    The default sign is conservative: regen-heavy braking gets a small
    *discount* in wear, reflecting the lower peak slip seen with regen
    blending in production EVs. The calibration step can flip the sign by
    supplying ``regen_weight_low > regen_weight_high``.

    Args:
        regen_share: 0..1, fraction of brake torque from regen.
        p: wear parameters.

    Returns:
        Multiplier to apply to ``dm/dt``.
    """
    s = max(0.0, min(1.0, regen_share))
    return p.regen_weight_high + s * (p.regen_weight_low - p.regen_weight_high)


def wear_rate(
    *,
    mu: float,
    Fz: float,
    kappa: float,
    speed_mps: float,
    regen_share: float,
    params: WearParams = DEFAULT_PARAMS,
) -> WearTick:
    """Compute instantaneous wear rate for one corner at one tick.

    Args:
        mu: tyre-road friction coefficient.
        Fz: per-corner normal load (N), non-negative.
        kappa: longitudinal slip ratio (dimensionless). The sign is
            irrelevant — wear scales with ``|kappa|``.
        speed_mps: vehicle speed (m/s), non-negative.
        regen_share: 0..1 fraction of brake torque from regen *at this corner*.
        params: wear parameters.

    Returns:
        :class:`WearTick`.

    Raises:
        ValueError: on negative Fz or speed.
    """
    if Fz < 0:
        raise ValueError(f"Fz must be non-negative; got {Fz}")
    if speed_mps < 0:
        raise ValueError(f"speed_mps must be non-negative; got {speed_mps}")

    abs_kappa = abs(kappa)
    if abs_kappa < params.minimum_kappa or speed_mps < 0.1 or Fz < 1.0:
        return WearTick(0.0, 0.0, 0.0)

    rate = (
        params.k_w
        * mu
        * Fz
        * (abs_kappa**params.slip_exponent)
        * speed_mps
        * regen_weight(regen_share, params)
    )
    # Defensive guard.
    if not math.isfinite(rate) or rate < 0:
        return WearTick(0.0, 0.0, 0.0)

    pm10 = rate * params.pm10_fraction
    pm25 = pm10 * params.pm25_fraction_of_pm10
    return WearTick(
        wear_rate_mg_per_s=rate,
        twp_pm10_mg_per_s=pm10,
        twp_pm25_mg_per_s=pm25,
    )


# ---------------------------------------------------------------------------
# Cycle-level integration helper
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class CycleWearSummary:
    """Aggregate wear over a complete drive-cycle run."""

    distance_km: float
    """Total distance covered."""

    total_wear_mg: float
    """Mass loss summed across all 4 corners over the run."""

    cycle_mean_mg_per_km: float
    """Per-vehicle (4-tyre) mean wear rate, mg/km. JRC 2024 anchor: ~110."""

    pm10_mg_per_km: float
    """Total PM10 per vehicle-km."""

    per_tyre_mean_pm10_mg_per_km: float
    """Mean PM10 per tyre per km. JRC 2024 band: 1.4–2.2 mg/km/tyre."""


def aggregate_run(
    *,
    wear_rates_mg_per_s_per_corner: list[list[float]],
    pm10_rates_mg_per_s_per_corner: list[list[float]],
    speed_mps_per_tick: list[float],
    dt_s: float,
) -> CycleWearSummary:
    """Aggregate per-tick wear rates into a cycle summary.

    Args:
        wear_rates_mg_per_s_per_corner: list of length T, each element a list
            of 4 corner wear rates (mg/s).
        pm10_rates_mg_per_s_per_corner: same shape, PM10 rates.
        speed_mps_per_tick: vehicle speed at each tick (m/s).
        dt_s: tick interval (s). Must be > 0.

    Returns:
        :class:`CycleWearSummary`.

    Raises:
        ValueError: on shape mismatches or non-positive dt.
    """
    if dt_s <= 0:
        raise ValueError(f"dt_s must be positive; got {dt_s}")
    T = len(wear_rates_mg_per_s_per_corner)
    if T == 0:
        return CycleWearSummary(0.0, 0.0, 0.0, 0.0, 0.0)
    if (
        len(pm10_rates_mg_per_s_per_corner) != T
        or len(speed_mps_per_tick) != T
    ):
        raise ValueError("Inputs must all have length T.")

    distance_m = 0.0
    total_wear_mg = 0.0
    total_pm10_mg = 0.0
    per_corner_pm10 = [0.0, 0.0, 0.0, 0.0]
    for t in range(T):
        speed = speed_mps_per_tick[t]
        if speed < 0:
            raise ValueError(f"Negative speed at tick {t}: {speed}")
        distance_m += speed * dt_s
        rates = wear_rates_mg_per_s_per_corner[t]
        pm10s = pm10_rates_mg_per_s_per_corner[t]
        if len(rates) != 4 or len(pm10s) != 4:
            raise ValueError(f"Tick {t} must have 4 corners; got {len(rates)} and {len(pm10s)}")
        for c in range(4):
            total_wear_mg += rates[c] * dt_s
            total_pm10_mg += pm10s[c] * dt_s
            per_corner_pm10[c] += pm10s[c] * dt_s

    distance_km = max(distance_m / 1000.0, 1e-6)
    cycle_mean_mg_per_km = total_wear_mg / distance_km
    pm10_mg_per_km = total_pm10_mg / distance_km
    per_tyre_mean_pm10 = (sum(c / distance_km for c in per_corner_pm10)) / 4.0

    return CycleWearSummary(
        distance_km=distance_km,
        total_wear_mg=total_wear_mg,
        cycle_mean_mg_per_km=cycle_mean_mg_per_km,
        pm10_mg_per_km=pm10_mg_per_km,
        per_tyre_mean_pm10_mg_per_km=per_tyre_mean_pm10,
    )
