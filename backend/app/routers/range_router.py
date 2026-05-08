"""Range-page REST router."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Query

from backend.app import replay_store

router = APIRouter()


@router.get("/latest")
async def latest() -> dict[str, object]:
    """Return the most recent RangeSnapshot."""
    msg = replay_store.latest("range")
    return {
        "now_utc": datetime.now(UTC).isoformat(timespec="milliseconds"),
        "source": "replay" if replay_store.is_replay_loaded() else "live",
        "snapshot": msg.model_dump(mode="json") if msg else None,
    }


@router.get("/history")
async def history(limit: int = Query(200, ge=1, le=1000)) -> dict[str, object]:
    """Return up to ``limit`` recent RangeSnapshots."""
    msgs = replay_store.history("range", limit=limit)
    return {
        "count": len(msgs),
        "snapshots": [m.model_dump(mode="json") for m in msgs],
    }
