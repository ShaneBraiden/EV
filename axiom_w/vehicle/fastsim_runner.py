"""FASTSim-2 wrapper — runs a vehicle through a drive cycle.

Three entry points are exposed:

- :func:`run_cycle` — loads a real cycle CSV from
  :mod:`axiom_w.drivecycles` and integrates the longitudinal-dynamics
  + crude powertrain model in pure NumPy. Used by ``run_demo`` whenever
  ``--mock`` is *not* passed. The real FASTSim-2 backend lands W1-A1.3 as
  a drop-in replacement for the integrator inside this function — the
  output schema (``DF_COLS``) is intentionally aligned with FASTSim's
  per-second output so the swap is one-file.
- :func:`mock_cycle` — deterministic synthetic generator; used by
  ``--mock`` and by the integration tests.
- :func:`stream_cycle` — yields each row of a cycle DataFrame as a dict.

The vehicle physics in :func:`run_cycle` are:

    F_long(t) = m·a + ½ρCdAv² · sign(v) + m·g·Crr
    P_motor   = F_long · v          (positive = traction; negative = brake)
    regen ≤ min(|P_motor|, P_regen_max)  whenever P_motor < 0
    friction = max(0, |P_motor| − regen)

This is a *standalone* powertrain integrator — no FASTSim dependency. It
matches the mock cycle's physics so both paths produce comparable outputs.

References:
    - NREL FASTSim documentation: https://github.com/NREL/fastsim
    - Validation methodology: ``docs/VALIDATION.md``
"""

from __future__ import annotations

import math
from collections.abc import Iterator
from dataclasses import dataclass

import numpy as np
import pandas as pd

from axiom_w.drivecycles import load_cycle


# ---------------------------------------------------------------------------
# Specs
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class VehicleSpec:
    """Lightweight vehicle identifier."""

    name: str
    """Slug, e.g. ``2020_tesla_model_3``."""


@dataclass(frozen=True, slots=True)
class CycleSpec:
    """Lightweight drive-cycle identifier."""

    name: str
    """Slug, e.g. ``wltc``, ``udds``, ``us06``, ``midc``."""


# ---------------------------------------------------------------------------
# DataFrame columns (canonical names — used by RegenWear, AeroShutter, WheelRange)
# ---------------------------------------------------------------------------
DF_COLS: tuple[str, ...] = (
    "t_s",                  # seconds since cycle start
    "speed_mps",            # vehicle speed (m/s)
    "accel_mps2",           # longitudinal acceleration (m/s^2)
    "motor_torque_nm",      # motor shaft torque (N·m)
    "regen_power_w",        # regenerative power (W, positive = into battery)
    "friction_brake_w",     # mechanical brake dissipation (W)
    "soc",                  # 0..1 state of charge
    "energy_used_kwh",      # cumulative since cycle start (kWh)
    "yaw_rate_rps",         # rad/s (used by Pacejka lateral & AeroShutter yaw effect)
    "ride_height_proxy",    # 0..1, used by AeroShutter Cd surrogate
)


# ---------------------------------------------------------------------------
# Vehicle parameter table (W2 default for the demo)
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class VehicleParams:
    """Per-vehicle physical parameters.

    The W2 demo ships only the ``2020_tesla_model_3`` entry; W4-A4.4 adds
    Argonne-D3-validated entries for 2023 Hyundai Ioniq 5 and 2019 Nissan
    Leaf ePlus. See ``docs/VALIDATION.md``.
    """

    name: str
    mass_kg: float
    drag_coef: float
    frontal_area_m2: float
    rolling_resistance_coef: float
    wheel_radius_m: float
    max_regen_power_w: float
    battery_capacity_kwh: float
    motor_efficiency: float = 0.92


VEHICLE_PARAMS: dict[str, VehicleParams] = {
    "2020_tesla_model_3": VehicleParams(
        name="2020 Tesla Model 3 (75 kWh)",
        mass_kg=1900.0,
        drag_coef=0.23,
        frontal_area_m2=2.22,
        rolling_resistance_coef=0.009,
        wheel_radius_m=0.34,
        max_regen_power_w=60_000.0,
        battery_capacity_kwh=75.0,
    ),
}


