"""Tests for the simbus pub/sub layer."""

from __future__ import annotations

import asyncio

import pytest

from axiom_w.simbus import Channel, SimBus


@pytest.mark.asyncio
async def test_single_subscriber_receives_all_messages() -> None:
    chan: Channel[int] = Channel("test", maxsize=8)
    sub = chan.subscribe(label="t1")
    received: list[int] = []

    async def consume() -> None:
        async with sub:
            async for msg in sub:
                received.append(msg)

    task = asyncio.create_task(consume())
    for i in range(5):
        await chan.publish(i)
    await chan.close()
    await task

    assert received == [0, 1, 2, 3, 4]


@pytest.mark.asyncio
async def test_multiple_subscribers_get_fanout() -> None:
    chan: Channel[str] = Channel("fanout", maxsize=4)
    sub_a = chan.subscribe(label="a")
    sub_b = chan.subscribe(label="b")
    received_a: list[str] = []
    received_b: list[str] = []

    async def consume(sub, sink: list[str]) -> None:
        async with sub:
            async for msg in sub:
                sink.append(msg)

    ta = asyncio.create_task(consume(sub_a, received_a))
    tb = asyncio.create_task(consume(sub_b, received_b))
    for word in ("alpha", "beta", "gamma"):
        await chan.publish(word)
    await chan.close()
    await ta
    await tb

    assert received_a == ["alpha", "beta", "gamma"]
    assert received_b == ["alpha", "beta", "gamma"]


@pytest.mark.asyncio
async def test_drop_oldest_when_subscriber_lags() -> None:
    chan: Channel[int] = Channel("lag", maxsize=2)
    sub = chan.subscribe(label="slow")

    # Publish more than maxsize without consuming — drops accumulate.
    for i in range(5):
        await chan.publish(i)

    # Now consume what's in the queue.
    received: list[int] = []

    async def consume() -> None:
        async with sub:
            async for msg in sub:
                received.append(msg)

    task = asyncio.create_task(consume())
    await chan.close()
    await task

    # Buffer holds at most 2 items + the END_OF_STREAM sentinel.
    assert len(received) <= 2
    assert chan.dropped()["slow"] >= 3


@pytest.mark.asyncio
async def test_simbus_registers_channels_by_name() -> None:
    bus = SimBus()
    a = bus.channel("foo")
    b = bus.channel("foo")
    c = bus.channel("bar")
    assert a is b
    assert a is not c
    await bus.shutdown()


@pytest.mark.asyncio
async def test_publish_after_close_is_silent() -> None:
    chan: Channel[int] = Channel("x")
    await chan.close()
    # Should not raise.
    await chan.publish(1)
