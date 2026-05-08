"""Tests for Pacejka MF-89 implementation."""

from __future__ import annotations

import math

import numpy as np
import pytest

from axiom_w.telemetry.schema import Corner
from axiom_w.vehicle.tyre_mf89 import (
    DEFAULT_COEFFS,
    load_transfer_4corner,
    tyre_force,
    tyre_force_batch,
)


def test_zero_slip_yields_zero_force() -> None:
    f = tyre_force(Corner.FL, 0.0, 0.0, 4500.0)
    assert abs(f.Fx) < 1.0  # near zero, allowing tiny float artefacts
    assert abs(f.Fy) < 1.0


def test_longitudinal_peak_near_kappa_0p12() -> None:
    """The Pacejka peak should appear near kappa ~ 0.10–0.15."""
    Fz = 4500.0
    kappas = np.linspace(0.0, 0.4, 81)
    fxs = [tyre_force(Corner.FL, k, 0.0, Fz).Fx for k in kappas]
    peak_kappa = float(kappas[int(np.argmax(np.abs(fxs)))])
    assert 0.08 <= peak_kappa <= 0.18


def test_lateral_peak_near_alpha_8deg() -> None:
    Fz = 4500.0
    alphas = np.linspace(0.0, math.radians(20), 81)
    fys = [tyre_force(Corner.FL, 0.0, a, Fz).Fy for a in alphas]
    peak_alpha = float(alphas[int(np.argmax(np.abs(fys)))])
    assert math.radians(5) <= peak_alpha <= math.radians(12)


def test_force_scales_with_friction() -> None:
    Fz = 4500.0
    f_dry = tyre_force(Corner.FL, 0.10, 0.0, Fz, friction_scale=1.0)
    f_wet = tyre_force(Corner.FL, 0.10, 0.0, Fz, friction_scale=0.6)
    # Wet should produce less peak force.
    assert abs(f_wet.Fx) < abs(f_dry.Fx)


def test_zero_load_yields_zero_force() -> None:
    f = tyre_force(Corner.FL, 0.10, 0.05, 0.0)
    assert f.Fx == pytest.approx(0.0, abs=1e-6)
    assert f.Fy == pytest.approx(0.0, abs=1e-6)


def test_negative_load_raises() -> None:
    with pytest.raises(ValueError):
        tyre_force(Corner.FL, 0.0, 0.0, -1.0)


def test_load_transfer_sums_to_total_weight() -> None:
    mass = 1900.0
    g = 9.80665
    out = load_transfer_4corner(
        mass_kg=mass,
        wheelbase_m=2.875,
        track_m=1.580,
        a_x=0.0,
        a_y=0.0,
        cg_height_m=0.55,
    )
    total = sum(out.values())
    assert total == pytest.approx(mass * g, rel=1e-6)


def test_load_transfer_forward_accel_shifts_to_rear() -> None:
    """Pulling forward (a_x > 0) takes weight off the front and adds to rear."""
    mass = 1900.0
    static = load_transfer_4corner(
        mass_kg=mass,
        wheelbase_m=2.875,
        track_m=1.580,
        a_x=0.0,
        a_y=0.0,
        cg_height_m=0.55,
    )
    dynamic = load_transfer_4corner(
        mass_kg=mass,
        wheelbase_m=2.875,
        track_m=1.580,
        a_x=3.0,
        a_y=0.0,
        cg_height_m=0.55,
    )
    front_static = static[Corner.FL] + static[Corner.FR]
    front_dyn = dynamic[Corner.FL] + dynamic[Corner.FR]
    assert front_dyn < front_static


def test_load_transfer_lateral_shifts_to_right() -> None:
    """a_y > 0 (right) takes weight off the left and adds to right."""
    out = load_transfer_4corner(
        mass_kg=1900.0,
        wheelbase_m=2.875,
        track_m=1.580,
        a_x=0.0,
        a_y=2.0,
        cg_height_m=0.55,
    )
    assert out[Corner.FR] > out[Corner.FL]
    assert out[Corner.RR] > out[Corner.RL]


def test_load_transfer_rejects_zero_geometry() -> None:
    with pytest.raises(ValueError):
        load_transfer_4corner(
            mass_kg=0.0,
            wheelbase_m=2.0,
            track_m=1.5,
            a_x=0,
            a_y=0,
            cg_height_m=0.5,
        )


def test_batch_matches_scalar() -> None:
    """Vectorised pure-axis matches scalar pure-axis (within float tolerance)."""
    kappas = np.linspace(-0.3, 0.3, 31)
    alphas = np.zeros_like(kappas)
    Fzs = np.full_like(kappas, 4500.0)
    Fx_batch, _ = tyre_force_batch(kappas, alphas, Fzs)
    # Compare against the scalar evaluator with combined-slip turned off
    # (alpha=0 → pure longitudinal).
    for i, k in enumerate(kappas):
        Fx_scalar = tyre_force(Corner.FL, float(k), 0.0, 4500.0).Fx
        # Combined-slip clipping returns the same magnitude at alpha=0;
        # tolerate small differences where sigma is near zero.
        assert math.isclose(Fx_batch[i], Fx_scalar, abs_tol=5.0, rel_tol=1e-3)
