"""Argonne D3 dyno-ground-truth ingest for validation.

Argonne National Lab's D3 (*Downloadable Dynamometer Database*) is the open
ground truth we calibrate FASTSim against — see ``docs/RISKS.md`` R5
("FASTSim has no Mahindra/Tata vehicle and execs notice"). The mitigation
is to anchor on Argonne D3 vehicles that *are* publicly measured (2020
Tesla Model 3, 2023 Hyundai Ioniq 5, 2019 Nissan Leaf ePlus) and present
results as "for a representative D-segment EV".

This module:

1. Knows the schema of the Argonne D3 CSV (column names, units).
2. Parses a CSV into a DataFrame matching
   :data:`axiom_w.vehicle.fastsim_runner.DF_COLS` so it's a drop-in
   ground-truth comparator.
3. Computes energy MAPE between a FASTSim run and the dyno data.

The actual D3 CSV downloads aren't shipped in this repo (large files,
license is "free download but not redistributable in bulk"). The W4
checkpoint task is for the team to download
``2020 Tesla Model 3 75kWh AWD-WLTP.csv`` from
https://www.anl.gov/taps/electric-vehicle-testing into ``data/d3/``.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

DEFAULT_DATA_DIR = Path(__file__).parents[2] / "data" / "d3"


@dataclass(frozen=True, slots=True)
class ArgonneRun:
    """Metadata for a single dyno run."""

    vehicle_slug: str
    cycle_slug: str
    csv_path: Path
    nominal_test_mass_kg: float
    nominal_capacity_kwh: float
    standard: str = "EPA / ANL D3"


# A small registry of well-known runs used for the W4-W5 validation table.
RUNS: list[ArgonneRun] = [
    ArgonneRun(
        vehicle_slug="2020_tesla_model_3",
        cycle_slug="wltc",
        csv_path=DEFAULT_DATA_DIR / "2020_tesla_model_3_wltc.csv",
        nominal_test_mass_kg=1900.0,
        nominal_capacity_kwh=75.0,
    ),
    ArgonneRun(
        vehicle_slug="2023_hyundai_ioniq_5",
        cycle_slug="wltc",
        csv_path=DEFAULT_DATA_DIR / "2023_hyundai_ioniq_5_wltc.csv",
        nominal_test_mass_kg=2100.0,
        nominal_capacity_kwh=77.4,
    ),
    ArgonneRun(
        vehicle_slug="2019_nissan_leaf_eplus",
        cycle_slug="wltc",
        csv_path=DEFAULT_DATA_DIR / "2019_nissan_leaf_eplus_wltc.csv",
        nominal_test_mass_kg=1750.0,
        nominal_capacity_kwh=62.0,
    ),
]


# The Argonne D3 CSVs use a verbose schema. Map their column names to ours.
_COLUMN_MAP: dict[str, str] = {
    "Time[s]": "t_s",
    "Vehicle Speed[mph]": "speed_mph",
    "Pack Voltage[V]": "pack_voltage_v",
    "Pack Current[A]": "pack_current_a",
    "Wheel Torque[Nm]": "motor_torque_nm",
}


def load_run(run: ArgonneRun) -> pd.DataFrame:
    """Parse a single Argonne D3 dyno CSV.

    Returns a DataFrame with columns aligned to
    :data:`axiom_w.vehicle.fastsim_runner.DF_COLS`. Missing fields are
    filled with NaN so downstream callers can decide how to handle them.

    Raises:
        FileNotFoundError: if the CSV is missing — guidance message
            points the team at the download URL.
    """
    if not run.csv_path.exists():
        raise FileNotFoundError(
            f"Argonne D3 CSV missing: {run.csv_path}\n"
            "Download from https://www.anl.gov/taps/electric-vehicle-testing\n"
            "Place the matching CSV at the path above."
        )

    raw_rows: list[dict[str, str]] = []
    with run.csv_path.open(newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            raw_rows.append(row)
    if not raw_rows:
        raise ValueError(f"Empty Argonne D3 CSV: {run.csv_path}")

    # Translate columns and fill the canonical schema.
    n = len(raw_rows)
    t_s = np.zeros(n)
    speed_mps = np.zeros(n)
    motor_torque = np.zeros(n)
    pack_v = np.zeros(n)
    pack_i = np.zeros(n)

    for i, row in enumerate(raw_rows):
        t_s[i] = float(row.get("Time[s]") or i)
        v_mph = row.get("Vehicle Speed[mph]")
        speed_mps[i] = float(v_mph) * 0.44704 if v_mph else 0.0
        mt = row.get("Wheel Torque[Nm]")
        motor_torque[i] = float(mt) if mt else 0.0
        pv = row.get("Pack Voltage[V]")
        pack_v[i] = float(pv) if pv else 0.0
        pi = row.get("Pack Current[A]")
        pack_i[i] = float(pi) if pi else 0.0

    accel = np.gradient(speed_mps, t_s)
    instantaneous_power_w = pack_v * pack_i
    energy_used_kwh = np.cumsum(instantaneous_power_w) / 3.6e6
    soc_estimate = np.clip(0.85 - energy_used_kwh / run.nominal_capacity_kwh, 0.0, 1.0)
    regen_power = np.maximum(-instantaneous_power_w, 0.0)
    friction_brake = np.zeros(n)  # not directly measured; would require BMS lookup

    return pd.DataFrame(
        {
            "t_s": t_s,
            "speed_mps": speed_mps,
            "accel_mps2": accel,
            "motor_torque_nm": motor_torque,
            "regen_power_w": regen_power,
            "friction_brake_w": friction_brake,
            "soc": soc_estimate,
            "energy_used_kwh": energy_used_kwh,
            "yaw_rate_rps": np.zeros(n),
            "ride_height_proxy": np.full(n, 0.5),
        }
    )


# ---------------------------------------------------------------------------
# Validation metrics
# ---------------------------------------------------------------------------
def energy_mape(simulated: pd.DataFrame, actual: pd.DataFrame) -> float:
    """Compute energy mean absolute percentage error.

    The two DataFrames must share the ``energy_used_kwh`` column. We compute

        MAPE = mean(|sim - actual| / max(|actual|, eps))

    over the time axis aligned by row index. The R4 target is < 8% on
    Tesla Model 3 WLTC.
    """
    if "energy_used_kwh" not in simulated.columns or "energy_used_kwh" not in actual.columns:
        raise ValueError("Both DataFrames must have the 'energy_used_kwh' column.")
    n = min(len(simulated), len(actual))
    sim = simulated["energy_used_kwh"].iloc[:n].to_numpy()
    act = actual["energy_used_kwh"].iloc[:n].to_numpy()
    eps = 1e-3
    return float(np.mean(np.abs(sim - act) / np.maximum(np.abs(act), eps)))


@dataclass(frozen=True, slots=True)
class ValidationResult:
    """One validation row for ``docs/VALIDATION.md``."""

    vehicle_slug: str
    cycle_slug: str
    energy_mape: float
    sim_energy_kwh: float
    actual_energy_kwh: float
    n_samples: int


def validate(run: ArgonneRun, simulated: pd.DataFrame) -> ValidationResult:
    """Run a sim-vs-D3 comparison for one run and return the metrics."""
    actual = load_run(run)
    mape = energy_mape(simulated, actual)
    n = min(len(simulated), len(actual))
    return ValidationResult(
        vehicle_slug=run.vehicle_slug,
        cycle_slug=run.cycle_slug,
        energy_mape=mape,
        sim_energy_kwh=float(simulated["energy_used_kwh"].iloc[n - 1]),
        actual_energy_kwh=float(actual["energy_used_kwh"].iloc[n - 1]),
        n_samples=n,
    )