def get_vehicle_params(vehicle: VehicleSpec) -> VehicleParams:
    """Return parameters for a known vehicle slug."""
    if vehicle.name not in VEHICLE_PARAMS:
        avail = ", ".join(sorted(VEHICLE_PARAMS)) or "(none)"
        raise KeyError(f"Unknown vehicle '{vehicle.name}'. Known: {avail}")
    return VEHICLE_PARAMS[vehicle.name]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def run_cycle(vehicle: VehicleSpec, cycle: CycleSpec) -> pd.DataFrame:
    """Run a vehicle through a real drive cycle and return a DataFrame.

    Pure-NumPy longitudinal-dynamics integrator. The output schema matches
    :data:`DF_COLS` exactly so the FASTSim backend can be swapped in later
    without touching downstream code.

    Args:
        vehicle: vehicle slug; must be in :data:`VEHICLE_PARAMS`.
        cycle: drive-cycle slug; loaded by :func:`axiom_w.drivecycles.load_cycle`.

    Returns:
        DataFrame with one row per second.

    Raises:
        KeyError: unknown vehicle.
        FileNotFoundError: unknown cycle.
    """
    p = get_vehicle_params(vehicle)
    dc = load_cycle(cycle.name)

    n = len(dc.t_s)
    speed = np.asarray(dc.speed_mps, dtype=float)
    accel = np.asarray(dc.accel_mps2, dtype=float)
    t_s = np.asarray(dc.t_s, dtype=float)

    rho = 1.225
    g = 9.80665
    drag = 0.5 * rho * p.drag_coef * p.frontal_area_m2 * speed**2
    rolling = p.mass_kg * g * p.rolling_resistance_coef * (speed > 0.05)
    f_long = p.mass_kg * accel + drag * np.sign(speed) + rolling
    motor_torque = f_long * p.wheel_radius_m

    # Power book-keeping.
    motor_power = f_long * speed  # +ve when traction, -ve when braking
    regen_power = np.minimum(np.maximum(-motor_power, 0.0), p.max_regen_power_w)
    friction_brake = np.maximum(-motor_power - regen_power, 0.0)

    # Energy bookkeeping with motor-efficiency drag.
    pos_power = np.maximum(motor_power, 0.0) / p.motor_efficiency
    neg_power = -regen_power * p.motor_efficiency  # regen returns to battery
    instantaneous_battery_w = pos_power + neg_power
    # Cumulative energy used (J → kWh).
    energy_used_kwh = np.cumsum(instantaneous_battery_w * 1.0) / 3.6e6
    initial_soc = 0.85
    soc = np.clip(initial_soc - energy_used_kwh / p.battery_capacity_kwh, 0.0, 1.0)

    # Yaw rate proxy: small oscillation; cycles don't include yaw, so we
    # synthesise a band-limited signal so AeroShutter and the EKF have
    # *something* to react to. Real cycles with yaw lookups land W4.
    yaw_rate = 0.05 * np.sin(2 * math.pi * t_s / 23.0)

    # Ride-height proxy 0..1 — drops slightly under heavy regen/brake.
    ride_height = np.clip(
        0.5
        + 0.2 * np.sin(2 * math.pi * t_s / 41.0)
        - 3e-7 * (regen_power + friction_brake),
        0.0,
        1.0,
    )

    return pd.DataFrame(
        {
            "t_s": t_s,
            "speed_mps": speed,
            "accel_mps2": accel,
            "motor_torque_nm": motor_torque,
            "regen_power_w": regen_power,
            "friction_brake_w": friction_brake,
            "soc": soc,
            "energy_used_kwh": energy_used_kwh,
            "yaw_rate_rps": yaw_rate,
            "ride_height_proxy": ride_height,
        },
        columns=DF_COLS,
    )


