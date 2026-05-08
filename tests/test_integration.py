"""Integration tests — exercise the full simbus + subsystem pipeline.

These are quick smoke tests that verify the W4 mid-checkpoint criterion:
all three subsystems running end-to-end in one process, exchanging real
data through the simbus.
"""

from __future__ import annotations

import asyncio

import pytest

from axiom_w.aeroshutter.mpc import AeroShutterMPC, MpcConfig
from axiom_w.cli.run_demo import _PipelineState, _step
from axiom_w.simbus import SimBus
from axiom_w.telemetry.schema import (
    AeroSnapshot,
    Heartbeat,
    RangeSnapshot,
    TyreSnapshot,
)
from axiom_w.vehicle.fastsim_runner import CycleSpec, VehicleSpec, mock_cycle


@pytest.mark.asyncio
async def test_pipeline_publishes_all_message_kinds() -> None:
    """Run a 3-second mock cycle and verify all subsystems produce messages."""
    df = mock_cycle(VehicleSpec(name="2020_tesla_model_3"), CycleSpec(name="wltc"), duration_s=3)

    bus = SimBus()
    chan_tyre = bus.channel("tyre")
    chan_aero = bus.channel("aero")
    chan_range = bus.channel("range")

    received: dict[str, list] = {"tyre": [], "aero": [], "range": []}

    # Subscribe synchronously before spawning consumer tasks (see run_demo.py
    # for the rationale: the producer never yields).
    sub_tyre = chan_tyre.subscribe(label="test:tyre")
    sub_aero = chan_aero.subscribe(label="test:aero")
    sub_range = chan_range.subscribe(label="test:range")

    async def consume(sub, key: str) -> None:
        async with sub:
            async for msg in sub:
                received[key].append(msg)

    tasks = [
        asyncio.create_task(consume(sub_tyre, "tyre")),
        asyncio.create_task(consume(sub_aero, "aero")),
        asyncio.create_task(consume(sub_range, "range")),
    ]

    state = _PipelineState()
    mpc = AeroShutterMPC(MpcConfig(horizon_steps=5, step_ms=200, solver_max_iter=15))
    for i, row in df.iterrows():
        msgs = _step(
            state,
            t_s=float(row["t_s"]),
            speed_mps=float(row["speed_mps"]),
            accel_mps2=float(row["accel_mps2"]),
            motor_torque_nm=float(row["motor_torque_nm"]),
            regen_power_w=float(row["regen_power_w"]),
            friction_brake_w=float(row["friction_brake_w"]),
            soc=float(row["soc"]),
            yaw_rate_rps=float(row["yaw_rate_rps"]),
            ride_height_proxy=float(row["ride_height_proxy"]),
            mpc=mpc,
            publish_tick=(i % 2 == 0),
        )
        for tm in msgs["tyres"]:
            await chan_tyre.publish(tm)
        if msgs["aero"] is not None:
            await chan_aero.publish(msgs["aero"])
        if msgs["range"] is not None:
            await chan_range.publish(msgs["range"])

    await asyncio.sleep(0.05)
    await bus.shutdown()
    for t in tasks:
        try:
            await asyncio.wait_for(t, timeout=0.5)
        except (asyncio.TimeoutError, asyncio.CancelledError):
            t.cancel()

    # Assertions.
    # 3 ticks × 4 corners = 12 tyre messages.
    assert len(received["tyre"]) == 12
    assert all(isinstance(m, TyreSnapshot) for m in received["tyre"])
    # Aero published every other tick.
    assert len(received["aero"]) >= 1
    assert all(isinstance(m, AeroSnapshot) for m in received["aero"])
    # Range published at most once in 3 s (1 Hz, first publish at t=1).
    assert len(received["range"]) >= 1
    assert all(isinstance(m, RangeSnapshot) for m in received["range"])


def test_mock_cycle_is_deterministic() -> None:
    """Same (vehicle, cycle, duration) → same DataFrame. R2 mitigation."""
    df1 = mock_cycle(VehicleSpec(name="2020_tesla_model_3"), CycleSpec(name="wltc"), duration_s=10)
    df2 = mock_cycle(VehicleSpec(name="2020_tesla_model_3"), CycleSpec(name="wltc"), duration_s=10)
    assert df1.equals(df2)


def test_mock_cycle_has_canonical_columns() -> None:
    df = mock_cycle(VehicleSpec(name="2020_tesla_model_3"), CycleSpec(name="wltc"), duration_s=5)
    expected = {
        "t_s",
        "speed_mps",
        "accel_mps2",
        "motor_torque_nm",
        "regen_power_w",
        "friction_brake_w",
        "soc",
        "energy_used_kwh",
        "yaw_rate_rps",
        "ride_height_proxy",
    }
    assert set(df.columns) == expected
