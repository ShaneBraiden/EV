"""Tests for the SupabaseWriter (JSONL fallback path)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from axiom_w.simbus import SimBus
from axiom_w.telemetry.schema import (
    AeroSnapshot,
    Corner,
    Heartbeat,
    MpcStatus,
    SubsystemStatuses,
    TyreSnapshot,
)
from axiom_w.telemetry.supabase_writer import SupabaseWriter


def _example_messages():
    return [
        TyreSnapshot(
            cycle_t_s=0.0,
            corner=Corner.FL,
            slip_long=0.0, slip_lat=0.0, Fz=4500.0,
            Fx=0.0, Fy=0.0, wear_rate=0.1, wear_cum=0.1,
            twp_pm10_rate=0.005, regen_share=0.0,
        ),
        AeroSnapshot(
            cycle_t_s=0.0,
            shutter_angle=0.5, shutter_rate=0.1,
            cd_predicted=0.231, cd_baseline=0.232,
            mpc_solve_ms=2.0, mpc_status=MpcStatus.OK,
            thermal_proxy=315.0, energy_delta_kwh_per_100km=-0.05,
        ),
        Heartbeat(
            cycle_t_s=0.0, git_sha="abc", version="0.1.0-w1",
            subsystem_status=SubsystemStatuses(),
            replay_mode=False,
        ),
    ]


@pytest.mark.asyncio
async def test_jsonl_fallback_writes_all_messages(tmp_path: Path) -> None:
    """Without SUPABASE_URL, the writer should write every message to JSONL."""
    out = tmp_path / "out.jsonl"
    writer = SupabaseWriter(
        url=None,
        anon_key=None,
        jsonl_path=out,
        batch_interval_ms=10,
    )
    assert writer.use_supabase is False

    bus = SimBus()
    chan = bus.channel("telemetry")
    # Subscribe synchronously before the producer runs.
    sub = chan.subscribe(label="test")

    msgs = _example_messages()

    async def producer() -> None:
        for m in msgs:
            await chan.publish(m)
        await chan.close()

    counts_task = asyncio.create_task(writer.run(sub))
    await producer()
    counts = await asyncio.wait_for(counts_task, timeout=2.0)
    await bus.shutdown()

    assert counts["tyre"] == 1
    assert counts["aero"] == 1
    assert counts["heartbeat"] == 1
    assert counts["spilled"] == 0

    lines = out.read_text().strip().splitlines()
    assert len(lines) == 3
    kinds = [json.loads(line)["kind"] for line in lines]
    assert kinds == ["tyre", "aero", "heartbeat"]


@pytest.mark.asyncio
async def test_jsonl_appends_on_repeated_runs(tmp_path: Path) -> None:
    out = tmp_path / "append.jsonl"

    bus1 = SimBus()
    chan1 = bus1.channel("c1")
    sub1 = chan1.subscribe(label="t1")
    writer1 = SupabaseWriter(jsonl_path=out, batch_interval_ms=5)
    t1 = asyncio.create_task(writer1.run(sub1))
    await chan1.publish(_example_messages()[0])
    await chan1.close()
    await t1

    bus2 = SimBus()
    chan2 = bus2.channel("c2")
    sub2 = chan2.subscribe(label="t2")
    writer2 = SupabaseWriter(jsonl_path=out, batch_interval_ms=5)
    t2 = asyncio.create_task(writer2.run(sub2))
    await chan2.publish(_example_messages()[0])
    await chan2.close()
    await t2

    lines = out.read_text().strip().splitlines()
    assert len(lines) == 2
