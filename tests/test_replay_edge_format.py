"""Verify the JSONL produced by make_replay matches the format the Vercel
edge function expects.

The edge function reads each line as `{"kind": str, "payload": object}`.
Confirm the make_replay output line shape.
"""

from __future__ import annotations

import json
from pathlib import Path

from axiom_w.cli.make_replay import _emit
from axiom_w.telemetry.schema import (
    AeroSnapshot,
    Corner,
    Heartbeat,
    MpcStatus,
    RangeSnapshot,
    SubsystemStatuses,
    TyreSnapshot,
)


def _example_messages():
    return [
        TyreSnapshot(
            cycle_t_s=0.5, corner=Corner.FL,
            slip_long=0.0, slip_lat=0.0, Fz=4500.0, Fx=0.0, Fy=0.0,
            wear_rate=0.05, wear_cum=0.5, twp_pm10_rate=0.003,
            regen_share=0.0,
        ),
        AeroSnapshot(
            cycle_t_s=0.5, shutter_angle=0.0, shutter_rate=0.0,
            cd_predicted=0.232, cd_baseline=0.232,
            mpc_solve_ms=1.0, mpc_status=MpcStatus.OK,
            thermal_proxy=298.0, energy_delta_kwh_per_100km=0.0,
        ),
        RangeSnapshot(
            cycle_t_s=0.5,
            crr_FL=0.009, crr_FR=0.009, crr_RL=0.009, crr_RR=0.009,
            crr_var_FL=1e-6, crr_var_FR=1e-6, crr_var_RL=1e-6, crr_var_RR=1e-6,
            mass_correction_kg=0.0,
            range_remaining_km=370.0,
            range_band_low_km=355.0, range_band_high_km=385.0,
        ),
        Heartbeat(
            cycle_t_s=0.5, git_sha="abc", version="0.1.0-w1",
            subsystem_status=SubsystemStatuses(), replay_mode=True,
        ),
    ]


def test_emit_writes_valid_jsonl_with_kind_payload(tmp_path: Path) -> None:
    fp = tmp_path / "r.jsonl"
    with fp.open("w") as fh:
        for m in _example_messages():
            _emit(fh, m)

    lines = fp.read_text().strip().splitlines()
    assert len(lines) == 4

    expected_kinds = ["tyre", "aero", "range", "heartbeat"]
    for line, expected_kind in zip(lines, expected_kinds, strict=True):
        rec = json.loads(line)
        assert rec["kind"] == expected_kind
        assert isinstance(rec["payload"], dict)
        # Edge-function-friendly: cycle_t_s on the payload.
        assert "cycle_t_s" in rec["payload"]
        # No extra fields outside this contract.
        assert set(rec.keys()) == {"kind", "payload"}
