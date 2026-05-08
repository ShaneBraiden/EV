"""AXIOM-W — EV Wheel Intelligence package.

A fused three-in-one platform:
- ``regenwear``  : regen-aware tyre-wear and TWP estimation
- ``aeroshutter``: model-predictive control of an active aerodynamic shutter
- ``wheelrange`` : per-tyre rolling-resistance live estimation

The three subsystems exchange data through :mod:`axiom_w.simbus`.

Honesty notice:
    All Cd, wear, and Crr datasets in this package are synthetic-calibrated to
    public anchors (JRC 2024, OECD 2020, active-grille-shutter literature). No
    measurements from a Wheels India fleet are claimed. See
    ``docs/ARCHITECTURE.md`` §13.
"""

from __future__ import annotations

__all__ = [
    "__version__",
]

# Version follows the W-tag convention from PLAN.md:
#   0.1.0-w1  → W1 scaffold
#   0.2.0-w4  → mid-checkpoint
#   0.3.0-pitch → final OEM-pitch deliverable (W8)
__version__ = "0.1.0-w1"
