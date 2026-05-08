"""Tyres-page REST router."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Query

from backend.app import replay_store

router = APIRouter()


@router.get("/latest")
async def latest() -> dict[str, object]:
    """Return the most recent 4-corner TyreSnapshot."""
    msgs = replay_store.history("tyre", limit=4)
    by_corner = {}
    for m in msgs:
        by_corner[m.corner.value] = m.model_dump(mode="json")
    return {
        "now_utc": datetime.now(UTC).isoformat(timespec="milliseconds"),
        "source": "replay" if replay_store.is_replay_loaded() else "live",
        "corners": by_corner,
    }


@router.get("/history")
async def history(limit: int = Query(200, ge=1, le=1000)) -> dict[str, object]:
    """Return up to ``limit`` recent TyreSnapshots."""
    msgs = replay_store.history("tyre", limit=limit)
    return {
        "count": len(msgs),
        "snapshots": [m.model_dump(mode="json") for m in msgs],
    }
