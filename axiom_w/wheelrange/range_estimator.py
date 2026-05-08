"""Range projection from current Crr + cycle anticipator + battery curve.

Given:
- Current SoC (0..1).
- Battery capacity in kWh and a "specific-energy-vs-SoC" Ragone-curve fudge
  (we use a piecewise-linear approximation; the W4 demo runs flat).
- Mean Crr from the EKF + per-tyre covariance for the confidence band.
- A cycle anticipator: a forward-looking estimate of average specific energy
  consumption in kWh/km, computed by the simbus consumer from the loaded
  drive cycle's remaining lookahead window.

Compute:
- ``range_remaining_km`` = available_kwh / kwh_per_km_at_current_crr
- 95% confidence band = monte-carlo of crr ~ N(mean, sum(per-tyre vars)/16),
  exact closed-form bound below.
- A "what-if you slow by 5 km/h" sidebar: re-runs the projection at a
  speed-corrected cycle anticipator.

Patent-hygiene note: claim 3(d) in ``docs/IP_NOTES.md``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from axiom_w.drivecycles import DriveCycle


@dataclass(frozen=True, slots=True)
class RangeProjection:
    """User-facing range estimate."""

    range_remaining_km: float
    range_band_low_km: float
    range_band_high_km: float
    if_slow_5_kmh_extra_km: float


def available_energy_kwh(
    *,
    soc: float,
    battery_capacity_kwh: float,
    soc_floor: float = 0.05,
) -> float:
    """Energy available before reaching the soft floor (5% by default).

    A real BMS would expose a Ragone-curve-aware estimate that accounts for
    voltage drop and internal resistance; here we use a linear model.
    Replaceable in W4 by reading the FASTSim battery-energy curve.
    """
    soc = max(soc, soc_floor)
    return battery_capacity_kwh * (soc - soc_floor)


def project_range(
    *,
    soc: float,
    battery_capacity_kwh: float,
    mean_crr: float,
    crr_variance: float,
    cycle_anticipator_kwh_per_km: float,
    speed_sensitivity_kwh_per_km_per_kmh: float = 0.003,
) -> RangeProjection:
    """Project remaining range and confidence band.

    Args:
        soc: current state of charge in [0, 1].
        battery_capacity_kwh: usable battery energy at SoC=1.0.
        mean_crr: mean per-tyre rolling-resistance coefficient.
        crr_variance: combined per-tyre Crr variance.
        cycle_anticipator_kwh_per_km: forward-looking specific energy
            consumption derived from the remaining-cycle window.
        speed_sensitivity_kwh_per_km_per_kmh: how much a 1 km/h speed change
            shifts the kWh/km figure. Default 0.003 → 5 km/h ⇒ 0.015 kWh/km.

    Returns:
        :class:`RangeProjection`.
    """
    if cycle_anticipator_kwh_per_km <= 0:
        raise ValueError(
            f"cycle_anticipator_kwh_per_km must be positive; got {cycle_anticipator_kwh_per_km}"
        )

    energy_kwh = available_energy_kwh(
        soc=soc,
        battery_capacity_kwh=battery_capacity_kwh,
    )

    # Specific consumption increases roughly linearly with Crr at low Crr;
    # we apply a Crr-relative scaling around a nominal 0.009.
    crr_nominal = 0.009
    crr_scale = max(1e-3, mean_crr) / crr_nominal
    specific_consumption = cycle_anticipator_kwh_per_km * crr_scale
    range_km = energy_kwh / specific_consumption

    # 95% band: assume Crr is approximately normally distributed around mean
    # with stddev = sqrt(crr_variance). Range is monotonically decreasing in
    # Crr, so the 2σ band on Crr → 2σ band on range (in opposite direction).
    sigma = math.sqrt(max(crr_variance, 0.0))
    crr_lo = max(crr_nominal * 0.5, mean_crr - 2.0 * sigma)
    crr_hi = mean_crr + 2.0 * sigma
    range_hi = energy_kwh / (cycle_anticipator_kwh_per_km * (crr_lo / crr_nominal))
    range_lo = energy_kwh / (cycle_anticipator_kwh_per_km * (crr_hi / crr_nominal))

    # What-if: slow 5 km/h.
    slower_consumption = max(
        1e-3,
        specific_consumption - 5.0 * speed_sensitivity_kwh_per_km_per_kmh,
    )
    range_slower_km = energy_kwh / slower_consumption
    extra = max(0.0, range_slower_km - range_km)

    return RangeProjection(
        range_remaining_km=float(range_km),
        range_band_low_km=float(max(0.0, range_lo)),
        range_band_high_km=float(range_hi),
        if_slow_5_kmh_extra_km=float(extra),
    )


# ---------------------------------------------------------------------------
# Cycle anticipator: lookahead from a loaded drive cycle
# ---------------------------------------------------------------------------
@dataclass(slots=True)
class CycleAnticipator:
    """Forward-looking specific-energy estimator over a drive cycle.

    Given a :class:`axiom_w.drivecycles.DriveCycle` and a vehicle's drag /
    rolling-resistance parameters, walks forward from the current cycle
    time and estimates the average kWh/km over the next ``window_s``
    seconds. Exposes :meth:`estimate` that the run-demo loop calls once
    per :class:`RangeSnapshot`.

    The estimate uses the same physical model as ``run_cycle``:

        E_per_tick (J) = max(0, F_long · v) · 1 s

    summed over the lookahead window, divided by distance.

    Honesty notice: the anticipator presumes the *current* drive cycle
    continues. A real on-road system would estimate forward consumption
    from a navigation-route lookahead. W4 task: replace the cycle-based
    anticipator with a route-based one.
    """

    cycle: DriveCycle
    mass_kg: float = 1900.0
    drag_coef: float = 0.23
    frontal_area_m2: float = 2.22
    window_s: int = 300
    air_density_kgm3: float = 1.225

    # Default fallback if window is empty (e.g. cycle finished).
    fallback_kwh_per_km: float = 0.16

    def estimate(self, *, current_t_s: float, mean_crr: float) -> float:
        """Return projected kWh/km over the next ``window_s`` seconds."""
        ts = self.cycle.t_s
        speeds = self.cycle.speed_mps
        accels = self.cycle.accel_mps2

        # Find lookahead slice [current_t_s, current_t_s + window_s].
        lo = _bisect_left(ts, current_t_s)
        hi = _bisect_left(ts, current_t_s + self.window_s)
        if lo >= len(ts) or hi <= lo:
            return self.fallback_kwh_per_km

        g = 9.80665
        joules = 0.0
        meters = 0.0
        for i in range(lo, hi):
            v = speeds[i]
            a = accels[i]
            drag = 0.5 * self.air_density_kgm3 * self.drag_coef * self.frontal_area_m2 * v * v
            rolling = self.mass_kg * g * mean_crr * (1.0 if v > 0.05 else 0.0)
            f_long = self.mass_kg * a + drag + rolling
            p = f_long * v
            if p > 0:
                joules += p
            # 1 second per sample (cycle is 1 Hz).
            meters += v
        if meters < 1.0:
            return self.fallback_kwh_per_km
        # J/m → kWh/km, but floor at a small positive value so all-idle or
        # all-coast windows don't propagate as zero into the range projection
        # (which rejects non-positive consumption).
        kwh_per_km = joules / meters / 3.6e6 * 1000.0
        return max(kwh_per_km, 0.05)


def _bisect_left(seq: list[float], target: float) -> int:
    lo, hi = 0, len(seq)
    while lo < hi:
        mid = (lo + hi) // 2
        if seq[mid] < target:
            lo = mid + 1
        else:
            hi = mid
    return lo
