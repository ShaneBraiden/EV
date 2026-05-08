"""Drive cycles — speed-vs-time profiles for FASTSim simulation.

Available cycles:

- ``wltc``  — WLTP class 3 (EU regulatory cycle)
- ``udds``  — Urban Dynamometer Driving Schedule (US EPA city)
- ``hwfet`` — Highway Fuel Economy Test (US EPA highway)
- ``us06``  — US06 Supplemental Federal Test Procedure (aggressive)
- ``midc``  — Modified Indian Drive Cycle

CSVs live alongside this ``__init__.py`` under ``data/`` and are loaded by
:func:`load_cycle`. Each is a 2-column CSV with ``t_s`` (integer seconds)
and ``speed_kmh`` (float). The W2 set ships *reduced-resolution synthesis*
of the canonical EPA / WLTP cycles — the envelopes are correct, the
distance / max-speed numbers are within ~20% of the references. W4 task is
to replace these with the canonical reference CSVs (which are public-domain
US Government / UN ECE publications).

Honesty notice: WLTC/UDDS/HWFET/US06 are public-domain US Government /
UN ECE reference cycles. MIDC is currently a synthetic approximation;
W5-A5.2 digitises it from a public IIT-Kanpur publication with source
citation in the file header.
"""

from axiom_w.drivecycles.base import (
    CYCLE_REGISTRY,
    DATA_DIR,
    CycleMetadata,
    DriveCycle,
    cycle_path,
    list_cycles,
    load_cycle,
)

__all__ = [
    "CYCLE_REGISTRY",
    "CycleMetadata",
    "DATA_DIR",
    "DriveCycle",
    "cycle_path",
    "list_cycles",
    "load_cycle",
]