# ---------------------------------------------------------------------------
# Mock generator — used for W1 deliverable + W7 dry-run failure mode
# ---------------------------------------------------------------------------
def mock_cycle(vehicle: VehicleSpec, cycle: CycleSpec, *, duration_s: int = 90) -> pd.DataFrame:
    """Synthesise a plausible drive-cycle DataFrame without running FASTSim.

    The shape is a smoothed pseudo-WLTC: rolling acceleration/deceleration
    around a slowly increasing average speed, with regen during decel and
    friction brake during the deepest decel events.

    The output is *deterministic* given (vehicle, cycle, duration_s) because
    we seed numpy on those three values — see ``docs/RISKS.md`` R2 ("Demo
    magic" trap). Replay-mode reads this same kind of payload from a JSONL.

    Args:
        vehicle: vehicle identifier (currently only its name affects the seed).
        cycle: cycle identifier (ditto).
        duration_s: how many seconds to synthesise.

    Returns:
        DataFrame with :data:`DF_COLS`.
    """
    seed = abs(hash((vehicle.name, cycle.name, duration_s))) % (2**32)
    rng = np.random.default_rng(seed)

    t = np.arange(duration_s, dtype=float)
    # Base speed profile: a couple of overlaid sines + a slow ramp,
    # ensuring 0..30 m/s envelope.
    base = (
        12.0
        + 8.0 * np.sin(2 * math.pi * t / 47.0)
        + 4.0 * np.sin(2 * math.pi * t / 17.0 + 1.3)
        + 0.04 * t
    )
    # Sprinkle in stop-go events so RegenWear sees regen-vs-friction transitions
    base = np.clip(base + 1.5 * rng.standard_normal(t.shape), 0.0, 30.0)
    speed_mps = base.copy()
    accel = np.gradient(speed_mps, t)

    # Motor torque: ~ proportional to accel + drag + rolling.
    # Pure physical model so the WheelRange RLS can recover (mass, Cd, Crr)
    # exactly. Any unphysical offset (e.g. a constant accessory load) would
    # be absorbed into Crr — see W1 commit notes.
    mass_kg = 1900.0
    wheel_radius_m = 0.34
    drag_force = 0.5 * 1.225 * 0.23 * 2.22 * speed_mps**2
    rolling_force = mass_kg * 9.81 * 0.009
    f_long = mass_kg * accel + drag_force * np.sign(speed_mps) + rolling_force
    motor_torque = f_long * wheel_radius_m  # gear ratio = 1 for the mock

    # Regen power ~ negative motor power capped, friction brake = the rest
    motor_power = motor_torque * (speed_mps / wheel_radius_m)
    regen_power = np.clip(-motor_power, 0.0, 60_000.0)  # 60 kW cap
    friction_brake = np.maximum(-motor_power - regen_power, 0.0)

    # SoC bookkeeping
    energy_used_kwh = np.cumsum(np.clip(motor_power, 0.0, None) - regen_power) / 3.6e6
    initial_soc = 0.85
    soc = np.clip(initial_soc - energy_used_kwh / 75.0, 0.05, 1.0)

    # Yaw rate (small, oscillating)
    yaw_rate = 0.05 * np.sin(2 * math.pi * t / 23.0) + 0.005 * rng.standard_normal(t.shape)

    # Ride height proxy 0..1 — drops slightly under heavy regen/brake
    ride_height = np.clip(
        0.5 + 0.2 * np.sin(2 * math.pi * t / 41.0) - 0.0003 * (regen_power + friction_brake),
        0.0,
        1.0,
    )

    df = pd.DataFrame(
        {
            "t_s": t,
            "speed_mps": speed_mps,
            "accel_mps2": accel,
            "motor_torque_nm": motor_torque,
            "regen_power_w": regen_power,
            "friction_brake_w": friction_brake,
            "soc": soc,
            "energy_used_kwh": energy_used_kwh,
            "yaw_rate_rps": yaw_rate,
            "ride_height_proxy": ride_height,
        },
        columns=DF_COLS,
    )
    return df


def stream_cycle(df: pd.DataFrame) -> Iterator[dict[str, float]]:
    """Yield each row of a cycle DataFrame as a plain dict.

    Used by :mod:`axiom_w.cli.run_demo` to replay a DataFrame through
    :class:`axiom_w.simbus.SimBus` at wall-clock-equivalent rate.
    """
    for _, row in df.iterrows():
        yield row.to_dict()
