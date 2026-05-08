"""Tests for the analytical Cd surrogate."""

from __future__ import annotations

import math

import numpy as np
import pytest

from axiom_w.aeroshutter.cd_surrogate import (
    CdInput,
    CdSurrogateConfig,
    predict_analytical,
    predict_analytical_batch,
)


def test_open_shutter_at_low_speed_returns_baseline() -> None:
    cfg = CdSurrogateConfig()
    x = CdInput(speed_mps=2.0, yaw_rate_rps=0.0, ride_height_proxy=1.0, shutter_angle_rad=0.0)
    cd = predict_analytical(x, cfg)
    # Below sigmoid v0=12 m/s the shutter has minimal effect.
    assert cd == pytest.approx(cfg.cd_baseline_open, abs=1e-3)


def test_closed_shutter_at_high_speed_lower_cd() -> None:
    open_x = CdInput(
        speed_mps=25.0, yaw_rate_rps=0.0, ride_height_proxy=1.0, shutter_angle_rad=0.0
    )
    closed_x = CdInput(
        speed_mps=25.0, yaw_rate_rps=0.0, ride_height_proxy=1.0, shutter_angle_rad=math.pi / 2
    )
    cd_open = predict_analytical(open_x)
    cd_closed = predict_analytical(closed_x)
    assert cd_closed < cd_open


def test_yaw_increases_cd() -> None:
    straight = CdInput(speed_mps=20.0, yaw_rate_rps=0.0, ride_height_proxy=1.0, shutter_angle_rad=0.0)
    cornering = CdInput(
        speed_mps=20.0, yaw_rate_rps=0.3, ride_height_proxy=1.0, shutter_angle_rad=0.0
    )
    assert predict_analytical(cornering) > predict_analytical(straight)


def test_low_ride_height_increases_cd() -> None:
    high = CdInput(speed_mps=20.0, yaw_rate_rps=0.0, ride_height_proxy=1.0, shutter_angle_rad=0.0)
    low = CdInput(speed_mps=20.0, yaw_rate_rps=0.0, ride_height_proxy=0.0, shutter_angle_rad=0.0)
    assert predict_analytical(low) > predict_analytical(high)


def test_cd_floor() -> None:
    """Cd should never drop below 0.18 even with extreme inputs."""
    extreme = CdInput(
        speed_mps=200.0,
        yaw_rate_rps=0.0,
        ride_height_proxy=1.0,
        shutter_angle_rad=math.pi / 2,
    )
    assert predict_analytical(extreme) >= 0.18


def test_batch_matches_scalar() -> None:
    speeds = np.linspace(5.0, 30.0, 11)
    yaws = np.linspace(-0.2, 0.2, 11)
    rhs = np.full_like(speeds, 0.7)
    angs = np.linspace(0.0, math.pi / 2, 11)
    cd_batch = predict_analytical_batch(speeds, yaws, rhs, angs)
    for i in range(len(speeds)):
        cd_scalar = predict_analytical(
            CdInput(
                speed_mps=float(speeds[i]),
                yaw_rate_rps=float(yaws[i]),
                ride_height_proxy=float(rhs[i]),
                shutter_angle_rad=float(angs[i]),
            )
        )
        assert cd_batch[i] == pytest.approx(cd_scalar, rel=1e-6)
