"""Smoke tests for the Streamlit dashboard helpers.

We don't drive Streamlit headlessly here (would require ScriptRunContext
and is brittle); instead we test the pure-data helpers + ensure the
module imports cleanly so nothing is broken.
"""

from __future__ import annotations

from pathlib import Path

from axiom_w.dashboard.app import load_records, to_dataframe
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
            slip_long=0.01, slip_lat=0.0, Fz=4500.0, Fx=10.0, Fy=2.0,
            wear_rate=0.05, wear_cum=0.5, twp_pm10_rate=0.003,
            regen_share=0.0,
        ),
        AeroSnapshot(
            cycle_t_s=0.5, shutter_angle=0.5, shutter_rate=0.1,
            cd_predicted=0.231, cd_baseline=0.232,
            mpc_solve_ms=2.0, mpc_status=MpcStatus.OK,
            thermal_proxy=315.0, energy_delta_kwh_per_100km=-0.05,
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


def test_load_records_buckets_by_kind(tmp_path: Path) -> None:
    fp = tmp_path / "r.jsonl"
    with fp.open("w") as fh:
        for m in _example_messages():
            _emit(fh, m)

    rec = load_records(fp, fp.stat().st_mtime_ns)
    assert len(rec["tyre"]) == 1
    assert len(rec["aero"]) == 1
    assert len(rec["range"]) == 1
    assert len(rec["heartbeat"]) == 1


def test_load_records_empty_when_no_file(tmp_path: Path) -> None:
    rec = load_records(tmp_path / "missing.jsonl", 0)
    assert rec == {"tyre": [], "aero": [], "range": [], "heartbeat": []}


def test_to_dataframe_handles_empty() -> None:
    df = to_dataframe([])
    assert df.empty


def test_to_dataframe_drops_columns() -> None:
    msgs = _example_messages()[:1]
    df = to_dataframe(msgs, drop_cols=["timestamp"])
    assert "timestamp" not in df.columns
    assert "cycle_t_s" in df.columns
