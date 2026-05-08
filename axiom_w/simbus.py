"""In-process pub/sub event loop — the single point that connects the three subsystems.

Design notes (W1):

- Subsystems publish typed messages (``TyreSnapshot``, ``AeroSnapshot``,
  ``RangeSnapshot``, ``Heartbeat``) onto a ``Channel``.
- Subscribers (``SupabaseWriter``, the local Streamlit/CLI consumer, replay
  recorders) iterate the channel asynchronously.
- Bounded buffer (default 256 items) — full channels drop the oldest message
  rather than blocking. Drop counts are exposed via :meth:`Channel.dropped`
  for the W6 backpressure dashboard panel.
- No threading; pure ``asyncio``. Subsystem loops run as tasks on the same
  event loop.

The ``simbus`` is intentionally minimal — we do not pull in a message broker
(NATS, Redis, Kafka) for a single-process simulation. If a future deployment
needs cross-process pub/sub, the publisher / consumer interfaces here can be
re-routed to ``supabase-realtime`` + ``asyncpg`` LISTEN/NOTIFY without changing
subsystem code.

Patent-hygiene note: ``simbus`` is part of claim 4 (the fused-three-in-one
combination) — see ``docs/IP_NOTES.md``.
"""

from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from collections.abc import AsyncIterator
from typing import Generic, TypeVar

T = TypeVar("T")
log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Channel
# ---------------------------------------------------------------------------
class Channel(Generic[T]):
    """A bounded async fan-out channel.

    One publisher → many subscribers. New subscribers see only messages
    published *after* they subscribe — there is no backlog replay (replay is
    handled by ``axiom_w.cli.make_replay`` reading the recorded JSONL).
    """

    def __init__(self, name: str, *, maxsize: int = 256) -> None:
        self.name = name
        self._maxsize = maxsize
        self._subs: list[asyncio.Queue[T]] = []
        self._dropped: dict[str, int] = defaultdict(int)
        self._closed = False

    # -- publishing ---------------------------------------------------------
    async def publish(self, msg: T) -> None:
        """Publish a message to every current subscriber.

        Drops the oldest message in any subscriber whose queue is full
        (backpressure handling), increments the drop counter for that
        subscriber name.
        """
        if self._closed:
            return
        for q in self._subs:
            try:
                q.put_nowait(msg)
            except asyncio.QueueFull:
                # drop-oldest policy
                with _suppress(asyncio.QueueEmpty):
                    q.get_nowait()
                q.put_nowait(msg)
                self._dropped[self._sub_label(q)] += 1

    # -- subscribing --------------------------------------------------------
    def subscribe(self, *, label: str | None = None) -> Subscription[T]:
        """Open a subscription.

        Returns a context-manager-friendly :class:`Subscription` object.
        Subscribing to an already-closed channel is allowed: the new
        subscription gets a single END_OF_STREAM and immediately yields
        ``StopAsyncIteration`` to the consumer. This avoids a hang when
        the producer has already finished by the time a late consumer
        registers (common with ``asyncio.create_task`` + a quick burst
        producer).
        """
        q: asyncio.Queue[T] = asyncio.Queue(maxsize=self._maxsize)
        self._subs.append(q)
        # Single underscore prefix to avoid Python's name-mangling rule for
        # double-underscore attributes inside class bodies.
        if label:
            q._axiom_label = label  # type: ignore[attr-defined]
        if self._closed:
            # Channel already closed before subscribe — feed the sentinel.
            try:
                q.put_nowait(_END_OF_STREAM)  # type: ignore[arg-type]
            except asyncio.QueueFull:  # pragma: no cover - default 256 size
                pass
        return Subscription(self, q)

    def _sub_label(self, q: asyncio.Queue[T]) -> str:
        return getattr(q, "_axiom_label", f"<unnamed sub on {self.name}>")

    def _detach(self, q: asyncio.Queue[T]) -> None:
        try:
            self._subs.remove(q)
        except ValueError:
            pass

    # -- introspection ------------------------------------------------------
    def dropped(self) -> dict[str, int]:
        """Return a copy of the drop counters (per subscriber label)."""
        return dict(self._dropped)

    def subscriber_count(self) -> int:
        return len(self._subs)

    # -- lifecycle ----------------------------------------------------------
    async def close(self) -> None:
        """Close the channel; pending subscribers will see ``StopAsyncIteration``."""
        self._closed = True
        for q in list(self._subs):
            await q.put(_END_OF_STREAM)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# Subscription (context manager + async iterator)
# ---------------------------------------------------------------------------
class Subscription(Generic[T]):
    """Iterates messages from a single channel.

    Usage::

        sub = chan.subscribe(label="dashboard")
        async with sub:
            async for msg in sub:
                ...
    """

    def __init__(self, chan: Channel[T], q: asyncio.Queue[T]) -> None:
        self._chan = chan
        self._q = q

    async def __aenter__(self) -> Subscription[T]:
        return self

    async def __aexit__(self, *exc: object) -> None:
        self._chan._detach(self._q)

    def __aiter__(self) -> AsyncIterator[T]:
        return self

    async def __anext__(self) -> T:
        msg = await self._q.get()
        if msg is _END_OF_STREAM:  # type: ignore[comparison-overlap]
            raise StopAsyncIteration
        return msg


# ---------------------------------------------------------------------------
# Bus — top-level registry of named channels
# ---------------------------------------------------------------------------
class SimBus:
    """Top-level registry of named channels.

    Subsystems acquire a channel by name; the bus creates it on first use.
    """

    def __init__(self) -> None:
        self._channels: dict[str, Channel[object]] = {}

    def channel(self, name: str, *, maxsize: int = 256) -> Channel[object]:
        if name not in self._channels:
            self._channels[name] = Channel(name, maxsize=maxsize)
        return self._channels[name]

    async def shutdown(self) -> None:
        """Close every channel — call from the program-level cancel scope."""
        for c in list(self._channels.values()):
            await c.close()


# ---------------------------------------------------------------------------
# Sentinel + small helpers
# ---------------------------------------------------------------------------
class _EndOfStream:
    __slots__ = ()


_END_OF_STREAM = _EndOfStream()


# Local copy of contextlib.suppress(asyncio.QueueEmpty) without the import
# overhead — kept inline because publish() is on the hot path.
class _suppress:
    def __init__(self, *exceptions: type[BaseException]) -> None:
        self._exceptions = exceptions

    def __enter__(self) -> None:
        return None

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: object,
    ) -> bool:
        return exc_type is not None and issubclass(exc_type, self._exceptions)


__all__ = ["Channel", "SimBus", "Subscription"]
