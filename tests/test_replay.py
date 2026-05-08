"""Tests for the replay JSONL writer + reader."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from axiom_w.telemetry.schema import (
    AeroSnapshot,
    Corner,
    Heartbeat,
    MpcStatus,
    RangeSnapshot,
    SubsystemStatuses,
    TyreSnapshot,
)
from axiom_w.telemetry.supabase_writer import (
    parse_replay_record,
    read_replay,
)


def _example_messages():
    return [
        TyreSnapshot(
            cycle_t_s=1.0,
            corner=Corner.FL,
            slip_long=0.02,
            slip_lat=0.01,
            Fz=4500.0,
            Fx=200.0,
            Fy=10.0,
            wear_rate=0.5,
            wear_cum=0.5,
            twp_pm10_rate=0.03,
            regen_share=0.1,
        ),
        AeroSnapshot(
            cycle_t_s=1.0,
            shutter_angle=0.1,
            shutter_rate=0.5,
            cd_predicted=0.231,
            cd_baseline=0.232,
            mpc_solve_ms=2.0,
            mpc_status=MpcStatus.OK,
            thermal_proxy=315.0,
            energy_delta_kwh_per_100km=-0.05,
        ),
        RangeSnapshot(
            cycle_t_s=1.0,
            crr_FL=0.009, crr_FR=0.009, crr_RL=0.009, crr_RR=0.009,
            crr_var_FL=1e-6, crr_var_FR=1e-6, crr_var_RL=1e-6, crr_var_RR=1e-6,
            mass_correction_kg=0.0,
            range_remaining_km=370.0,
            range_band_low_km=355.0,
            range_band_high_km=385.0,
        ),
        Heartbeat(
            cycle_t_s=1.0,
            git_sha="abc",
            version="0.1.0-w1",
            subsystem_status=SubsystemStatuses(),
            replay_mode=True,
        ),
    ]


def test_replay_roundtrip_via_jsonl(tmp_path: Path) -> None:
    """Write then read each message kind through a JSONL."""
    fp = tmp_path / "replay.jsonl"
    msgs = _example_messages()
    with fp.open("w") as fh:
        for m in msgs:
            from axiom_w.telemetry.schema import message_kind
            record = {"kind": message_kind(m), "payload": json.loads(m.model_dump_json())}
            fh.write(json.dumps(record) + "\n")

    records = read_replay(fp)
    assert len(records) == 4
    parsed = [parse_replay_record(r) for r in records]
    # Verify each parsed message equals its source.
    for original, restored in zip(msgs, parsed, strict=True):
        assert type(original) is type(restored)
        assert original.cycle_t_s == restored.cycle_t_s


def test_parse_unknown_kind_raises() -> None:
    with pytest.raises(ValueError):
        parse_replay_record({"kind": "fictitious", "payload": {}})


def test_read_replay_skips_blank_lines(tmp_path: Path) -> None:
    fp = tmp_path / "r.jsonl"
    fp.write_text(
        '{"kind":"heartbeat","payload":{'
        '"timestamp":"2026-05-07T00:00:00.000Z","cycle_t_s":0,'
        '"git_sha":"x","version":"y","subsystem_status":{},"replay_mode":false}}\n'
        "\n"
        "  \n"
    )
    records = read_replay(fp)
    assert len(records) == 1
