"""Tests for the RegenWear Grosch-style wear law and aggregation helper."""

from __future__ import annotations

import pytest

from axiom_w.regenwear.wear_model import (
    DEFAULT_PARAMS,
    aggregate_run,
    regen_weight,
    wear_rate,
)


def test_zero_speed_yields_zero_wear() -> None:
    tick = wear_rate(
        mu=0.9,
        Fz=4500.0,
        kappa=0.05,
        speed_mps=0.0,
        regen_share=0.0,
    )
    assert tick.wear_rate_mg_per_s == 0.0
    assert tick.twp_pm10_mg_per_s == 0.0


def test_zero_kappa_yields_zero_wear() -> None:
    tick = wear_rate(
        mu=0.9,
        Fz=4500.0,
        kappa=0.0,
        speed_mps=15.0,
        regen_share=0.0,
    )
    assert tick.wear_rate_mg_per_s == 0.0


def test_wear_increases_with_kappa() -> None:
    low = wear_rate(mu=0.9, Fz=4500.0, kappa=0.02, speed_mps=15.0, regen_share=0.0)
    high = wear_rate(mu=0.9, Fz=4500.0, kappa=0.10, speed_mps=15.0, regen_share=0.0)
    assert high.wear_rate_mg_per_s > low.wear_rate_mg_per_s


def test_wear_increases_with_load() -> None:
    light = wear_rate(mu=0.9, Fz=3000.0, kappa=0.05, speed_mps=15.0, regen_share=0.0)
    heavy = wear_rate(mu=0.9, Fz=6000.0, kappa=0.05, speed_mps=15.0, regen_share=0.0)
    assert heavy.wear_rate_mg_per_s > light.wear_rate_mg_per_s


def test_pm10_fraction_default() -> None:
    tick = wear_rate(
        mu=0.9, Fz=4500.0, kappa=0.05, speed_mps=15.0, regen_share=0.0
    )
    # PM10 fraction is whatever the calibrated YAML loaded by DEFAULT_PARAMS.
    # OECD/JRC literature spans 2–10%; the W2 calibration sets it to 6%.
    assert tick.twp_pm10_mg_per_s == pytest.approx(
        DEFAULT_PARAMS.pm10_fraction * tick.wear_rate_mg_per_s
    )


def test_pm25_fraction_default() -> None:
    tick = wear_rate(
        mu=0.9, Fz=4500.0, kappa=0.05, speed_mps=15.0, regen_share=0.0
    )
    # PM2.5 = 40% of PM10
    assert tick.twp_pm25_mg_per_s == pytest.approx(
        0.40 * tick.twp_pm10_mg_per_s
    )


def test_regen_weight_bounds() -> None:
    p = DEFAULT_PARAMS
    no_regen = regen_weight(0.0, p)
    full_regen = regen_weight(1.0, p)
    assert no_regen == pytest.approx(p.regen_weight_high)
    assert full_regen == pytest.approx(p.regen_weight_low)


def test_aggregate_run_basic_arithmetic() -> None:
    # 60 ticks of 1 Hz at 10 m/s → 600 m = 0.6 km
    T = 60
    rates = [[0.5, 0.5, 0.5, 0.5] for _ in range(T)]
    pm10s = [[0.01, 0.01, 0.01, 0.01] for _ in range(T)]
    speeds = [10.0] * T
    summary = aggregate_run(
        wear_rates_mg_per_s_per_corner=rates,
        pm10_rates_mg_per_s_per_corner=pm10s,
        speed_mps_per_tick=speeds,
        dt_s=1.0,
    )
    # Distance: 0.6 km. Total wear: 60 * 4 * 0.5 = 120 mg.
    assert summary.distance_km == pytest.approx(0.6)
    assert summary.total_wear_mg == pytest.approx(120.0)
    assert summary.cycle_mean_mg_per_km == pytest.approx(120.0 / 0.6)


def test_negative_load_raises() -> None:
    with pytest.raises(ValueError):
        wear_rate(mu=0.9, Fz=-1.0, kappa=0.05, speed_mps=10.0, regen_share=0.0)


def test_negative_speed_raises() -> None:
    with pytest.raises(ValueError):
        wear_rate(mu=0.9, Fz=4500.0, kappa=0.05, speed_mps=-1.0, regen_share=0.0)
