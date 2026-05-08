"""Nonlinear MPC for the active aerodynamic shutter.

The plan (``docs/PLAN.md`` + ``docs/adr/0004-mpc-fallback-strategy.md``) is
that the production MPC uses ``do-mpc`` with IPOPT under the hood. To keep
the W1/W2 demo runnable without forcing every contributor to wrestle with
CasADi/IPOPT install on Windows, this module ships a *pure-scipy* fallback
that solves the same underlying optimal-control problem with
``scipy.optimize.minimize`` (SLSQP).

The two paths are interface-compatible: both produce the same
``MpcResult`` payload and the same simbus message. The ``W3-A3.3`` task
swaps in ``do-mpc`` (which gives 5–50 ms vs SLSQP's ~50–200 ms) — this is
the gate that decides between Tier 1 (do-mpc 50 ms) and Tier 2 (do-mpc
100 ms / scipy fallback) per ADR-0004.

State variables
---------------
    x = [shutter_angle, thermal_proxy]  ∈ R^2

Control variable
----------------
    u = [shutter_rate]  ∈ R

Dynamics (Euler integration, Δt = step_ms/1000)
-----------------------------------------------
    shutter_angle[k+1] = shutter_angle[k] + Δt · shutter_rate[k]
    thermal_proxy[k+1] = thermal_proxy[k]
                      + Δt · (1/τ) · (W_brake[k] − h(θ, v) · thermal_proxy[k])

with τ a brake-disc thermal time constant and h(θ, v) the convective
coefficient — open shutter ⇒ high h; closed shutter ⇒ low h.

Cost
----
    J = Σ_k ( w_e · drag_energy[k]  +  w_t · max(0, T[k] − T_max)^2 )

Constraints
-----------
    0  ≤  shutter_angle[k]  ≤  π/2
    -shutter_rate_max  ≤  shutter_rate[k]  ≤  shutter_rate_max

Patent-hygiene note: claim 2(c) in ``docs/IP_NOTES.md``.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize

from axiom_w.aeroshutter.cd_surrogate import CdInput, predict_analytical
from axiom_w.telemetry.schema import MpcStatus


# ---------------------------------------------------------------------------
# Result + config
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class MpcResult:
    """One MPC solve."""

    shutter_angle_rad: float
    shutter_rate_rps: float
    thermal_proxy_K: float
    solve_ms: float
    status: MpcStatus


@dataclass(frozen=True, slots=True)
class MpcConfig:
    """MPC tuning (frozen for reproducibility)."""

    horizon_steps: int = 20
    step_ms: int = 50

    weight_energy: float = 1.0
    weight_thermal: float = 50.0

    t_max_K: float = 423.15  # ~150 °C disc-temperature ceiling
    t_amb_K: float = 298.15  # 25 °C
    thermal_tau_s: float = 8.0
    """Brake-disc RC time constant; rough Tesla-class default."""
    convective_coeff_open: float = 0.30
    """h at fully-open shutter, normalised to thermal_proxy units."""
    convective_coeff_closed: float = 0.05
    """h at fully-closed shutter."""

    shutter_rate_max_rps: float = 1.5
    shutter_angle_max_rad: float = math.pi / 2

    # SLSQP solver settings.
    solver_max_iter: int = 60
    solver_ftol: float = 1e-5

    # Drag-energy weighting (kWh equivalent per Cd unit per second; the
    # absolute scale is arbitrary — only relative weighting vs thermal cost
    # matters for the optimum).
    drag_scale: float = 1e3


DEFAULT_CONFIG = MpcConfig()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _convective_h(angle_rad: float, cfg: MpcConfig) -> float:
    """Linearly interpolate between open-h and closed-h based on shutter angle."""
    a = max(0.0, min(cfg.shutter_angle_max_rad, angle_rad))
    fraction_closed = a / cfg.shutter_angle_max_rad
    return (
        cfg.convective_coeff_open
        - fraction_closed * (cfg.convective_coeff_open - cfg.convective_coeff_closed)
    )


def _drag_energy(speed_mps: float, cd: float, cfg: MpcConfig) -> float:
    """Approximate per-step drag energy proxy.

    P_drag = 0.5 ρ A Cd v^3  →  energy ≈ P_drag · Δt.
    We strip the ρA constant (gets folded into cfg.drag_scale) since only
    relative cost matters.
    """
    rho_A = 2.7  # ρ ≈ 1.225 × A ≈ 2.22
    return 0.5 * rho_A * cd * (speed_mps**3) * (cfg.step_ms / 1000.0) * cfg.drag_scale


# ---------------------------------------------------------------------------
# Optimisation problem
# ---------------------------------------------------------------------------
def _build_problem(
    *,
    initial_state: tuple[float, float],
    forecast: list[tuple[float, float, float]],
    cfg: MpcConfig,
):
    """Build closures for cost + jacobian-free SLSQP.

    Args:
        initial_state: (shutter_angle, thermal_proxy) at k=0.
        forecast: list of length ``horizon_steps`` of
            ``(speed_mps, yaw_rate_rps, ride_height_proxy)``.
        cfg: MPC config.

    Returns:
        cost(u), bounds, x0 — sufficient inputs to ``scipy.optimize.minimize``.
    """
    N = cfg.horizon_steps
    if len(forecast) != N:
        raise ValueError(f"forecast length {len(forecast)} != horizon {N}")

    dt = cfg.step_ms / 1000.0
    a0, T0 = initial_state

    def simulate(u: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        angle = np.empty(N + 1)
        thermal = np.empty(N + 1)
        angle[0] = a0
        thermal[0] = T0
        for k in range(N):
            angle[k + 1] = float(
                np.clip(angle[k] + dt * u[k], 0.0, cfg.shutter_angle_max_rad)
            )
            # W_brake forecast: zero in W2 (no brake-event lookahead). The
            # disc cools passively toward ambient. W3-A3.6 wires the real
            # brake-power forecast from the RegenWear regen_split outputs.
            W_brake = 0.0
            h_k = _convective_h(angle[k], cfg)
            dT = (1.0 / cfg.thermal_tau_s) * (W_brake - h_k * (thermal[k] - cfg.t_amb_K))
            thermal[k + 1] = thermal[k] + dt * dT
        return angle, thermal

    def cost(u: np.ndarray) -> float:
        angle, thermal = simulate(u)
        J = 0.0
        for k in range(N):
            speed_k, yaw_k, rh_k = forecast[k]
            cd = predict_analytical(
                CdInput(
                    speed_mps=speed_k,
                    yaw_rate_rps=yaw_k,
                    ride_height_proxy=rh_k,
                    shutter_angle_rad=float(angle[k + 1]),
                )
            )
            J += cfg.weight_energy * _drag_energy(speed_k, cd, cfg)
            over = max(0.0, thermal[k + 1] - cfg.t_max_K)
            J += cfg.weight_thermal * over * over
        return float(J)

    bounds = [
        (-cfg.shutter_rate_max_rps, cfg.shutter_rate_max_rps) for _ in range(N)
    ]
    # Warm start: nudge the optimiser off the u=0 plateau so SLSQP can pick
    # up the gradient. Starting at a moderate positive rate reflects the
    # *physical* prior that closing is favoured at cruise; the optimiser
    # remains free to back off if the thermal cost rises.
    u0 = np.full(N, 0.25 * cfg.shutter_rate_max_rps)
    return cost, bounds, u0, simulate


# ---------------------------------------------------------------------------
# Public solver
# ---------------------------------------------------------------------------
class AeroShutterMPC:
    """do-mpc-style controller; W1/W2 ships a scipy-SLSQP backend.

    Usage::

        mpc = AeroShutterMPC(MpcConfig())
        result = mpc.solve(
            shutter_angle_rad=0.3,
            thermal_proxy_K=320.0,
            forecast=[(15.0, 0.0, 0.5)] * 20,  # constant-cruise forecast
        )
    """

    def __init__(self, cfg: MpcConfig | None = None) -> None:
        self.cfg = cfg or DEFAULT_CONFIG

    def solve(
        self,
        *,
        shutter_angle_rad: float,
        thermal_proxy_K: float,
        forecast: list[tuple[float, float, float]] | None = None,
        speed_mps: float | None = None,
        yaw_rate_rps: float | None = None,
        ride_height_proxy: float | None = None,
    ) -> MpcResult:
        """Solve one MPC horizon and return the first control move.

        Two call styles supported:

        1. **Multi-step forecast.**  Pass ``forecast`` — a list of
           ``horizon_steps`` 3-tuples ``(speed_mps, yaw_rate_rps,
           ride_height_proxy)``.  Recommended; lets the simbus driver
           anticipate cycle features.
        2. **Constant-cruise forecast.**  Pass ``speed_mps``,
           ``yaw_rate_rps``, ``ride_height_proxy`` instead; the MPC then
           assumes the disturbance signals stay constant over the horizon.
           Good enough for the W1/W2 demo.
        """
        if forecast is None:
            if speed_mps is None or yaw_rate_rps is None or ride_height_proxy is None:
                raise ValueError(
                    "Either 'forecast' or all of (speed_mps, yaw_rate_rps, "
                    "ride_height_proxy) must be supplied."
                )
            forecast = [
                (float(speed_mps), float(yaw_rate_rps), float(ride_height_proxy))
                for _ in range(self.cfg.horizon_steps)
            ]

        cost, bounds, u0, simulate = _build_problem(
            initial_state=(float(shutter_angle_rad), float(thermal_proxy_K)),
            forecast=forecast,
            cfg=self.cfg,
        )

        t_start = time.perf_counter()
        try:
            res = minimize(
                cost,
                u0,
                method="SLSQP",
                bounds=bounds,
                options={
                    "maxiter": self.cfg.solver_max_iter,
                    "ftol": self.cfg.solver_ftol,
                },
            )
            solve_ms = (time.perf_counter() - t_start) * 1000.0
            if not res.success:
                # SLSQP often "fails" in the sense of not strictly converging
                # within ftol but still produces a reasonable u; we accept it
                # and flag via status.
                status = MpcStatus.AMPC_FALLBACK
                u_star = np.asarray(res.x)
            else:
                status = MpcStatus.OK
                u_star = np.asarray(res.x)
        except Exception:
            solve_ms = (time.perf_counter() - t_start) * 1000.0
            return MpcResult(
                shutter_angle_rad=float(shutter_angle_rad),
                shutter_rate_rps=0.0,
                thermal_proxy_K=float(thermal_proxy_K),
                solve_ms=solve_ms,
                status=MpcStatus.INFEASIBLE,
            )

        angle, thermal = simulate(u_star)
        return MpcResult(
            shutter_angle_rad=float(angle[1]),
            shutter_rate_rps=float(u_star[0]),
            thermal_proxy_K=float(thermal[1]),
            solve_ms=solve_ms,
            status=status,
        )
