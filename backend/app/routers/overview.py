"""Overview-page REST router.

Returns the current aggregate KPIs (wear gain, Cd reduction, range gain)
computed from the *latest* TyreSnapshot, AeroSnapshot, and RangeSnapshot
in the replay store (or Postgres when wired up).

The frontend subscribes to Supabase Realtime for live updates; these REST
endpoints exist for the deck's "we have a real API" slide and for the
W7 dry-run failure rehearsal where Realtime is intentionally killed.
"""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter

from backend.app import replay_store

router = APIRouter()


@router.get("/latest")
async def latest() -> dict[str, object]:
    """Return aggregate KPIs from the most recent telemetry records."""
    aero = replay_store.latest("aero")
    rng = replay_store.latest("range")
    tyre_msgs = replay_store.history("tyre", limit=4)

    wear_gain_pct: float | None = None
    if tyre_msgs:
        cum = sum(t.wear_cum for t in tyre_msgs)
        wear_gain_pct = round(cum, 3)

    cd_reduction_counts: float | None = None
    if aero is not None:
        cd_reduction_counts = round((aero.cd_baseline - aero.cd_predicted) * 1000, 2)

    range_remaining_km: float | None = None
    if rng is not None:
        range_remaining_km = round(rng.range_remaining_km, 1)

    return {
        "now_utc": datetime.now(UTC).isoformat(timespec="milliseconds"),
        "source": "replay" if replay_store.is_replay_loaded() else "live",
        "kpi": {
            "wear_cum_mg_4corner": wear_gain_pct,
            "cd_reduction_counts": cd_reduction_counts,
            "range_remaining_km": range_remaining_km,
        },
    }
