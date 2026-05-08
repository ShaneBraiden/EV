"""Tests for the WheelRange RLS-with-forgetting estimator."""

from __future__ import annotations

import numpy as np
import pytest

from axiom_w.wheelrange.rls_forgetting import (
    AIR_DENSITY_SEA_LEVEL_KGM3,
    GRAVITY_MPS2,
    RlsConfig,
    RlsEstimator,
    estimate_batch,
)


def _synthetic_drive(
    *,
    duration_s: int = 600,
    true_mass: float = 1900.0,
    true_cd: float = 0.23,
    true_crr: float = 0.009,
    frontal_area: float = 2.22,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Generate (F_traction, accel, speed) consistent with given true params."""
    rng = np.random.default_rng(seed)
    t = np.arange(duration_s, dtype=float)
    speed = 10.0 + 5.0 * np.sin(2 * np.pi * t / 60.0) + 0.5 * rng.standard_normal(t.shape)
    speed = np.clip(speed, 0.5, 30.0)
    accel = np.gradient(speed, t)
    rolling = true_mass * GRAVITY_MPS2 * true_crr
    drag = 0.5 * AIR_DENSITY_SEA_LEVEL_KGM3 * true_cd * frontal_area * speed**2
    f_trac = true_mass * accel + drag + rolling
    return f_trac, accel, speed


def test_rls_converges_to_true_mass() -> None:
    f_trac, accel, speed = _synthetic_drive(duration_s=600, true_mass=1900.0)
    states = estimate_batch(
        f_traction_n=f_trac, a_mps2=accel, v_mps=speed, cfg=RlsConfig()
    )
    final = states[-1]
    # Mass should converge within 5% of truth — tolerant because we run for
    # only 600 samples and there's noise.
    assert abs(final.mass_kg - 1900.0) / 1900.0 < 0.05


def test_rls_converges_to_true_crr() -> None:
    f_trac, accel, speed = _synthetic_drive(
        duration_s=900, true_crr=0.011, seed=7
    )
    states = estimate_batch(
        f_traction_n=f_trac, a_mps2=accel, v_mps=speed, cfg=RlsConfig()
    )
    final = states[-1]
    # Crr is tougher to identify than mass; allow ±20% relative.
    assert abs(final.crr - 0.011) / 0.011 < 0.20


def test_rls_initial_state_matches_config() -> None:
    cfg = RlsConfig(initial_mass_kg=2000.0, initial_cd=0.30, initial_crr=0.012)
    est = RlsEstimator(cfg)
    theta = est.theta
    assert theta[0] == pytest.approx(2000.0)
    assert theta[1] == pytest.approx(0.30)
    assert theta[2] == pytest.approx(0.012)


def test_rls_rejects_negative_speed() -> None:
    est = RlsEstimator(RlsConfig())
    with pytest.raises(ValueError):
        est.update(f_traction_n=1000.0, a_mps2=0.0, v_mps=-1.0)


def test_rls_bounds_clip_to_physical() -> None:
    """Even with an absurd initial value, the reported state is clipped."""
    cfg = RlsConfig(initial_mass_kg=10_000.0, initial_cd=2.0, initial_crr=0.1)
    est = RlsEstimator(cfg)
    state = est.update(f_traction_n=0.0, a_mps2=0.0, v_mps=0.0)
    assert 800.0 <= state.mass_kg <= 3500.0
    assert 0.18 <= state.cd <= 0.45
    assert 0.005 <= state.crr <= 0.020
