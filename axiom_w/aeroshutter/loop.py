"""AeroShutter control loop driver — Tier 1 / Tier 2 / Tier 3 fallback runtime.

Implements the three-tiered fallback from
``docs/adr/0004-mpc-fallback-strategy.md``:

- **Tier 1**: nominal MPC at 50 ms (or 100 ms via env override).
- **Tier 3**: AMPC distilled model at sub-1 ms.
- Auto-fallback: track P95 of the rolling solve-time over a 5-second window;
  if it exceeds the loop budget, flip to Tier 3 and emit ``mpc_status =
  "ampc_fallback"`` on every snapshot. A separate "recovery" check after
  10 seconds of stable AMPC operation can swing back to Tier 1 — but for
  the demo we lock in Tier 3 once we've fallen.

Two operating modes:

1. **Forced**: caller passes ``use_ampc=True`` to lock to Tier 3.
2. **Auto**: caller passes ``use_ampc=False`` (default); the loop starts
   in Tier 1 and falls back on its own if the budget is exceeded.

Patent-hygiene note: claim 2(e) in ``docs/IP_NOTES.md`` — "a loop driver
that selects between an underlying MPC and an approximate-MPC variant
based on observed solve-time vs a configurable budget".
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

from axiom_w.aeroshutter.ampc_distill import (
    DEFAULT_MODEL_PATH,
    AmpcInput,
    predict as ampc_predict,
)
from axiom_w.aeroshutter.cd_surrogate import CdInput, predict_analytical
from axiom_w.aeroshutter.mpc import AeroShutterMPC, MpcConfig, MpcResult
from axiom_w.simbus import SimBus
from axiom_w.telemetry.schema import AeroSnapshot, MpcStatus

log = logging.getLogger(__name__)


@dataclass(slots=True)
class LoopState:
    """Mutable runtime state of the loop driver."""

    shutter_angle_rad: float = 0.0
    thermal_proxy_K: float = 313.0
    in_ampc_fallback: bool = False
    solve_history_ms: deque[float] = field(default_factory=lambda: deque(maxlen=50))
    cd_baseline_open: float = 0.232


@dataclass(frozen=True, slots=True)
class LoopConfig:
    """Loop-driver configuration."""

    loop_ms: int = 50
    """Target loop period in milliseconds. 50 ms = Tier 1, 100 ms = Tier 2."""

    p95_budget_ms_multiplier: float = 1.0
    """Trigger fallback when P95 over the rolling window exceeds
    ``loop_ms * multiplier``. Default 1.0 means "any time we exceed the
    loop budget at the 95th percentile, fall back". Tighter teams pick 0.8."""

    history_window_size: int = 50
    """Rolling-window size over which P95 is computed."""

    use_ampc: bool = False
    """If True, skip Tier 1 entirely and run Tier 3 from the start."""

    ampc_model_path: Path = DEFAULT_MODEL_PATH


def _percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    idx = max(0, min(len(s) - 1, int(round(q * (len(s) - 1)))))
    return s[idx]


def _step_thermal(
    thermal_K: float,
    angle_rad: float,
    *,
    dt_s: float,
    mpc_cfg: MpcConfig,
) -> float:
    """Integrate the thermal-proxy state by one tick.

    Mirrors the dynamics inside :func:`axiom_w.aeroshutter.mpc._build_problem`
    but is run *outside* the optimiser as the runtime state update.
    """
    import math

    a = max(0.0, min(mpc_cfg.shutter_angle_max_rad, angle_rad))
    fraction_closed = a / mpc_cfg.shutter_angle_max_rad
    h = (
        mpc_cfg.convective_coeff_open
        - fraction_closed * (mpc_cfg.convective_coeff_open - mpc_cfg.convective_coeff_closed)
    )
    # Real W_brake input is wired W3-A3.6; for now zero (passive cooling).
    W_brake = 0.0
    dT = (1.0 / mpc_cfg.thermal_tau_s) * (W_brake - h * (thermal_K - mpc_cfg.t_amb_K))
    return float(thermal_K + dt_s * dT)


def _make_aero_snapshot(
    *,
    cycle_t_s: float,
    state: LoopState,
    speed_mps: float,
    yaw_rate_rps: float,
    ride_height_proxy: float,
    shutter_rate_rps: float,
    solve_ms: float,
    status: MpcStatus,
) -> AeroSnapshot:
    cd = predict_analytical(
        CdInput(
            speed_mps=speed_mps,
            yaw_rate_rps=yaw_rate_rps,
            ride_height_proxy=ride_height_proxy,
            shutter_angle_rad=state.shutter_angle_rad,
        )
    )
    cd_open_now = predict_analytical(
        CdInput(
            speed_mps=speed_mps,
            yaw_rate_rps=yaw_rate_rps,
            ride_height_proxy=ride_height_proxy,
            shutter_angle_rad=0.0,
        )
    )
    delta_cd = cd - cd_open_now
    energy_delta = 0.5 * 1.225 * 2.22 * (speed_mps**2) * delta_cd * 100.0 / 3.6e6
    return AeroSnapshot(
        cycle_t_s=cycle_t_s,
        shutter_angle=state.shutter_angle_rad,
        shutter_rate=shutter_rate_rps,
        cd_predicted=cd,
        cd_baseline=state.cd_baseline_open,
        mpc_solve_ms=solve_ms,
        mpc_status=status,
        thermal_proxy=state.thermal_proxy_K,
        energy_delta_kwh_per_100km=energy_delta,
    )


