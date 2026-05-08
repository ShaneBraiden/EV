"""Drive-cycle loader and registry.

Cycles live in ``axiom_w/drivecycles/data/`` as 2-column CSVs:

    t_s, speed_kmh
    0,   0.0
    1,   0.0
    ...

The header row uses the EPA standard names. The loader converts
``speed_kmh`` to ``speed_mps`` and computes a per-second acceleration via
forward differences.

Adding a new cycle: drop a CSV under ``data/``, optionally register it in
:data:`CYCLE_REGISTRY` for richer metadata.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Final

DATA_DIR: Final[Path] = Path(__file__).parent / "data"


@dataclass(frozen=True, slots=True)
class CycleMetadata:
    """Metadata for a single drive cycle."""

    slug: str
    """File-name slug, e.g. ``wltc``."""

    title: str
    """Human-readable title."""

    standard: str
    """The standard or jurisdiction the cycle belongs to."""

    duration_s: int
    """Nominal length of the cycle (seconds)."""

    distance_km: float
    """Nominal distance covered."""

    notes: str = ""


CYCLE_REGISTRY: dict[str, CycleMetadata] = {
    "wltc": CycleMetadata(
        slug="wltc",
        title="Worldwide Harmonised Light-Vehicle Test Cycle (Class 3b)",
        standard="UN R83 / GTR 15 / WLTP",
        duration_s=1800,
        distance_km=23.27,
        notes=(
            "Reduced-resolution synthesis of the WLTC class 3b reference cycle "
            "(low/medium/high/extra-high segments). Approximate envelope; W4 "
            "swaps in the canonical EPA reference CSV (~23.27 km exactly). "
            "Public-domain; reference: ECE-TRANS-WP29-2014-27e."
        ),
    ),
    "udds": CycleMetadata(
        slug="udds",
        title="Urban Dynamometer Driving Schedule",
        standard="US EPA city",
        duration_s=1369,
        distance_km=11.99,
        notes=(
            "Reduced-resolution synthesis of US EPA UDDS (FTP-72 city portion). "
            "Public-domain. W4 swaps in the canonical EPA reference."
        ),
    ),
    "hwfet": CycleMetadata(
        slug="hwfet",
        title="Highway Fuel Economy Test",
        standard="US EPA highway",
        duration_s=765,
        distance_km=16.45,
        notes=(
            "Reduced-resolution synthesis of EPA HWFET (sustained highway). "
            "Public-domain."
        ),
    ),
    "us06": CycleMetadata(
        slug="us06",
        title="US06 Supplemental Federal Test Procedure",
        standard="US EPA aggressive",
        duration_s=600,
        distance_km=12.87,
        notes=(
            "Reduced-resolution synthesis of US06 (aggressive). High-power "
            "decel events exercise the regen-vs-friction split."
        ),
    ),
    "midc": CycleMetadata(
        slug="midc",
        title="Modified Indian Drive Cycle",
        standard="ARAI / India",
        duration_s=1180,
        distance_km=11.84,
        notes=(
            "Synthesised approximation of MIDC (urban + extra-urban). "
            "W5-A5.2 task: replace with a digitisation from the IIT-Kanpur "
            "2021 publication, with source citation in this file's header."
        ),
    ),
}


@dataclass(frozen=True, slots=True)
class DriveCycle:
    """A loaded drive cycle ready to feed FASTSim or the mock pipeline."""

    slug: str
    metadata: CycleMetadata | None
    t_s: list[float]
    speed_mps: list[float]
    accel_mps2: list[float]

    @property
    def duration_s(self) -> int:
        return int(self.t_s[-1] - self.t_s[0]) if self.t_s else 0


def list_cycles() -> list[str]:
    """List the cycle slugs whose CSVs exist on disk."""
    if not DATA_DIR.exists():
        return []
    return sorted(p.stem for p in DATA_DIR.glob("*.csv"))


def cycle_path(slug: str) -> Path:
    """Resolve a cycle slug to its CSV path."""
    return DATA_DIR / f"{slug}.csv"


def load_cycle(slug: str) -> DriveCycle:
    """Load a cycle CSV by slug.

    Args:
        slug: cycle slug (case-insensitive).

    Returns:
        :class:`DriveCycle`.

    Raises:
        FileNotFoundError: if the CSV does not exist.
        ValueError: if the CSV is malformed (wrong columns / bad data).
    """
    slug_l = slug.lower()
    path = cycle_path(slug_l)
    if not path.exists():
        avail = ", ".join(list_cycles()) or "(none)"
        raise FileNotFoundError(
            f"Drive cycle '{slug}' not found at {path}. Available: {avail}"
        )

    t_s: list[float] = []
    speed_mps: list[float] = []
    with path.open(newline="") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None or set(reader.fieldnames) < {"t_s", "speed_kmh"}:
            raise ValueError(
                f"Cycle CSV {path} must have columns 't_s' and 'speed_kmh'; got {reader.fieldnames}"
            )
        for row in reader:
            try:
                t = float(row["t_s"])
                v_kmh = float(row["speed_kmh"])
            except (KeyError, ValueError) as e:
                raise ValueError(f"Bad row in {path}: {row}: {e}") from e
            if v_kmh < 0:
                raise ValueError(f"Negative speed at t={t}: {v_kmh} km/h")
            t_s.append(t)
            speed_mps.append(v_kmh / 3.6)

    if len(t_s) < 2:
        raise ValueError(f"Cycle CSV {path} too short: {len(t_s)} rows")

    # Forward-difference acceleration with a smooth average for the last sample.
    accel: list[float] = []
    for i in range(len(t_s)):
        if i == len(t_s) - 1:
            accel.append(accel[-1] if accel else 0.0)
        else:
            dt = t_s[i + 1] - t_s[i]
            accel.append((speed_mps[i + 1] - speed_mps[i]) / max(1e-3, dt))

    return DriveCycle(
        slug=slug_l,
        metadata=CYCLE_REGISTRY.get(slug_l),
        t_s=t_s,
        speed_mps=speed_mps,
        accel_mps2=accel,
    )
