"""Pacejka Magic-Formula 1989 (MF-89) — original implementation, no third-party copy.

This module re-implements the pure-longitudinal and pure-lateral Magic
Formula equations from Pacejka & Bakker (1987-1989) as published in the
SAE / *Vehicle System Dynamics* literature. No source code from any
third-party project (mechmotum, others) is reproduced here.

Reference equations:

    Longitudinal force:
        Fx(kappa, Fz) = D · sin(C · arctan(B·kappa - E·(B·kappa - arctan(B·kappa))))

    Lateral force:
        Fy(alpha, Fz) = D · sin(C · arctan(B·alpha - E·(B·alpha - arctan(B·alpha))))

    where the per-axis coefficients B, C, D, E are nonlinear functions of
    the normal load Fz. We adopt the standard Pacejka polynomial form:

        D = a1 · Fz**2 + a2 · Fz                           (peak factor; "mu * Fz")
        C = a0                                             (shape factor)
        BCD = a3 · sin(2 · arctan(Fz / a4))                (stiffness × C × D)
        B = BCD / (C · D)                                  (stiffness factor)
        E = a6 · Fz**2 + a7 · Fz + a8                      (curvature factor; bounded)

    Coefficients ``a*`` are the canonical "passenger-car-medium-friction"
    set published in Pacejka's book and repeated in many academic
    benchmarks. This is calibration data, not source code.

The friction-circle clipping (combined kappa+alpha operation) follows the
elliptical reduction from Pacejka §4.3.5: each pure force is scaled by a
weighting factor that ties them together when both slip channels are
non-zero.

W4 will refit ``a*`` to mechmotum's published reference figures (Zenodo
7920414) for cross-validation. Until then we ship the canonical set.

Patent-hygiene note: claim 1(b) in ``docs/IP_NOTES.md``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from axiom_w.telemetry.schema import Corner

# ---------------------------------------------------------------------------
# Canonical "passenger-car medium-friction" coefficients
# ---------------------------------------------------------------------------
# These are the widely-published Pacejka MF-89 coefficients for a passenger
# car tyre on dry asphalt (mu ≈ 0.9). Sources: Pacejka, *Tyre and Vehicle
# Dynamics*, 2nd ed., Table 4.2; also reproduced in Genta 1997 and Milliken
# 1995. They are *calibration anchors*, not algorithmic content.

@dataclass(frozen=True, slots=True)
class Mf89Coefficients:
    """Per-axis MF-89 coefficient set."""

    # Longitudinal (Fx) — for traction/braking.
    # B chosen to put peak Fx at kappa ≈ 0.10–0.15; E held near -0.5 for a
    # gently rounded peak rather than a sharp saturation.
    long_a0: float = 1.65
    long_a1: float = -34.0       # N/kN^2 (D shape)
    long_a2: float = 1250.0      # N/kN   (D shape)
    long_a3: float = 130_000.0   # N/kN   (BCD scaling)
    long_a4: float = 12.8        # kN     (BCD knee)
    long_a5: float = 0.00501
    long_a6: float = 0.0
    long_a7: float = 0.0
    long_a8: float = -0.5        # E ≈ -0.5 (clipped to [-10, 1])
    long_a9: float = 0.013442
    long_a10: float = 0.003709
    long_a11: float = 19.1656
    long_a12: float = 1.21356
    long_a13: float = 6.26206

    # Lateral (Fy) — for cornering.
    # B chosen to put peak Fy at alpha ≈ 8–11°.
    lat_a0: float = 1.30
    lat_a1: float = -53.0
    lat_a2: float = 1190.0
    lat_a3: float = 130_000.0
    lat_a4: float = 12.8
    lat_a5: float = 0.0
    lat_a6: float = 0.0
    lat_a7: float = 0.0
    lat_a8: float = -0.5
    lat_a9: float = 0.0
    lat_a10: float = 0.0
    lat_a11: float = 0.0
    lat_a12: float = 0.0
    lat_a13: float = 0.0


DEFAULT_COEFFS = Mf89Coefficients()


@dataclass(frozen=True, slots=True)
class TyreForce:
    """Output of a Pacejka evaluation."""

    Fx: float  # longitudinal force [N]
    Fy: float  # lateral force [N]
    Mz: float  # aligning moment [N·m] (set to 0.0 in W2; W3 fits it)


# ---------------------------------------------------------------------------
# Core Magic Formula evaluation
# ---------------------------------------------------------------------------
def _magic_formula(slip: float, B: float, C: float, D: float, E: float) -> float:
    """Pure Magic-Formula evaluation: ``D·sin(C·arctan(B·s - E·(B·s - arctan(B·s))))``.

    Vectorising over numpy is straightforward but we keep the scalar form on
    the hot path and let callers use the public batch helper below.
    """
    Bs = B * slip
    return D * math.sin(C * math.atan(Bs - E * (Bs - math.atan(Bs))))


def _long_BCDE(Fz_kN: float, c: Mf89Coefficients) -> tuple[float, float, float, float]:
    """Compute (B, C, D, E) for the longitudinal axis."""
    # D = (a1*Fz + a2)*Fz   (this peaks at high Fz then bends; physical for tyres)
    D = (c.long_a1 * Fz_kN + c.long_a2) * Fz_kN
    C = c.long_a0
    BCD = c.long_a3 * math.sin(2.0 * math.atan(Fz_kN / max(1e-6, c.long_a4)))
    B = BCD / max(1e-6, C * D)
    E = c.long_a6 * (Fz_kN**2) + c.long_a7 * Fz_kN + c.long_a8
    # Clamp E into the standard Pacejka stability band.
    E = max(min(E, 1.0), -10.0)
    return B, C, D, E


def _lat_BCDE(Fz_kN: float, c: Mf89Coefficients) -> tuple[float, float, float, float]:
    """Compute (B, C, D, E) for the lateral axis."""
    D = (c.lat_a1 * Fz_kN + c.lat_a2) * Fz_kN
    C = c.lat_a0
    BCD = c.lat_a3 * math.sin(2.0 * math.atan(Fz_kN / max(1e-6, c.lat_a4)))
    B = BCD / max(1e-6, C * D)
    E = c.lat_a6 * (Fz_kN**2) + c.lat_a7 * Fz_kN + c.lat_a8
    E = max(min(E, 1.0), -10.0)
    return B, C, D, E


def tyre_force(
    corner: Corner,
    kappa: float,
    alpha: float,
    Fz: float,
    coeffs: Mf89Coefficients | None = None,
    *,
    friction_scale: float = 1.0,
) -> TyreForce:
    """Evaluate Pacejka MF-89 for a single corner.

    Args:
        corner: which tyre corner (used downstream by load_transfer; not
            consumed inside this function — kept for symmetry with the
            public API used by the wear model).
        kappa: longitudinal slip ratio (dimensionless). Positive = traction
            (wheel spinning faster than ground), negative = braking.
        alpha: side-slip angle (rad).
        Fz: normal load (N), must be non-negative.
        coeffs: MF-89 coefficient set; default ``DEFAULT_COEFFS``.
        friction_scale: 0.4 (icy) to 1.2 (sticky); scales D for both axes.

    Returns:
        :class:`TyreForce`.

    Raises:
        ValueError: if Fz < 0.
    """
    del corner  # not used — kept for API symmetry with load-transfer wrappers.
    if Fz < 0:
        raise ValueError(f"Fz must be non-negative; got {Fz}")
    c = coeffs or DEFAULT_COEFFS

    # Convert N → kN; Pacejka coefficients are calibrated in kN.
    Fz_kN = Fz / 1000.0

    Bx, Cx, Dx, Ex = _long_BCDE(Fz_kN, c)
    By, Cy, Dy, Ey = _lat_BCDE(Fz_kN, c)
    Dx *= friction_scale
    Dy *= friction_scale

    Fx_pure = _magic_formula(kappa, Bx, Cx, Dx, Ex)
    Fy_pure = _magic_formula(alpha, By, Cy, Dy, Ey)

    # Combined-slip (Pacejka §4.3.5): elliptic friction-circle reduction.
    # Define normalised slip magnitudes:
    #     sx = kappa / kappa_peak; sy = tan(alpha) / alpha_peak
    # Use sigma = sqrt(sx^2 + sy^2) as the magnitude; scale each pure force
    # by (sx/sigma) and (sy/sigma). Below sigma=epsilon we keep the pure
    # values to avoid 0/0.
    kappa_peak = 0.12  # typical longitudinal peak; refined in W4 calibration
    alpha_peak = math.radians(8.0)
    sx = kappa / kappa_peak if kappa_peak else 0.0
    sy = (math.tan(alpha) if abs(alpha) < math.pi / 2 else 0.0) / alpha_peak
    sigma = math.hypot(sx, sy)
    if sigma > 1e-3:
        Fx = Fx_pure * (abs(sx) / sigma)
        Fy = Fy_pure * (abs(sy) / sigma)
        # Preserve sign.
        Fx = math.copysign(Fx, Fx_pure)
        Fy = math.copysign(Fy, Fy_pure)
    else:
        Fx = Fx_pure
        Fy = Fy_pure

    return TyreForce(Fx=Fx, Fy=Fy, Mz=0.0)


# ---------------------------------------------------------------------------
# 4-corner load transfer
# ---------------------------------------------------------------------------
def load_transfer_4corner(
    *,
    mass_kg: float,
    wheelbase_m: float,
    track_m: float,
    a_x: float,
    a_y: float,
    cg_height_m: float,
    static_front_share: float = 0.55,
) -> dict[Corner, float]:
    """Compute per-corner normal load given longitudinal + lateral acceleration.

    Standard quasi-static load-transfer formula (Milliken 1995 §5).
    No suspension dynamics — those are deferred per ``docs/PLAN.md`` §2.

    Args:
        mass_kg: total vehicle mass (kg).
        wheelbase_m: front-to-rear axle distance (m).
        track_m: side-to-side wheel distance (m), assumed front == rear.
        a_x: longitudinal acceleration (m/s²; positive forward).
        a_y: lateral acceleration (m/s²; positive right).
        cg_height_m: CG height above ground (m).
        static_front_share: fraction of static weight on the front axle.

    Returns:
        ``{Corner.FL: Fz_N, Corner.FR: Fz_N, Corner.RL: Fz_N, Corner.RR: Fz_N}``.

    Raises:
        ValueError: on non-positive geometry.
    """
    if mass_kg <= 0 or wheelbase_m <= 0 or track_m <= 0:
        raise ValueError(
            f"Geometry must be positive; got mass={mass_kg}, "
            f"wb={wheelbase_m}, track={track_m}"
        )

    g = 9.80665
    weight = mass_kg * g

    # Static per-axle.
    front_static = static_front_share * weight
    rear_static = (1.0 - static_front_share) * weight

    # Longitudinal transfer: forward accel shifts load to rear.
    delta_long = mass_kg * a_x * cg_height_m / wheelbase_m
    front_axle = front_static - delta_long
    rear_axle = rear_static + delta_long

    # Lateral transfer: rightward accel shifts load to right.
    # Distribute equally to front/rear for the W2 demo (no anti-roll-bar
    # asymmetry); refined in W4.
    delta_lat = mass_kg * a_y * cg_height_m / track_m
    front_left = 0.5 * front_axle - 0.5 * delta_lat
    front_right = 0.5 * front_axle + 0.5 * delta_lat
    rear_left = 0.5 * rear_axle - 0.5 * delta_lat
    rear_right = 0.5 * rear_axle + 0.5 * delta_lat

    # Floor at zero (a corner can lift off the ground; we don't model that).
    return {
        Corner.FL: max(0.0, front_left),
        Corner.FR: max(0.0, front_right),
        Corner.RL: max(0.0, rear_left),
        Corner.RR: max(0.0, rear_right),
    }


# ---------------------------------------------------------------------------
# Vectorised batch helper
# ---------------------------------------------------------------------------
def tyre_force_batch(
    kappas: np.ndarray,
    alphas: np.ndarray,
    Fzs: np.ndarray,
    coeffs: Mf89Coefficients | None = None,
    *,
    friction_scale: float = 1.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Vectorised pure-axis Pacejka evaluation.

    No combined-slip clipping (use the scalar :func:`tyre_force` for that).
    Used by the synthetic data generator in :mod:`axiom_w.regenwear.calibrate`.

    Args:
        kappas, alphas, Fzs: 1-D arrays of equal length.

    Returns:
        ``(Fx, Fy)`` — two 1-D arrays of the same length as inputs.
    """
    if not kappas.shape == alphas.shape == Fzs.shape:
        raise ValueError("kappas, alphas, Fzs must all share the same shape.")
    c = coeffs or DEFAULT_COEFFS

    Fz_kN = np.maximum(Fzs / 1000.0, 0.0)
    Dx = (c.long_a1 * Fz_kN + c.long_a2) * Fz_kN * friction_scale
    Cx = c.long_a0
    BCDx = c.long_a3 * np.sin(2.0 * np.arctan(Fz_kN / max(1e-6, c.long_a4)))
    Bx = BCDx / np.maximum(1e-6, Cx * Dx)
    Ex = np.clip(c.long_a6 * Fz_kN**2 + c.long_a7 * Fz_kN + c.long_a8, -10.0, 1.0)

    Dy = (c.lat_a1 * Fz_kN + c.lat_a2) * Fz_kN * friction_scale
    Cy = c.lat_a0
    BCDy = c.lat_a3 * np.sin(2.0 * np.arctan(Fz_kN / max(1e-6, c.lat_a4)))
    By = BCDy / np.maximum(1e-6, Cy * Dy)
    Ey = np.clip(c.lat_a6 * Fz_kN**2 + c.lat_a7 * Fz_kN + c.lat_a8, -10.0, 1.0)

    Bxk = Bx * kappas
    Fx = Dx * np.sin(Cx * np.arctan(Bxk - Ex * (Bxk - np.arctan(Bxk))))

    Bya = By * alphas
    Fy = Dy * np.sin(Cy * np.arctan(Bya - Ey * (Bya - np.arctan(Bya))))

    return Fx, Fy
