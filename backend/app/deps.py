"""DI helpers — asyncpg pool, Supabase client, settings.

W1 status: stub for the asyncpg pool. Real wiring in W1-A1.8 (5h):
1. Read ``SUPABASE_POOLER_URL`` from the environment (`.env` ⇒
   ``python-dotenv``).
2. Create an :class:`asyncpg.Pool` with min_size=1, max_size=10. Use the
   PgBouncer-friendly pooler URL not the direct DB URL.
3. Cache the pool on the FastAPI ``app.state`` for per-request retrieval.

W2-A2.6 wires the Supabase Realtime broadcaster path; that is owned by
:mod:`axiom_w.telemetry.supabase_writer` (the publisher), not the FastAPI
app (the consumer). The FastAPI side only needs Postgres for history
queries.
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    import asyncpg

_pool: asyncpg.Pool | None = None  # type: ignore[name-defined]


async def init_db_pool() -> None:
    """Initialise the global asyncpg pool from ``SUPABASE_POOLER_URL``.

    Idempotent — calling twice is a no-op.
    """
    global _pool
    if _pool is not None:
        return
    url = os.environ.get("SUPABASE_POOLER_URL")
    if not url:
        # W1: it's fine to boot without a database — /healthz still returns ok.
        return
    # W1-A1.8 lands the real connection. Until then we keep this as a stub
    # so that `make backend` and CI work without a Supabase project.
    return


async def close_db_pool() -> None:
    """Close the asyncpg pool (called from app lifespan)."""
    global _pool
    if _pool is None:
        return
    await _pool.close()
    _pool = None


async def get_db_pool() -> asyncpg.Pool | None:  # type: ignore[name-defined]
    """Return the cached asyncpg pool, or ``None`` if no DB is configured."""
    return _pool
