"""Roundtrip + validation tests for telemetry message schemas.

W1-A1.5 (part of 4h budget). Validates the canonical pydantic contracts in
``axiom_w/telemetry/schema.py``.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from axiom_w.telemetry.schema import (
    AeroSnapshot,
    Corner,
    Heartbeat,
    MpcStatus,
    RangeSnapshot,
    SubsystemHealth,
    SubsystemStatuses,
    TyreSnapshot,
    message_kind,
)


# ---------------------------------------------------------------------------
# TyreSnapshot
# ---------------------------------------------------------------------------
def test_tyre_snapshot_roundtrip() -> None:
    msg = TyreSnapshot(
        cycle_t_s=12.5,
        corner=Corner.FL,
        slip_long=0.04,
        slip_lat=0.01,
        Fz=4500.0,
        Fx=2200.0,
        Fy=180.0,
        wear_rate=0.012,
        wear_cum=2.4,
        twp_pm10_rate=0.0003,
        regen_share=0.62,
    )
    blob = msg.model_dump_json()
    restored = TyreSnapshot.model_validate_json(blob)
    assert restored == msg


@pytest.mark.parametrize("regen_share", [-0.01, 1.5])
def test_tyre_snapshot_regen_share_bounds(regen_share: float) -> None:
    with pytest.raises(ValidationError):
        TyreSnapshot(
            cycle_t_s=0.0,
            corner=Corner.FR,
            slip_long=0.0,
            slip_lat=0.0,
            Fz=4000.0,
            Fx=0.0,
            Fy=0.0,
            wear_rate=0.0,
            wear_cum=0.0,
            twp_pm10_rate=0.0,
            regen_share=regen_share,
        )


# ---------------------------------------------------------------------------
# AeroSnapshot
# ---------------------------------------------------------------------------
def test_aero_snapshot_default_status_is_ok() -> None:
    msg = AeroSnapshot(
        cycle_t_s=1.0,
        shutter_angle=0.5,
        shutter_rate=0.1,
        cd_predicted=0.231,
        cd_baseline=0.235,
        mpc_solve_ms=12.7,
        thermal_proxy=323.0,
        energy_delta_kwh_per_100km=-0.18,
    )
    assert msg.mpc_status is MpcStatus.OK


def test_aero_snapshot_explicit_ampc_fallback() -> None:
    msg = AeroSnapshot(
        cycle_t_s=1.0,
        shutter_angle=0.5,
        shutter_rate=0.1,
        cd_predicted=0.231,
        cd_baseline=0.235,
        mpc_solve_ms=0.4,
        mpc_status=MpcStatus.AMPC_FALLBACK,
        thermal_proxy=323.0,
        energy_delta_kwh_per_100km=-0.18,
    )
    assert msg.mpc_status is MpcStatus.AMPC_FALLBACK


# ---------------------------------------------------------------------------
# RangeSnapshot
# ---------------------------------------------------------------------------
def test_range_snapshot_band_ordering_not_enforced_at_schema_level() -> None:
    """Schema permits any ordering; the EKF is responsible for ``low <= high``.

    This is a documentation test — if a future contributor adds a
    constraint that low <= high at schema level, they should update this
    test rather than silently break downstream consumers.
    """
    msg = RangeSnapshot(
        cycle_t_s=1.0,
        crr_FL=0.009,
        crr_FR=0.0091,
        crr_RL=0.0095,
        crr_RR=0.0096,
        crr_var_FL=1e-6,
        crr_var_FR=1e-6,
        crr_var_RL=1e-6,
        crr_var_RR=1e-6,
        mass_correction_kg=12.5,
        range_remaining_km=412.0,
        range_band_low_km=405.0,
        range_band_high_km=420.0,
    )
    assert msg.range_band_low_km <= msg.range_band_high_km


# ---------------------------------------------------------------------------
# Heartbeat
# ---------------------------------------------------------------------------
def test_heartbeat_default_subsystem_status() -> None:
    hb = Heartbeat(
        cycle_t_s=0.0,
        git_sha="abcdef0",
        version="0.1.0-w1",
    )
    assert hb.subsystem_status == SubsystemStatuses(
        regenwear=SubsystemHealth.OK,
        aeroshutter=SubsystemHealth.OK,
        wheelrange=SubsystemHealth.OK,
    )
    assert hb.replay_mode is False


# ---------------------------------------------------------------------------
# message_kind
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("msg_factory", "expected"),
    [
        (
            lambda: TyreSnapshot(
                cycle_t_s=0.0,
                corner=Corner.FL,
                slip_long=0,
                slip_lat=0,
                Fz=4000,
                Fx=0,
                Fy=0,
                wear_rate=0,
                wear_cum=0,
                twp_pm10_rate=0,
                regen_share=0,
            ),
            "tyre",
        ),
        (
            lambda: AeroSnapshot(
                cycle_t_s=0.0,
                shutter_angle=0,
                shutter_rate=0,
                cd_predicted=0.23,
                cd_baseline=0.23,
                mpc_solve_ms=10,
                thermal_proxy=300,
                energy_delta_kwh_per_100km=0,
            ),
            "aero",
        ),
        (
            lambda: RangeSnapshot(
                cycle_t_s=0.0,
                crr_FL=0.009,
                crr_FR=0.009,
                crr_RL=0.009,
                crr_RR=0.009,
                crr_var_FL=1e-6,
                crr_var_FR=1e-6,
                crr_var_RL=1e-6,
                crr_var_RR=1e-6,
                mass_correction_kg=0,
                range_remaining_km=400,
                range_band_low_km=395,
                range_band_high_km=405,
            ),
            "range",
        ),
        (
            lambda: Heartbeat(cycle_t_s=0.0, git_sha="x", version="y"),
            "heartbeat",
        ),
    ],
)
def test_message_kind(msg_factory, expected) -> None:
    assert message_kind(msg_factory()) == expected
