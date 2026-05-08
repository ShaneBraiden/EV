"""Tests for the AeroShutter loop driver and AMPC distillation."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from axiom_w.aeroshutter.ampc_distill import (
    AmpcInput,
    _sample_envelope,
    predict,
)
from axiom_w.aeroshutter.loop import LoopConfig, run as loop_run
from axiom_w.simbus import SimBus
from axiom_w.telemetry.schema import AeroSnapshot, MpcStatus


# ---------------------------------------------------------------------------
# AMPC distillation
# ---------------------------------------------------------------------------
def test_envelope_sample_shape_and_bounds() -> None:
    X = _sample_envelope(100, seed=7)
    assert X.shape == (100, 5)
    # Bounds — see _sample_envelope docstring.
    assert (X[:, 0] >= 0).all() and (X[:, 0] <= 1.5708).all()
    assert (X[:, 1] >= 298).all() and (X[:, 1] <= 410).all()
    assert (X[:, 2] >= 0).all() and (X[:, 2] <= 35).all()
    assert (X[:, 3] >= -0.4).all() and (X[:, 3] <= 0.4).all()
    assert (X[:, 4] >= 0).all() and (X[:, 4] <= 1).all()


def test_envelope_sample_deterministic_under_seed() -> None:
    a = _sample_envelope(50, seed=7)
    b = _sample_envelope(50, seed=7)
    assert (a == b).all()


def test_predict_with_missing_model_returns_zero() -> None:
    res = predict(Path("/no/such/file.pkl"), AmpcInput(0, 300, 0, 0, 0))
    assert res.shutter_rate_rps == 0.0


# ---------------------------------------------------------------------------
# Loop driver
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_loop_publishes_aero_snapshots() -> None:
    bus = SimBus()
    chan = bus.channel("aero")
    sub = chan.subscribe(label="test")

    received: list[AeroSnapshot] = []

    async def consume() -> None:
        async with sub:
            async for msg in sub:
                received.append(msg)

    consumer = asyncio.create_task(consume())

    async def forecast(_t: float):
        return (15.0, 0.05, 0.5)

    counters = await loop_run(
        bus,
        forecast_provider=forecast,
        loop_cfg=LoopConfig(loop_ms=100),
        duration_s=0.5,
    )
    await asyncio.sleep(0.05)
    await bus.shutdown()
    try:
        await asyncio.wait_for(consumer, timeout=0.5)
    except (asyncio.TimeoutError, asyncio.CancelledError):
        consumer.cancel()

    assert counters["ticks"] >= 4
    assert len(received) >= 4
    assert all(isinstance(m, AeroSnapshot) for m in received)


@pytest.mark.asyncio
async def test_loop_use_ampc_force_path() -> None:
    """Forcing AMPC path emits status=ampc_fallback on every snapshot."""
    bus = SimBus()
    chan = bus.channel("aero")
    sub = chan.subscribe(label="test")

    received: list[AeroSnapshot] = []

    async def consume() -> None:
        async with sub:
            async for msg in sub:
                received.append(msg)

    consumer = asyncio.create_task(consume())

    async def forecast(_t: float):
        return (10.0, 0.0, 0.5)

    await loop_run(
        bus,
        forecast_provider=forecast,
        loop_cfg=LoopConfig(loop_ms=100, use_ampc=True),
        duration_s=0.3,
    )
    await asyncio.sleep(0.05)
    await bus.shutdown()
    try:
        await asyncio.wait_for(consumer, timeout=0.5)
    except (asyncio.TimeoutError, asyncio.CancelledError):
        consumer.cancel()

    assert received
    for m in received:
        assert m.mpc_status is MpcStatus.AMPC_FALLBACK