async def run(
    bus: SimBus,
    *,
    forecast_provider,
    loop_cfg: LoopConfig | None = None,
    mpc_cfg: MpcConfig | None = None,
    duration_s: float = 60.0,
    channel_name: str = "aero",
) -> dict[str, int]:
    """Run the AeroShutter control loop until ``duration_s`` elapses.

    Args:
        bus: SimBus used to publish AeroSnapshot.
        forecast_provider: an async-callable invoked once per loop tick.
            It receives the current cycle-time (seconds) and returns the
            tuple ``(speed_mps, yaw_rate_rps, ride_height_proxy)``. Tests
            and the offline driver provide a function that reads from a
            pre-loaded drive-cycle DataFrame.
        loop_cfg: loop-driver settings. Default uses 50 ms target.
        mpc_cfg: MPC settings (passed to :class:`AeroShutterMPC`).
        duration_s: how long to run, in seconds of *cycle* time.
        channel_name: simbus channel name for AeroSnapshot.

    Returns:
        Counters dict: ``{"ticks", "tier1_solves", "tier3_solves", "fallbacks"}``.
    """
    lcfg = loop_cfg or LoopConfig()
    mcfg = mpc_cfg or MpcConfig(
        horizon_steps=10, step_ms=lcfg.loop_ms
    )

    chan = bus.channel(channel_name)
    state = LoopState()
    mpc = AeroShutterMPC(mcfg)

    counters = {
        "ticks": 0,
        "tier1_solves": 0,
        "tier3_solves": 0,
        "fallbacks": 0,
    }

    dt_s = lcfg.loop_ms / 1000.0
    cycle_t_s = 0.0

    while cycle_t_s < duration_s:
        speed_mps, yaw_rate_rps, ride_height_proxy = await forecast_provider(cycle_t_s)

        use_tier3 = state.in_ampc_fallback or lcfg.use_ampc

        if use_tier3:
            t0 = time.perf_counter()
            res = ampc_predict(
                lcfg.ampc_model_path,
                AmpcInput(
                    shutter_angle_rad=state.shutter_angle_rad,
                    thermal_proxy_K=state.thermal_proxy_K,
                    speed_mps=speed_mps,
                    yaw_rate_rps=yaw_rate_rps,
                    ride_height_proxy=ride_height_proxy,
                ),
            )
            solve_ms = (time.perf_counter() - t0) * 1000.0
            shutter_rate = res.shutter_rate_rps
            status = MpcStatus.AMPC_FALLBACK
            counters["tier3_solves"] += 1
        else:
            t0 = time.perf_counter()
            mpc_res: MpcResult = mpc.solve(
                shutter_angle_rad=state.shutter_angle_rad,
                thermal_proxy_K=state.thermal_proxy_K,
                speed_mps=speed_mps,
                yaw_rate_rps=yaw_rate_rps,
                ride_height_proxy=ride_height_proxy,
            )
            solve_ms = (time.perf_counter() - t0) * 1000.0
            shutter_rate = mpc_res.shutter_rate_rps
            status = mpc_res.status
            counters["tier1_solves"] += 1

        # Integrate runtime state.
        state.shutter_angle_rad = max(
            0.0,
            min(
                mcfg.shutter_angle_max_rad,
                state.shutter_angle_rad + dt_s * shutter_rate,
            ),
        )
        state.thermal_proxy_K = _step_thermal(
            state.thermal_proxy_K,
            state.shutter_angle_rad,
            dt_s=dt_s,
            mpc_cfg=mcfg,
        )

        # Track solve-time history; auto-fallback if P95 exceeds budget.
        state.solve_history_ms.append(solve_ms)
        if not use_tier3 and len(state.solve_history_ms) >= lcfg.history_window_size:
            p95 = _percentile(list(state.solve_history_ms), 0.95)
            if p95 > lcfg.loop_ms * lcfg.p95_budget_ms_multiplier:
                state.in_ampc_fallback = True
                counters["fallbacks"] += 1
                log.warning(
                    "AeroShutter MPC P95 %.1f ms > budget %d ms; falling back to AMPC.",
                    p95,
                    lcfg.loop_ms,
                )

        # Publish.
        await chan.publish(
            _make_aero_snapshot(
                cycle_t_s=cycle_t_s,
                state=state,
                speed_mps=speed_mps,
                yaw_rate_rps=yaw_rate_rps,
                ride_height_proxy=ride_height_proxy,
                shutter_rate_rps=shutter_rate,
                solve_ms=solve_ms,
                status=status,
            )
        )

        counters["ticks"] += 1
        cycle_t_s += dt_s
        # Yield to the event loop so subscribers can drain.
        await asyncio.sleep(0)

    return counters
