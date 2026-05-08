"""Tests for the FastAPI backend routers (replay-store path)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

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


@pytest.fixture()
def replay_jsonl(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Write a small replay JSONL and point the backend at it."""
    fp = tmp_path / "replay.jsonl"
    msgs = [
        TyreSnapshot(
            cycle_t_s=1.0, corner=Corner.FL,
            slip_long=0.02, slip_lat=0.0, Fz=4500.0, Fx=200.0, Fy=10.0,
            wear_rate=0.5, wear_cum=0.5, twp_pm10_rate=0.03, regen_share=0.0,
        ),
        AeroSnapshot(
            cycle_t_s=1.0, shutter_angle=0.5, shutter_rate=0.1,
            cd_predicted=0.231, cd_baseline=0.232,
            mpc_solve_ms=2.0, mpc_status=MpcStatus.OK,
            thermal_proxy=315.0, energy_delta_kwh_per_100km=-0.05,
        ),
        RangeSnapshot(
            cycle_t_s=1.0,
            crr_FL=0.009, crr_FR=0.009, crr_RL=0.009, crr_RR=0.009,
            crr_var_FL=1e-6, crr_var_FR=1e-6, crr_var_RL=1e-6, crr_var_RR=1e-6,
            mass_correction_kg=0.0,
            range_remaining_km=370.0,
            range_band_low_km=355.0, range_band_high_km=385.0,
        ),
        Heartbeat(
            cycle_t_s=1.0, git_sha="abc", version="0.1.0-w1",
            subsystem_status=SubsystemStatuses(), replay_mode=True,
        ),
    ]
    with fp.open("w") as fh:
        for m in msgs:
            _emit(fh, m)
    monkeypatch.setenv("AXIOM_W_REPLAY_PATH", str(fp))

    # Force the replay store to re-load with the new env path.
    from backend.app import replay_store
    replay_store.clear_cache()
    return fp


@pytest.fixture()
def client(replay_jsonl: Path) -> TestClient:
    # Reload replay_store too: it reads the env path lazily on first call.
    from backend.app import replay_store
    # Override default path constant to take effect.
    replay_store.DEFAULT_REPLAY_PATH = replay_jsonl

    from backend.app.main import app
    return TestClient(app)


def test_healthz(client: TestClient) -> None:
    r = client.get("/healthz")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["service"] == "axiom-w-backend"


def test_overview_latest(client: TestClient) -> None:
    r = client.get("/overview/latest")
    assert r.status_code == 200
    body = r.json()
    assert body["source"] == "replay"
    assert body["kpi"]["range_remaining_km"] == 370.0
    assert body["kpi"]["cd_reduction_counts"] == 1.0


def test_tyres_latest(client: TestClient) -> None:
    r = client.get("/tyres/latest")
    assert r.status_code == 200
    body = r.json()
    assert "FL" in body["corners"]
    assert body["corners"]["FL"]["wear_cum"] == 0.5


def test_aero_latest(client: TestClient) -> None:
    r = client.get("/aero/latest")
    assert r.status_code == 200
    body = r.json()
    assert body["snapshot"]["shutter_angle"] == 0.5
    assert body["snapshot"]["mpc_status"] == "ok"


def test_range_latest(client: TestClient) -> None:
    r = client.get("/range/latest")
    assert r.status_code == 200
    body = r.json()
    assert body["snapshot"]["range_remaining_km"] == 370.0


def test_aero_history_limit(client: TestClient) -> None:
    r = client.get("/aero/history?limit=10")
    assert r.status_code == 200
    body = r.json()
    assert body["count"] == 1
