"""Tests for the RegenWear regen-vs-friction torque allocator."""

from __future__ import annotations

import pytest

from axiom_w.regenwear.regen_split import RegenLimits, split_torque


def test_zero_demand_yields_zero_split() -> None:
    out = split_torque(brake_demand_nm=0.0, soc=0.5)
    assert out.regen_torque_nm == 0.0
    assert out.friction_torque_nm == 0.0
    assert out.regen_share == 0.0


def test_under_envelope_uses_full_regen() -> None:
    out = split_torque(brake_demand_nm=100.0, soc=0.5, battery_temp_c=20.0)
    assert out.regen_torque_nm == pytest.approx(100.0)
    assert out.friction_torque_nm == pytest.approx(0.0)
    assert out.regen_share == pytest.approx(1.0)


def test_over_envelope_uses_friction_for_residual() -> None:
    lim = RegenLimits(max_regen_torque_nm=300.0)
    out = split_torque(brake_demand_nm=500.0, soc=0.5, limits=lim)
    assert out.regen_torque_nm == pytest.approx(300.0)
    assert out.friction_torque_nm == pytest.approx(200.0)
    assert out.regen_share == pytest.approx(300.0 / 500.0)


def test_high_soc_tapers_regen_to_zero() -> None:
    out = split_torque(brake_demand_nm=200.0, soc=0.96)
    assert out.regen_torque_nm == 0.0
    assert out.friction_torque_nm == pytest.approx(200.0)


def test_cold_battery_disables_regen() -> None:
    out = split_torque(brake_demand_nm=200.0, soc=0.5, battery_temp_c=-5.0)
    assert out.regen_torque_nm == 0.0
    assert out.friction_torque_nm == pytest.approx(200.0)


def test_warming_ramp_partial_regen() -> None:
    """Between 0 and 5 °C the envelope ramps linearly."""
    lim = RegenLimits()
    half_warm = split_torque(brake_demand_nm=400.0, soc=0.5, battery_temp_c=2.5, limits=lim)
    # At 2.5 °C the envelope is ~50% of max_regen → 175 N·m of demand
    # consumes the full envelope.
    expected_regen_envelope = 0.5 * lim.max_regen_torque_nm
    assert half_warm.regen_torque_nm == pytest.approx(expected_regen_envelope, rel=1e-3)
    assert half_warm.friction_torque_nm == pytest.approx(400.0 - expected_regen_envelope)


def test_negative_demand_raises() -> None:
    with pytest.raises(ValueError):
        split_torque(brake_demand_nm=-1.0, soc=0.5)


def test_invalid_soc_raises() -> None:
    with pytest.raises(ValueError):
        split_torque(brake_demand_nm=100.0, soc=-0.1)
    with pytest.raises(ValueError):
        split_torque(brake_demand_nm=100.0, soc=1.5)
