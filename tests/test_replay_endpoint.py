"""Tests for the FastAPI /api/replay/<kind> endpoint.

Mirrors the Vercel Edge Function contract; both implementations must
respond with the same shape so frontend code is identical in either mode.
"""

from __future__ import annotations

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
    """Write a small replay JSONL and re-point the backend's caches."""
    fp = tmp_path / "replay.jsonl"
    msgs = [
        # 4 corners at t=1
        TyreSnapshot(
            cycle_t_s=1.0, corner=Corner.FL,
            slip_long=0.02, slip_lat=0.0, Fz=4500.0, Fx=200.0, Fy=10.0,
            wear_rate=0.5, wear_cum=0.5, twp_pm10_rate=0.03, regen_share=0.0,
        ),
        TyreSnapshot(
            cycle_t_s=1.0, corner=Corner.FR,
            slip_long=0.02, slip_lat=0.0, Fz=4500.0, Fx=200.0, Fy=10.0,
            wear_rate=0.5, wear_cum=0.5, twp_pm10_rate=0.03, regen_share=0.0,
        ),
        AeroSnapshot(
            cycle_t_s=1.0, shutter_angle=0.5, shutter_rate=0.1,
            cd_predicted=0.231, cd_baseline=0.232,
            mpc_solve_ms=2.0, mpc_status=MpcStatus.OK,
            thermal_proxy=315.0, energy_delta_kwh_per_100km=-0.05,
        ),
        AeroSnapshot(
            cycle_t_s=2.0, shutter_angle=0.6, shutter_rate=0.1,
            cd_predicted=0.230, cd_baseline=0.232,
            mpc_solve_ms=2.0, mpc_status=MpcStatus.OK,
            thermal_proxy=320.0, energy_delta_kwh_per_100km=-0.06,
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

    # Point both stores at the new path + bust their caches.
    from backend.app import replay_store
    from backend.app.routers import replay as replay_router

    replay_store.DEFAULT_REPLAY_PATH = fp
    replay_store.clear_cache()
    replay_router.DEFAULT_REPLAY_PATH = fp
    replay_router.clear_cache()
    return fp


@pytest.fixture()
def client(replay_jsonl: Path) -> TestClient:  # noqa: ARG001
    from backend.app.main import app
    return TestClient(app)


def test_replay_tyre_kind_returns_only_tyre(client: TestClient) -> None:
    r = client.get("/api/replay/tyre")
    assert r.status_code == 200
    body = r.json()
    assert body["kind"] == "tyre"
    assert body["count"] == 2
    assert all(rec["kind"] == "tyre" for rec in body["records"])


def test_replay_all_returns_everything(client: TestClient) -> None:
    r = client.get("/api/replay/all")
    assert r.status_code == 200
    body = r.json()
    assert body["count"] == 6
    kinds = [rec["kind"] for rec in body["records"]]
    assert kinds == ["tyre", "tyre", "aero", "aero", "range", "heartbeat"]


def test_replay_after_idx_advances_cursor(client: TestClient) -> None:
    r1 = client.get("/api/replay/aero", params={"after_idx": -1, "limit": 1})
    assert r1.status_code == 200
    body1 = r1.json()
    assert body1["count"] == 1
    next_idx = body1["next_after_idx"]
    assert next_idx is not None

    r2 = client.get("/api/replay/aero", params={"after_idx": next_idx, "limit": 10})
    body2 = r2.json()
    assert body2["count"] == 1
    assert body2["records"][0]["payload"]["cycle_t_s"] == 2.0


def test_replay_since_filter(client: TestClient) -> None:
    r = client.get("/api/replay/aero", params={"since": 1.5})
    assert r.status_code == 200
    body = r.json()
    assert body["count"] == 1
    assert body["records"][0]["payload"]["cycle_t_s"] == 2.0


def test_replay_unknown_kind_400(client: TestClient) -> None:
    r = client.get("/api/replay/banana")
    assert r.status_code == 400


def test_replay_limit_bounds(client: TestClient) -> None:
    r = client.get("/api/replay/all", params={"limit": 0})
    assert r.status_code == 422
    r = client.get("/api/replay/all", params={"limit": 99999})
    assert r.status_code == 422


def test_replay_response_shape_matches_vercel_contract(client: TestClient) -> None:
    r = client.get("/api/replay/range")
    body = r.json()
    # Vercel function returns exactly these top-level keys.
    assert set(body.keys()) == {"kind", "count", "next_after_idx", "records"}
    # Each record is {kind, payload}.
    for rec in body["records"]:
        assert set(rec.keys()) == {"kind", "payload"}
