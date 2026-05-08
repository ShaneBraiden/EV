"""Local replay endpoint — mirrors ``frontend/api/replay/[kind].ts``.

When the React app or the Compose Android stub runs against the local
FastAPI backend (no Supabase, no Vercel), this endpoint serves the
deterministic replay JSONL with the same cursor-based polling shape the
Vercel Edge Function uses, so frontend code is identical in either mode.

Endpoints
---------
``GET /api/replay/<kind>``  where ``kind ∈ {tyre, aero, range, heartbeat, all}``

Query parameters
----------------
``after_idx``  cursor by absolute index into the kind-filtered list
``since``      only records strictly after this ``cycle_t_s`` (seconds)
``limit``      cap at this many records (default 1000, max 5000)

Response shape (matches the Vercel function exactly):

    {
      "kind": str,
      "count": int,
      "next_after_idx": int | null,
      "records": [{kind, payload}, ...]
    }
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from threading import Lock
from typing import Final

from fastapi import APIRouter, HTTPException, Query

router = APIRouter()

VALID_KINDS: Final[set[str]] = {"tyre", "aero", "range", "heartbeat", "all"}
MAX_LIMIT: Final[int] = 5000

DEFAULT_REPLAY_PATH = Path(
    os.environ.get("AXIOM_W_REPLAY_PATH", "results/replay/wltc_90s.jsonl")
)

_lock = Lock()
_cached_path: Path | None = None
_cached_mtime_ns: int | None = None
_cached_records: list[dict] = []


def _records_for(path: Path) -> list[dict]:
    """Read + cache the replay JSONL keyed by mtime."""
    global _cached_path, _cached_mtime_ns, _cached_records
    with _lock:
        if not path.exists():
            return []
        mtime_ns = path.stat().st_mtime_ns
        if path == _cached_path and mtime_ns == _cached_mtime_ns:
            return _cached_records
        records: list[dict] = []
        with path.open() as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(obj, dict) and "kind" in obj and "payload" in obj:
                    records.append(obj)
        _cached_path = path
        _cached_mtime_ns = mtime_ns
        _cached_records = records
        return records


@router.get("/{kind}")
async def replay(
    kind: str,
    after_idx: int | None = Query(default=None, ge=-1),
    since: float | None = Query(default=None, ge=0.0),
    limit: int = Query(default=1000, ge=1, le=MAX_LIMIT),
) -> dict[str, object]:
    """Paginated replay records, same shape as the Vercel Edge Function.

    See the Vercel function at ``frontend/api/replay/[kind].ts`` for the
    canonical contract — both implementations must stay in sync.
    """
    k = kind.lower()
    if k not in VALID_KINDS:
        raise HTTPException(
            status_code=400,
            detail=f"kind must be one of {sorted(VALID_KINDS)}",
        )

    path = DEFAULT_REPLAY_PATH
    all_records = _records_for(path)
    if not all_records:
        raise HTTPException(
            status_code=503,
            detail=(
                f"No replay JSONL at {path}. Run "
                "`python -m axiom_w.cli.make_replay --cycle wltc "
                "--vehicle 2020_tesla_model_3` and try again."
            ),
        )

    # Filter by kind first, retaining absolute indices.
    matches: list[tuple[int, dict]] = []
    for i, rec in enumerate(all_records):
        if k == "all" or rec.get("kind") == k:
            matches.append((i, rec))

    start = 0
    if after_idx is not None:
        for j, (idx, _rec) in enumerate(matches):
            if idx > after_idx:
                start = j
                break
            start = j + 1
    elif since is not None:
        for j, (_idx, rec) in enumerate(matches):
            t = rec.get("payload", {}).get("cycle_t_s")
            if isinstance(t, (int, float)) and t > since:
                start = j
                break
            start = j + 1

    slice_ = matches[start : start + limit]
    next_after = slice_[-1][0] if (slice_ and start + limit < len(matches)) else None

    return {
        "kind": k,
        "count": len(slice_),
        "next_after_idx": next_after,
        "records": [rec for _idx, rec in slice_],
    }


def clear_cache() -> None:
    """Used by tests to force a re-read on the next call."""
    global _cached_path, _cached_mtime_ns, _cached_records
    with _lock:
        _cached_path = None
        _cached_mtime_ns = None
        _cached_records = []
