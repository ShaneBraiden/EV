"""Tests for the drive-cycle loader."""

from __future__ import annotations

import pytest

from axiom_w.drivecycles import (
    CYCLE_REGISTRY,
    DriveCycle,
    cycle_path,
    list_cycles,
    load_cycle,
)


def test_registry_has_expected_cycles() -> None:
    assert {"wltc", "udds", "hwfet", "us06", "midc"} <= set(CYCLE_REGISTRY)


def test_list_cycles_returns_sorted() -> None:
    items = list_cycles()
    assert items == sorted(items)
    assert len(items) >= 5


@pytest.mark.parametrize("slug", ["wltc", "udds", "hwfet", "us06", "midc"])
def test_each_known_cycle_loads(slug: str) -> None:
    dc = load_cycle(slug)
    assert isinstance(dc, DriveCycle)
    assert dc.slug == slug
    assert dc.metadata is not None
    assert len(dc.t_s) > 100
    assert all(s >= 0 for s in dc.speed_mps)
    assert dc.duration_s > 100


def test_load_unknown_cycle_raises() -> None:
    with pytest.raises(FileNotFoundError):
        load_cycle("nonexistent")


def test_load_is_case_insensitive() -> None:
    a = load_cycle("WLTC")
    b = load_cycle("wltc")
    assert len(a.t_s) == len(b.t_s)
    assert a.slug == b.slug


def test_speed_units_are_mps() -> None:
    """The CSV stores km/h; the loader returns m/s."""
    dc = load_cycle("wltc")
    # WLTC peaks at ~131 km/h ≈ 36.4 m/s — definitely above the km/h cap of 130.
    # Confirm the conversion happened: max speed should be < 50 m/s.
    assert max(dc.speed_mps) < 50
    assert max(dc.speed_mps) > 25  # And above 90 km/h (= 25 m/s) for WLTC.


def test_acceleration_finite_and_bounded() -> None:
    dc = load_cycle("us06")
    for a in dc.accel_mps2:
        assert -10.0 < a < 10.0  # No physically-implausible accels.


def test_cycle_path_is_under_data_dir() -> None:
    p = cycle_path("wltc")
    assert p.name == "wltc.csv"
    assert p.parent.name == "data"
