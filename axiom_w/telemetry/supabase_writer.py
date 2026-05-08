"""Batched async writer that publishes telemetry to Supabase Realtime.

Two operating modes:

1. **Local-JSONL fallback** (default when ``SUPABASE_URL`` is not set):
   appends to a JSONL file. The frontend's replay-mode reads this exact
   format. Useful for development and the W7 dry-run failure rehearsal.

2. **Supabase mode** (when ``SUPABASE_URL`` and ``SUPABASE_ANON_KEY`` are
   set in the environment): batches ``INSERT`` against the partitioned
   tables defined in ``infra/supabase/migrations/0001_init_schema.sql``
   via ``supabase-py``. Postgres logical replication carries the row to
   Realtime subscribers (the React + Compose clients).

The writer drains a simbus :class:`Channel` of telemetry messages and
flushes a batch every ``batch_interval_ms`` (default 200 ms). Backpressure:
if the Supabase write latency exceeds ``backpressure_ms`` (default 500 ms),
fall back to local-JSONL for that batch and log a warning.

Patent-hygiene note: this is the integration glue for claim 4 (the fused-
three-in-one combination); see ``docs/IP_NOTES.md``.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import time
from collections.abc import AsyncIterator
from pathlib import Path
from typing import TYPE_CHECKING

from axiom_w.telemetry.schema import (
    AeroSnapshot,
    Heartbeat,
    RangeSnapshot,
    TyreSnapshot,
    message_kind,
)

if TYPE_CHECKING:
    from axiom_w.simbus import Channel
    from axiom_w.telemetry.schema import TelemetryMessage

log = logging.getLogger(__name__)

# Maps message kind → Postgres table name.
_KIND_TABLE: dict[str, str] = {
    "tyre": "tyre_snapshot",
    "aero": "aero_snapshot",
    "range": "range_snapshot",
    "heartbeat": "heartbeat",
}


class SupabaseWriter:
    """Batched async publisher for telemetry → Supabase Postgres + Realtime.

    Construct, then call :meth:`run` from an asyncio task.
    """

    def __init__(
        self,
        url: str | None = None,
        anon_key: str | None = None,
        *,
        jsonl_path: Path | None = None,
        batch_interval_ms: int = 200,
        backpressure_ms: int = 500,
        flush_on_close: bool = True,
    ) -> None:
        # Env override: keeps credentials out of source.
        self.url = url or os.environ.get("SUPABASE_URL") or ""
        self.anon_key = anon_key or os.environ.get("SUPABASE_ANON_KEY") or ""
        # JSONL fallback path — always created, even when Supabase is wired.
        self.jsonl_path = jsonl_path or Path("results/replay/_unflushed.jsonl")
        self.jsonl_path.parent.mkdir(parents=True, exist_ok=True)
        self.batch_interval_ms = batch_interval_ms
        self.backpressure_ms = backpressure_ms
        self.flush_on_close = flush_on_close
        self._client = None  # supabase-py client; lazy-init on first use.

        self.use_supabase = bool(self.url and self.anon_key)
        if not self.use_supabase:
            log.info(
                "SupabaseWriter: no SUPABASE_URL/ANON_KEY — falling back to JSONL at %s",
                self.jsonl_path,
            )

    # -- lazy supabase-py init ---------------------------------------------
    def _get_client(self):
        if self._client is not None:
            return self._client
        if not self.use_supabase:
            return None
        try:
            from supabase import create_client  # type: ignore[import-not-found]
        except ImportError:
            log.warning("supabase-py not installed; staying in JSONL fallback mode.")
            self.use_supabase = False
            return None
        self._client = create_client(self.url, self.anon_key)
        return self._client

    # -- single-message serialisation --------------------------------------
    @staticmethod
    def _to_record(msg: TelemetryMessage) -> dict[str, object]:
        return {
            "kind": message_kind(msg),
            "payload": json.loads(msg.model_dump_json()),
        }

    @staticmethod
    def _to_postgres_row(msg: TelemetryMessage) -> dict[str, object]:
        # Schema in 0001_init_schema.sql:
        #   occurred_at timestamptz, cycle_t_s double precision, payload jsonb
        return {
            "cycle_t_s": float(getattr(msg, "cycle_t_s")),
            "payload": json.loads(msg.model_dump_json()),
        }

    # -- write paths --------------------------------------------------------
    def _write_jsonl(self, batch: list[TelemetryMessage]) -> None:
        with self.jsonl_path.open("a") as fh:
            for msg in batch:
                fh.write(json.dumps(self._to_record(msg), separators=(",", ":")))
                fh.write("\n")

    def _write_supabase(self, batch: list[TelemetryMessage]) -> float:
        """Batched insert. Returns elapsed ms."""
        client = self._get_client()
        if client is None:
            self._write_jsonl(batch)
            return 0.0
        # Group by kind (one INSERT per table per batch).
        by_kind: dict[str, list[dict[str, object]]] = {}
        for msg in batch:
            kind = message_kind(msg)
            by_kind.setdefault(kind, []).append(self._to_postgres_row(msg))
        t0 = time.perf_counter()
        for kind, rows in by_kind.items():
            table = _KIND_TABLE.get(kind)
            if table is None:
                continue
            try:
                client.schema("axiom_w").table(table).insert(rows).execute()
            except Exception as e:  # supabase-py raises various; coarse catch is fine.
                log.warning("Supabase insert failed (%s); spilling %d rows to JSONL: %s",
                            kind, len(rows), e)
                # Keep the offending batch as JSONL.
                self._write_jsonl(
                    [m for m in batch if message_kind(m) == kind]
                )
        return (time.perf_counter() - t0) * 1000.0

    # -- main loop ---------------------------------------------------------
    async def run(self, sub_or_channel) -> dict[str, int]:
        """Drain a simbus channel/subscription and publish to Supabase + JSONL.

        Accepts either a :class:`axiom_w.simbus.Channel` (a fresh subscription
        is opened inside ``run``) or a :class:`axiom_w.simbus.Subscription`
        (preferred — the caller subscribes before kicking off the producer
        so no messages are missed).

        Returns counts of messages flushed per kind once the channel closes.
        """
        counts = {"tyre": 0, "aero": 0, "range": 0, "heartbeat": 0, "spilled": 0}
        # Late import to keep this module load-cycle-safe.
        from axiom_w.simbus import Channel as _Channel
        from axiom_w.simbus import Subscription as _Subscription

        if isinstance(sub_or_channel, _Subscription):
            sub = sub_or_channel
        elif isinstance(sub_or_channel, _Channel):
            sub = sub_or_channel.subscribe(label="supabase_writer")
        else:  # pragma: no cover — caller error
            raise TypeError(
                f"SupabaseWriter.run expected a Channel or Subscription; got "
                f"{type(sub_or_channel).__name__}"
            )
        batch: list[TelemetryMessage] = []
        last_flush = time.monotonic()

        async def consume() -> AsyncIterator[TelemetryMessage]:
            async with sub:
                async for msg in sub:
                    yield msg

        async def maybe_flush(*, force: bool = False) -> None:
            nonlocal batch, last_flush
            elapsed_ms = (time.monotonic() - last_flush) * 1000.0
            if not batch:
                last_flush = time.monotonic()
                return
            if not force and elapsed_ms < self.batch_interval_ms:
                return
            try:
                if self.use_supabase:
                    write_ms = self._write_supabase(batch)
                    if write_ms > self.backpressure_ms:
                        log.warning(
                            "Supabase write %.0f ms > backpressure %d ms; spilling to JSONL",
                            write_ms,
                            self.backpressure_ms,
                        )
                        self._write_jsonl(batch)
                        counts["spilled"] += len(batch)
                else:
                    self._write_jsonl(batch)
            finally:
                for msg in batch:
                    counts[message_kind(msg)] += 1
                batch = []
                last_flush = time.monotonic()

        try:
            async for msg in consume():
                batch.append(msg)
                await maybe_flush()
        finally:
            if self.flush_on_close:
                await maybe_flush(force=True)

        return counts


# ---------------------------------------------------------------------------
# Replay reader — used by the frontend's Vercel Edge Function as well as
# integration tests. Reads a JSONL produced by `cli.make_replay`.
# ---------------------------------------------------------------------------
def read_replay(path: Path) -> list[dict[str, object]]:
    """Parse a replay JSONL into a list of ``{"kind": ..., "payload": ...}`` dicts.

    Args:
        path: JSONL file path.

    Returns:
        List of records in file order.

    Raises:
        FileNotFoundError: missing path.
    """
    out: list[dict[str, object]] = []
    with path.open() as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            out.append(json.loads(line))
    return out


_KIND_CLS: dict[str, type] = {
    "tyre": TyreSnapshot,
    "aero": AeroSnapshot,
    "range": RangeSnapshot,
    "heartbeat": Heartbeat,
}


def parse_replay_record(record: dict[str, object]) -> TelemetryMessage:
    """Convert a replay record back into the typed pydantic model."""
    kind = record["kind"]
    payload = record["payload"]
    if kind not in _KIND_CLS:
        raise ValueError(f"Unknown kind in replay record: {kind}")
    return _KIND_CLS[kind].model_validate(payload)


@contextlib.contextmanager
def jsonl_session(path: Path):
    """Convenience opener for batch-append patterns in scripts."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fh = path.open("a")
    try:
        yield fh
    finally:
        fh.close()
