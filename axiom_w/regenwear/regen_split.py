"""Regen-vs-friction-brake torque allocation.

Given a brake demand at a single axle, allocate it between the motor's
regenerative braking and the friction brakes. Apply rules:

1. **Regen ramp at high SoC.** Above ``soc_taper_start`` (default 0.90),
   regen is linearly tapered to zero by ``soc_taper_end`` (default 0.95) to
   protect the battery from overcharge.
2. **Cold-battery limit.** Below ``cold_temp_c`` (default 0.0 °C), regen is
   disabled entirely — high internal resistance makes regen inefficient and
   can cause lithium plating on legacy chemistries.
3. **Hardware torque ceiling.** The motor cannot exceed
   ``max_regen_torque_nm``; any residual is taken up by friction.
4. **Front/rear bias.** Most production EVs split braking front-rear with
   ~70/30 static. Here we accept the demand as already per-axle.

The output is the actual torque applied to the axle (regen vs friction),
plus the dimensionless ``regen_share`` ∈ [0, 1] that downstream subsystems
(RegenWear, AeroShutter brake-cooling weight) consume.

Patent-hygiene note: claim 1(a) in ``docs/IP_NOTES.md``. The Section 3(k)
hook is the coupling to regen-vs-friction torque-channel separation as a
physical actuator distinction.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TorqueAllocation:
    """Result of a single regen-vs-friction split."""

    regen_torque_nm: float
    """Regenerative torque applied at the axle (N·m), >= 0."""

    friction_torque_nm: float
    """Friction-brake torque applied (N·m), >= 0."""

    regen_share: float
    """Fraction of total brake torque from regen, in [0, 1]."""


@dataclass(frozen=True, slots=True)
class RegenLimits:
    """Configuration for the split policy."""

    max_regen_torque_nm: float = 350.0
    """Hardware ceiling at this axle. Tesla Model 3 rear-motor ≈ 380; we
    use 350 as a slightly conservative default."""

    soc_taper_start: float = 0.90
    soc_taper_end: float = 0.95
    """Linear ramp from full regen at ``start`` to zero regen at ``end``."""

    cold_temp_c: float = 0.0
    """Below this battery temperature, regen is disabled entirely."""

    cold_warm_temp_c: float = 5.0
    """Linear ramp from no regen at ``cold_temp_c`` to full regen at
    ``cold_warm_temp_c``."""


def _soc_factor(soc: float, limits: RegenLimits) -> float:
    """Return the SoC ramp multiplier in [0, 1]."""
    if soc <= limits.soc_taper_start:
        return 1.0
    if soc >= limits.soc_taper_end:
        return 0.0
    span = max(1e-6, limits.soc_taper_end - limits.soc_taper_start)
    return (limits.soc_taper_end - soc) / span


def _temp_factor(temp_c: float, limits: RegenLimits) -> float:
    """Return the temperature ramp multiplier in [0, 1]."""
    if temp_c <= limits.cold_temp_c:
        return 0.0
    if temp_c >= limits.cold_warm_temp_c:
        return 1.0
    span = max(1e-6, limits.cold_warm_temp_c - limits.cold_temp_c)
    return (temp_c - limits.cold_temp_c) / span


def split_torque(
    *,
    brake_demand_nm: float,
    soc: float,
    battery_temp_c: float = 20.0,
    limits: RegenLimits | None = None,
) -> TorqueAllocation:
    """Allocate brake demand between regen and friction at a single axle.

    The motor torque demand the powertrain *wants* drives this calculation:
    when the driver lifts off and the simulator decides "negative axle
    torque is needed", we split it here. Positive ``brake_demand_nm`` is the
    *deceleration* demand at the axle (N·m magnitude).

    Args:
        brake_demand_nm: total deceleration torque demanded at the axle,
            non-negative. Pass ``max(0, -axle_torque_demand)``.
        soc: battery state of charge in [0, 1].
        battery_temp_c: battery temperature (°C).
        limits: per-axle policy. ``None`` uses the default :class:`RegenLimits`.

    Returns:
        :class:`TorqueAllocation`.

    Raises:
        ValueError: if ``brake_demand_nm`` is negative or ``soc`` is outside
            ``[0, 1]``.
    """
    if brake_demand_nm < 0:
        raise ValueError(
            f"brake_demand_nm must be non-negative (positive = decel); got {brake_demand_nm}"
        )
    if not 0.0 <= soc <= 1.0:
        raise ValueError(f"soc must be in [0, 1]; got {soc}")

    lim = limits or RegenLimits()

    if brake_demand_nm == 0.0:
        return TorqueAllocation(0.0, 0.0, 0.0)

    # Combined ramp; clip to [0, 1] for numerical safety.
    soc_f = _soc_factor(soc, lim)
    temp_f = _temp_factor(battery_temp_c, lim)
    regen_envelope = max(0.0, min(1.0, soc_f * temp_f)) * lim.max_regen_torque_nm

    regen = min(brake_demand_nm, regen_envelope)
    friction = brake_demand_nm - regen
    share = regen / brake_demand_nm if brake_demand_nm > 0 else 0.0

    # Defensive: numerical noise can put share fractionally above 1.0.
    share = max(0.0, min(1.0, share))

    # NaN/Inf guards.
    if not (math.isfinite(regen) and math.isfinite(friction)):
        raise RuntimeError(
            f"non-finite split: regen={regen}, friction={friction}, "
            f"demand={brake_demand_nm}, soc={soc}, T={battery_temp_c}"
        )

    return TorqueAllocation(
        regen_torque_nm=regen,
        friction_torque_nm=friction,
        regen_share=share,
    )
