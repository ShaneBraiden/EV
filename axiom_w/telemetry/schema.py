"""Telemetry message schemas — the canonical contract between subsystems and UI.

Every message carries a UTC ``timestamp`` (ISO-8601 with milliseconds) and a
``cycle_t_s`` (seconds since the current drive cycle started). All other
fields are documented in ``docs/ARCHITECTURE.md`` §3.

The pydantic models here are the source of truth. The TypeScript zod mirrors
in ``frontend/src/lib/schemas.ts`` and the Kotlin data classes in
``mobile/app/src/main/java/in/wheels/axiomw/data/`` must stay in sync.
``make notices`` (W6) cross-checks.

Patent-hygiene note: every claim element in ``docs/IP_NOTES.md`` references a
field on one of these models. If you add a field, add the IP note in the same
PR.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, NonNegativeFloat


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------
class Corner(str, Enum):
    """Four-corner identifier."""

    FL = "FL"  # front-left
    FR = "FR"  # front-right
    RL = "RL"  # rear-left
    RR = "RR"  # rear-right


class MpcStatus(str, Enum):
    """AeroShutter MPC status reported with each tick."""

    OK = "ok"
    INFEASIBLE = "infeasible"
    AMPC_FALLBACK = "ampc_fallback"


class SubsystemHealth(str, Enum):
    """Per-subsystem health flag in the heartbeat message."""

    OK = "ok"
    DEGRADED = "degraded"
    DOWN = "down"


# ---------------------------------------------------------------------------
# Base
# ---------------------------------------------------------------------------
class _Base(BaseModel):
    """Base for every telemetry message."""

    model_config = ConfigDict(
        frozen=True,         # immutable post-construction
        extra="forbid",      # schema drift is the enemy
        str_strip_whitespace=True,
    )

    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        description="UTC ISO-8601 with milliseconds",
    )
    cycle_t_s: NonNegativeFloat = Field(
        ...,
        description="Seconds since the current drive cycle started",
    )


# ---------------------------------------------------------------------------
# RegenWear → 10 Hz, 4 messages per tick (one per corner)
# ---------------------------------------------------------------------------
class TyreSnapshot(_Base):
    """Per-corner tyre force, wear-rate, and TWP message.

    Published by :mod:`axiom_w.regenwear` at 10 Hz, 4 messages per tick.
    """

    corner: Corner

    # Pacejka MF-89 inputs
    slip_long: float = Field(..., description="Longitudinal slip ratio (kappa)")
    slip_lat: float = Field(..., description="Side-slip angle (alpha) [rad]")
    Fz: NonNegativeFloat = Field(..., description="Normal load [N]")

    # Pacejka MF-89 outputs
    Fx: float = Field(..., description="Longitudinal tyre force [N]")
    Fy: float = Field(..., description="Lateral tyre force [N]")

    # Wear (Grosch / Schallamach calibrated to JRC 2024)
    wear_rate: NonNegativeFloat = Field(..., description="Instantaneous wear rate [mg/s]")
    wear_cum: NonNegativeFloat = Field(..., description="Cumulative wear in this run [mg]")
    twp_pm10_rate: NonNegativeFloat = Field(
        ...,
        description="Tyre-wear-particle PM10 rate [mg/s]; calibrated to 1.4-2.2 mg/km/tyre band",
    )

    # Regen vs friction-brake torque allocation context
    regen_share: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Fraction of brake torque from regen at this tick",
    )


# ---------------------------------------------------------------------------
# AeroShutter → 20 Hz
# ---------------------------------------------------------------------------
class AeroSnapshot(_Base):
    """AeroShutter MPC state + control + drag-energy delta.

    Published by :mod:`axiom_w.aeroshutter` at 20 Hz (or 10 Hz under
    ``--fallback-100ms``).
    """

    shutter_angle: float = Field(..., description="0 = open, pi/2 = closed [rad]")
    shutter_rate: float = Field(..., description="Commanded angle rate [rad/s]")

    cd_predicted: NonNegativeFloat = Field(..., description="XGBoost-surrogate Cd this tick")
    cd_baseline: NonNegativeFloat = Field(..., description="Open-shutter baseline Cd")

    mpc_solve_ms: NonNegativeFloat = Field(..., description="Wall-clock MPC solve time [ms]")
    mpc_status: MpcStatus = Field(default=MpcStatus.OK)

    thermal_proxy: float = Field(..., description="Brake-disc surrogate temperature [K]")
    energy_delta_kwh_per_100km: float = Field(
        ...,
        description="Drag-energy delta vs open-shutter baseline [kWh/100km]; negative = saving",
    )


# ---------------------------------------------------------------------------
# WheelRange → 1 Hz
# ---------------------------------------------------------------------------
class RangeSnapshot(_Base):
    """Per-tyre Crr + EKF covariance + range projection.

    Published by :mod:`axiom_w.wheelrange` at 1 Hz.
    """

    crr_FL: NonNegativeFloat = Field(..., description="Front-left rolling-resistance coefficient")
    crr_FR: NonNegativeFloat = Field(..., description="Front-right Crr")
    crr_RL: NonNegativeFloat = Field(..., description="Rear-left Crr")
    crr_RR: NonNegativeFloat = Field(..., description="Rear-right Crr")

    crr_var_FL: NonNegativeFloat = Field(..., description="EKF variance of front-left Crr")
    crr_var_FR: NonNegativeFloat = Field(..., description="EKF variance of front-right Crr")
    crr_var_RL: NonNegativeFloat = Field(..., description="EKF variance of rear-left Crr")
    crr_var_RR: NonNegativeFloat = Field(..., description="EKF variance of rear-right Crr")

    mass_correction_kg: float = Field(
        ...,
        description="RLS-estimated mass delta from FASTSim default [kg]",
    )
    range_remaining_km: NonNegativeFloat = Field(
        ...,
        description="Projected remaining range at current Crr + cycle anticipator [km]",
    )
    range_band_low_km: NonNegativeFloat = Field(..., description="EKF 95% lower band [km]")
    range_band_high_km: NonNegativeFloat = Field(..., description="EKF 95% upper band [km]")


# ---------------------------------------------------------------------------
# Heartbeat → every 1 s
# ---------------------------------------------------------------------------
class SubsystemStatuses(BaseModel):
    """Per-subsystem health for the heartbeat message."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    regenwear: SubsystemHealth = SubsystemHealth.OK
    aeroshutter: SubsystemHealth = SubsystemHealth.OK
    wheelrange: SubsystemHealth = SubsystemHealth.OK


class Heartbeat(_Base):
    """Build-info + subsystem health.

    Published every 1 s. Carries the build's git SHA so the dashboard can
    label the live data with its source commit.
    """

    git_sha: str = Field(..., description="Commit SHA at build time")
    version: str = Field(..., description="Semver, e.g. 0.1.0-w1")
    subsystem_status: SubsystemStatuses = Field(default_factory=SubsystemStatuses)
    replay_mode: bool = Field(
        default=False,
        description="True if reading from results/replay/ rather than live",
    )


# ---------------------------------------------------------------------------
# Tagged-union helper for the simbus
# ---------------------------------------------------------------------------
TelemetryMessage = TyreSnapshot | AeroSnapshot | RangeSnapshot | Heartbeat


def message_kind(msg: TelemetryMessage) -> Literal["tyre", "aero", "range", "heartbeat"]:
    """Return a short string tag identifying the message variant."""
    match msg:
        case TyreSnapshot():
            return "tyre"
        case AeroSnapshot():
            return "aero"
        case RangeSnapshot():
            return "range"
        case Heartbeat():
            return "heartbeat"
        case _:  # pragma: no cover - exhaustiveness check
            raise TypeError(f"Unknown telemetry message type: {type(msg).__name__}")
