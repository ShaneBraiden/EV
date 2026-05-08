"""Process-level cache of the deterministic replay JSONL.

The backend's per-section ``/latest`` endpoints prefer Postgres (when an
asyncpg pool is configured), but always have the replay store as a
fallback so ``make demo`` works without provisioning Supabase. This is
the W7 dry-run failure-mode rehearsal in code form.
"""

from __future__ import annotations

import os
from collections import defaultdict
from pathlib import Path
from threading import Lock
from typing import Any

from axiom_w.telemetry.supabase_writer import parse_replay_record, read_replay

DEFAULT_REPLAY_PATH = Path(
    os.environ.get("AXIOM_W_REPLAY_PATH", "results/replay/wltc_90s.jsonl")
)

_lock = Lock()
_loaded_path: Path | None = None
_records_by_kind: dict[str, list[Any]] = defaultdict(list)


def _ensure_loaded(path: Path) -> None:
    global _loaded_path
    with _lock:
        if _loaded_path == path:
            return
        _records_by_kind.clear()
        if path.exists():
            for raw in read_replay(path):
                msg = parse_replay_record(raw)
                _records_by_kind[raw["kind"]].append(msg)
        _loaded_path = path


def latest(kind: str, *, path: Path | None = None) -> Any | None:
    """Return the most recent message of ``kind`` from the replay JSONL."""
    p = path or DEFAULT_REPLAY_PATH
    _ensure_loaded(p)
    items = _records_by_kind.get(kind) or []
    return items[-1] if items else None


def history(
    kind: str,
    *,
    limit: int = 200,
    path: Path | None = None,
) -> list[Any]:
    """Return up to ``limit`` recent messages of ``kind``."""
    p = path or DEFAULT_REPLAY_PATH
    _ensure_loaded(p)
    items = _records_by_kind.get(kind) or []
    return items[-limit:]


def is_replay_loaded() -> bool:
    return _loaded_path is not None and any(_records_by_kind.values())


def clear_cache() -> None:
    """Force a re-read on next call (used by tests)."""
    global _loaded_path
    with _lock:
        _records_by_kind.clear()
        _loaded_path = None
