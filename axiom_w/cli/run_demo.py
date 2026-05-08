"""``axiom-w run-demo`` — orchestrate a single demo run.

This is both the CLI entry point for ``make sim-wltc`` / ``make sim-mock``
and the orchestrator for ``make demo``.

W1 status: ``--mock`` mode is wired end-to-end:

1. Synthesise a deterministic 90 s WLTC-like cycle.
2. For each tick, run the three subsystems in sequence:
   - **RegenWear** — split torque, compute per-corner wear via the
     Pacejka-derived load-transfer + Grosch wear law, publish ``TyreSnapshot``.
   - **AeroShutter** — solve the 50 ms / 100 ms MPC, publish ``AeroSnapshot``.
   - **WheelRange** — run RLS + EKF, project range, publish ``RangeSnapshot``.
3. Print a summary table at the end (rich).

Live FASTSim mode is still stubbed in
:func:`axiom_w.vehicle.fastsim_runner.run_cycle` (lands W1-A1.3).

Usage::

    axiom-w --cycle wltc --vehicle 2020_tesla_model_3 --mock
    axiom-w --cycle wltc --vehicle 2020_tesla_model_3 --mock --duration-s 30 --print-ticks
"""

from __future__ import annotations

import asyncio
import math
import sys
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from axiom_w import __version__
from axiom_w.aeroshutter.cd_surrogate import CdInput, predict_analytical
from axiom_w.aeroshutter.mpc import AeroShutterMPC, MpcConfig
from axiom_w.regenwear.regen_split import RegenLimits, split_torque
from axiom_w.regenwear.wear_model import DEFAULT_PARAMS as DEFAULT_WEAR_PARAMS
from axiom_w.regenwear.wear_model import wear_rate
from axiom_w.simbus import SimBus
from axiom_w.telemetry.schema import (
    AeroSnapshot,
    Corner,
    Heartbeat,
    MpcStatus,
    RangeSnapshot,
    TyreSnapshot,
)
from axiom_w.vehicle.fastsim_runner import (
    CycleSpec,
    VehicleSpec,
    mock_cycle,
    run_cycle,
)
from axiom_w.vehicle.tyre_mf89 import load_transfer_4corner, tyre_force
from axiom_w.wheelrange.ekf import EkfConfig, WheelRangeEKF
from axiom_w.wheelrange.range_estimator import CycleAnticipator, project_range
from axiom_w.wheelrange.rls_forgetting import RlsConfig, RlsEstimator
from axiom_w.drivecycles import load_cycle

app = typer.Typer(
    no_args_is_help=False,
    add_completion=False,
    rich_markup_mode="rich",
    help="AXIOM-W demo runner.",
)
console = Console()


# ---------------------------------------------------------------------------
# Per-subsystem step
# ---------------------------------------------------------------------------
class _PipelineState:
    """Mutable accumulators carried across ticks."""

    def __init__(self, mass_kg: float = 1900.0) -> None:
        self.mass_kg = mass_kg
        self.wheelbase_m = 2.875
        self.track_m = 1.580
        self.cg_height_m = 0.55
        self.wheel_radius_m = 0.34
        self.battery_capacity_kwh = 75.0
        self.cum_wear_per_corner: dict[Corner, float] = dict.fromkeys(
            (Corner.FL, Corner.FR, Corner.RL, Corner.RR), 0.0
        )
        # AeroShutter state.
        self.shutter_angle_rad = 0.0
        self.thermal_proxy_K = 313.0  # 40 °C cold start
        self.cd_baseline_open = 0.232
        # RLS estimators (one per axle).
        self.rls_front = RlsEstimator(RlsConfig())
        self.rls_rear = RlsEstimator(RlsConfig())
        self.ekf = WheelRangeEKF(EkfConfig())
        self.last_ekf_t = 0.0
        # Cycle anticipator — set by run_demo when a real cycle is loaded.
        self.cycle_anticipator: CycleAnticipator | None = None


def _per_corner_kappa(motor_torque_per_wheel_nm: float, Fz_N: float) -> float:
    """Estimate longitudinal slip from per-wheel motor torque and normal load.

    Linearised inverse of Pacejka near κ=0: ``Fx ≈ BCD · κ`` with
    ``BCD ≈ 81 000 N/(unit κ)`` for a passenger tyre at Fz≈4.5 kN with our
    coefficient set. Above the linear region this under-estimates κ; that's
    fine for the W1 demo (we never enter the saturated regime). Real Pacejka
    inverse via Newton iteration lands W4-A4.4.
    """
    del Fz_N  # kept for future load-dependent stiffness; unused in linear regime.
    Fx_demand = motor_torque_per_wheel_nm / 0.34  # wheel radius
    longitudinal_stiffness = 81_000.0  # ≈ BCD at Fz=4.5 kN
    return Fx_demand / longitudinal_stiffness


def _step(
    state: _PipelineState,
    *,
    t_s: float,
    speed_mps: float,
    accel_mps2: float,
    motor_torque_nm: float,
    regen_power_w: float,
    friction_brake_w: float,
    soc: float,
    yaw_rate_rps: float,
    ride_height_proxy: float,
    mpc: AeroShutterMPC,
    publish_tick: bool,
) -> dict:
    """Run all three subsystems for one tick; return a dict of message
    candidates for the caller to publish."""
    g = 9.80665
    mass = state.mass_kg

    # 1. Load transfer — small lateral component synthesised from yaw rate.
    a_y = yaw_rate_rps * speed_mps  # ν · ω ≈ centripetal accel proxy
    load = load_transfer_4corner(
        mass_kg=mass,
        wheelbase_m=state.wheelbase_m,
        track_m=state.track_m,
        a_x=accel_mps2,
        a_y=a_y,
        cg_height_m=state.cg_height_m,
    )

    # 2. Torque split per axle.
    # Axle torque: 55/45 front/rear; brake demand activates only when
    # motor_torque_nm < 0 (decel).
    front_torque_demand = motor_torque_nm * 0.55
    rear_torque_demand = motor_torque_nm * 0.45
    front_brake = max(0.0, -front_torque_demand)
    rear_brake = max(0.0, -rear_torque_demand)
    front_alloc = split_torque(brake_demand_nm=front_brake, soc=soc, limits=RegenLimits())
    rear_alloc = split_torque(brake_demand_nm=rear_brake, soc=soc, limits=RegenLimits())

    # 3. Per-corner wear.
    tyre_msgs: list[TyreSnapshot] = []
    for corner in (Corner.FL, Corner.FR, Corner.RL, Corner.RR):
        Fz = load[corner]
        kappa = _per_corner_kappa(motor_torque_nm / 4.0, Fz)
        # Pacejka tyre force — use the result for Fx/Fy diagnostics; not
        # consumed downstream in this minimal pipeline.
        tf = tyre_force(corner, kappa, 0.01, Fz)
        regen_share = (
            front_alloc.regen_share
            if corner in (Corner.FL, Corner.FR)
            else rear_alloc.regen_share
        )
        tick = wear_rate(
            mu=0.9,
            Fz=Fz,
            kappa=kappa,
            speed_mps=speed_mps,
            regen_share=regen_share,
            params=DEFAULT_WEAR_PARAMS,
        )
        state.cum_wear_per_corner[corner] += tick.wear_rate_mg_per_s * 1.0
        tyre_msgs.append(
            TyreSnapshot(
                cycle_t_s=t_s,
                corner=corner,
                slip_long=kappa,
                slip_lat=0.01,
                Fz=Fz,
                Fx=tf.Fx,
                Fy=tf.Fy,
                wear_rate=tick.wear_rate_mg_per_s,
                wear_cum=state.cum_wear_per_corner[corner],
                twp_pm10_rate=tick.twp_pm10_mg_per_s,
                regen_share=regen_share,
            )
        )

    # 4. AeroShutter MPC (only every other tick to keep CLI fast in --mock).
    aero_msg: AeroSnapshot | None = None
    if publish_tick:
        result = mpc.solve(
            shutter_angle_rad=state.shutter_angle_rad,
            thermal_proxy_K=state.thermal_proxy_K,
            speed_mps=speed_mps,
            yaw_rate_rps=yaw_rate_rps,
            ride_height_proxy=ride_height_proxy,
        )
        state.shutter_angle_rad = result.shutter_angle_rad
        state.thermal_proxy_K = result.thermal_proxy_K
        cd = predict_analytical(
            CdInput(
                speed_mps=speed_mps,
                yaw_rate_rps=yaw_rate_rps,
                ride_height_proxy=ride_height_proxy,
                shutter_angle_rad=state.shutter_angle_rad,
            )
        )
        # Open-shutter Cd at the same operating point (yaw + ride-height) so
        # the delta strictly isolates the shutter's contribution rather than
        # mixing in the yaw / ride-height penalties.
        cd_open_now = predict_analytical(
            CdInput(
                speed_mps=speed_mps,
                yaw_rate_rps=yaw_rate_rps,
                ride_height_proxy=ride_height_proxy,
                shutter_angle_rad=0.0,
            )
        )
        delta_cd = cd - cd_open_now  # negative = saving
        # ΔE (kWh/100km) = ½ρAv²·ΔCd · (1 km / 1000 m) · (100 km / 1 trip-km) / (3.6e6 J/kWh)
        # Simplifies to (½·ρ·A·v²·ΔCd) · (100 / 3.6e6) units kWh/100km.
        energy_delta = 0.5 * 1.225 * 2.22 * (speed_mps**2) * delta_cd * 100.0 / 3.6e6
        aero_msg = AeroSnapshot(
            cycle_t_s=t_s,
            shutter_angle=state.shutter_angle_rad,
            shutter_rate=result.shutter_rate_rps,
            cd_predicted=cd,
            cd_baseline=state.cd_baseline_open,
            mpc_solve_ms=result.solve_ms,
            mpc_status=result.status,
            thermal_proxy=state.thermal_proxy_K,
            energy_delta_kwh_per_100km=energy_delta,
        )

    # 5. WheelRange — RLS on full-vehicle traction (the regression target is
    # the whole-vehicle equation F = m·a + ½ρCdAv² + m·g·Crr). We run two
    # estimators side-by-side so the EKF can disaggregate axle-localised
    # asymmetries when they exist; for the W1 demo both receive the same
    # input. Idle samples (speed ≈ 0) carry no information about Crr and
    # would pull the estimate toward zero — gate the update on speed.
    total_traction = motor_torque_nm / state.wheel_radius_m
    if speed_mps > 0.5 and abs(motor_torque_nm) > 5.0:
        state.rls_front.update(
            f_traction_n=total_traction,
            a_mps2=accel_mps2,
            v_mps=speed_mps,
        )
        state.rls_rear.update(
            f_traction_n=total_traction,
            a_mps2=accel_mps2,
            v_mps=speed_mps,
        )
    front_crr = float(state.rls_front.theta[2])
    rear_crr = float(state.rls_rear.theta[2])

    # EKF runs at 1 Hz.
    range_msg: RangeSnapshot | None = None
    dt_since_last = t_s - state.last_ekf_t
    if dt_since_last >= 1.0 - 1e-6:
        ekf_state = state.ekf.step(
            dt_s=max(1.0, dt_since_last),
            power_draw_w=max(0.0, motor_torque_nm * speed_mps / state.wheel_radius_m),
            rls_axle_crr_front=front_crr,
            rls_axle_crr_rear=rear_crr,
            a_y_mps2=a_y,
        )
        state.last_ekf_t = t_s
        mean_crr = sum(ekf_state.crr.values()) / 4.0
        var_sum = sum(ekf_state.crr_var.values())
        # Pull a forward-looking specific-energy estimate from the loaded
        # drive cycle; fall back to a flat 0.16 kWh/km if no anticipator
        # has been attached (e.g. --mock mode).
        if state.cycle_anticipator is not None:
            anticipator_kwh_per_km = state.cycle_anticipator.estimate(
                current_t_s=t_s, mean_crr=mean_crr
            )
        else:
            anticipator_kwh_per_km = 0.16
        proj = project_range(
            soc=ekf_state.soc,
            battery_capacity_kwh=state.battery_capacity_kwh,
            mean_crr=mean_crr,
            crr_variance=var_sum / 16.0,  # average of variances ≈ Var(mean)
            cycle_anticipator_kwh_per_km=anticipator_kwh_per_km,
        )
        range_msg = RangeSnapshot(
            cycle_t_s=t_s,
            crr_FL=ekf_state.crr[Corner.FL],
            crr_FR=ekf_state.crr[Corner.FR],
            crr_RL=ekf_state.crr[Corner.RL],
            crr_RR=ekf_state.crr[Corner.RR],
            crr_var_FL=ekf_state.crr_var[Corner.FL],
            crr_var_FR=ekf_state.crr_var[Corner.FR],
            crr_var_RL=ekf_state.crr_var[Corner.RL],
            crr_var_RR=ekf_state.crr_var[Corner.RR],
            mass_correction_kg=ekf_state.mass_correction_kg,
            range_remaining_km=proj.range_remaining_km,
            range_band_low_km=proj.range_band_low_km,
            range_band_high_km=proj.range_band_high_km,
        )

    return {
        "tyres": tyre_msgs,
        "aero": aero_msg,
        "range": range_msg,
    }


# ---------------------------------------------------------------------------
# CLI driver
# ---------------------------------------------------------------------------
async def _run_pipeline(
    df,
    *,
    print_ticks: bool,
    cycle_anticipator: CycleAnticipator | None = None,
) -> dict:
    """Drive the full subsystem pipeline through a simbus over a DataFrame."""
    bus = SimBus()
    # The publisher loop's awaits on publish() don't drive the event loop
    # (publish has no internal awaits), so messages from a long cycle
    # accumulate in the bounded channel queues before the consumer first
    # runs. Size for 4 corners × longest cycle (WLTC = 1800 s) + headroom.
    chan_tyre = bus.channel("tyre", maxsize=8192)
    chan_aero = bus.channel("aero", maxsize=4096)
    chan_range = bus.channel("range", maxsize=4096)
    chan_heartbeat = bus.channel("heartbeat", maxsize=4096)

    # Subscribers — accumulate counts so the CLI can print a summary.
    counts = {"tyres": 0, "aero": 0, "range": 0, "heartbeat": 0}
    last_aero: AeroSnapshot | None = None
    last_range: RangeSnapshot | None = None

    # IMPORTANT: subscribe synchronously *before* spawning consumer tasks so
    # the channel knows about each subscriber by the time the publisher
    # loop starts. Otherwise the publisher (which never yields) would push
    # messages into channels that have zero subscribers and they'd be
    # silently dropped.
    sub_tyre = chan_tyre.subscribe(label="cli:tyre")
    sub_aero = chan_aero.subscribe(label="cli:aero")
    sub_range = chan_range.subscribe(label="cli:range")
    sub_heartbeat = chan_heartbeat.subscribe(label="cli:heartbeat")

    async def consume(sub, key: str) -> None:
        nonlocal last_aero, last_range
        async with sub:
            async for msg in sub:
                counts[key] += 1
                if key == "aero":
                    last_aero = msg
                elif key == "range":
                    last_range = msg

    consumers = [
        asyncio.create_task(consume(sub_tyre, "tyres")),
        asyncio.create_task(consume(sub_aero, "aero")),
        asyncio.create_task(consume(sub_range, "range")),
        asyncio.create_task(consume(sub_heartbeat, "heartbeat")),
    ]

    state = _PipelineState()
    state.cycle_anticipator = cycle_anticipator
    mpc = AeroShutterMPC(MpcConfig(horizon_steps=10, step_ms=100))

    ticks_per_aero = 2  # 5 Hz aero in --mock
    for i, row in df.iterrows():
        t_s = float(row["t_s"])
        msgs = _step(
            state,
            t_s=t_s,
            speed_mps=float(row["speed_mps"]),
            accel_mps2=float(row["accel_mps2"]),
            motor_torque_nm=float(row["motor_torque_nm"]),
            regen_power_w=float(row["regen_power_w"]),
            friction_brake_w=float(row["friction_brake_w"]),
            soc=float(row["soc"]),
            yaw_rate_rps=float(row["yaw_rate_rps"]),
            ride_height_proxy=float(row["ride_height_proxy"]),
            mpc=mpc,
            publish_tick=(i % ticks_per_aero == 0),
        )
        for tm in msgs["tyres"]:
            await chan_tyre.publish(tm)
        if msgs["aero"] is not None:
            await chan_aero.publish(msgs["aero"])
        if msgs["range"] is not None:
            await chan_range.publish(msgs["range"])
        if int(t_s) != int(t_s - 1) and t_s - math.floor(t_s) < 1e-6:
            await chan_heartbeat.publish(
                Heartbeat(
                    cycle_t_s=t_s,
                    git_sha="dev",
                    version=__version__,
                )
            )

        if print_ticks and i % 10 == 0:
            console.print(
                f"t={t_s:5.1f}s  v={row['speed_mps']:5.1f}m/s  "
                f"shutter={state.shutter_angle_rad:.3f}rad  "
                f"front_crr={state.rls_front.theta[2]:.4f}"
            )

    # Drain — give consumers one event-loop tick to absorb final messages.
    await asyncio.sleep(0.05)
    await bus.shutdown()
    for c in consumers:
        try:
            await asyncio.wait_for(c, timeout=0.5)
        except (asyncio.TimeoutError, asyncio.CancelledError):
            c.cancel()

    return {
        "counts": counts,
        "last_aero": last_aero,
        "last_range": last_range,
        "cum_wear": state.cum_wear_per_corner,
        "rls_front_theta": state.rls_front.theta,
        "rls_rear_theta": state.rls_rear.theta,
    }


@app.command()
def main(
    cycle: str = typer.Option("wltc", "--cycle", help="Drive cycle slug."),
    vehicle: str = typer.Option(
        "2020_tesla_model_3",
        "--vehicle",
        help="Vehicle slug (must be in FASTSim DB or under axiom_w/vehicle/data/).",
    ),
    mock: bool = typer.Option(
        False,
        "--mock",
        help="Skip FASTSim and use the deterministic mock generator.",
    ),
    duration_s: int = typer.Option(
        90,
        "--duration-s",
        help="(Mock mode only) how many seconds to synthesise.",
        min=1,
        max=3600,
    ),
    print_ticks: bool = typer.Option(
        False,
        "--print-ticks",
        help="Print one diagnostic line every 10 s.",
    ),
    emit_figures: bool = typer.Option(
        False,
        "--emit-figures",
        help="W4+: regenerate result figures into --out.",
    ),
    out: Path = typer.Option(
        Path("results/figures"),
        "--out",
        help="Output directory for --emit-figures.",
    ),
) -> None:
    """Run a single demo run end-to-end through the simbus pipeline."""
    console.rule(f"[bold]AXIOM-W[/bold] {__version__}")
    console.print(f"cycle: [cyan]{cycle}[/cyan]")
    console.print(f"vehicle: [cyan]{vehicle}[/cyan]")
    console.print(f"mode: [yellow]{'mock' if mock else 'fastsim'}[/yellow]")
    console.print(f"duration: [cyan]{duration_s} s[/cyan]")

    veh = VehicleSpec(name=vehicle)
    cyc = CycleSpec(name=cycle)

    if mock:
        df = mock_cycle(veh, cyc, duration_s=duration_s)
    else:
        try:
            df = run_cycle(veh, cyc)
        except (NotImplementedError, FileNotFoundError, KeyError) as e:
            console.print(f"[red]live FASTSim path failed:[/red] {e}")
            console.print("Re-run with [bold]--mock[/bold] to use the deterministic mock generator.")
            sys.exit(2)

    # Build a cycle anticipator from the loaded cycle (None for --mock).
    anticipator: CycleAnticipator | None = None
    if not mock:
        try:
            dc = load_cycle(cycle)
            anticipator = CycleAnticipator(cycle=dc)
        except FileNotFoundError:
            anticipator = None

    # Drive the pipeline.
    result = asyncio.run(
        _run_pipeline(df, print_ticks=print_ticks, cycle_anticipator=anticipator)
    )

    # Print summary.
    console.rule("Pipeline summary")
    counts = result["counts"]
    table = Table(show_lines=False)
    table.add_column("subsystem", style="cyan")
    table.add_column("messages", justify="right")
    table.add_row("tyres (4×ticks)", str(counts["tyres"]))
    table.add_row("aero (5 Hz)", str(counts["aero"]))
    table.add_row("range (1 Hz)", str(counts["range"]))
    table.add_row("heartbeat (1 Hz)", str(counts["heartbeat"]))
    console.print(table)

    console.rule("RegenWear cumulative wear")
    cum = result["cum_wear"]
    console.print(
        "  ".join(f"{c.value}: {cum[c]:7.2f} mg" for c in (Corner.FL, Corner.FR, Corner.RL, Corner.RR))
    )

    console.rule("WheelRange (RLS theta)")
    front = result["rls_front_theta"]
    rear = result["rls_rear_theta"]
    console.print(
        f"  front: mass={front[0]:7.1f} kg, Cd={front[1]:.4f}, Crr={front[2]:.5f}"
    )
    console.print(
        f"  rear:  mass={rear[0]:7.1f} kg, Cd={rear[1]:.4f}, Crr={rear[2]:.5f}"
    )

    last_aero = result["last_aero"]
    last_range = result["last_range"]
    if last_aero is not None:
        console.rule("Last AeroSnapshot")
        console.print(
            f"  shutter_angle:     {last_aero.shutter_angle:.3f} rad   "
            f"({math.degrees(last_aero.shutter_angle):.1f}°)"
        )
        console.print(f"  cd_predicted:      {last_aero.cd_predicted:.4f}")
        console.print(f"  mpc_solve_ms:      {last_aero.mpc_solve_ms:.1f} ms")
        console.print(f"  energy delta:      {last_aero.energy_delta_kwh_per_100km:+.3f} kWh/100km")
        console.print(f"  status:            {last_aero.mpc_status.value}")
    if last_range is not None:
        console.rule("Last RangeSnapshot")
        console.print(
            f"  range:             {last_range.range_remaining_km:.1f} km "
            f"(band: {last_range.range_band_low_km:.1f}-{last_range.range_band_high_km:.1f})"
        )
        console.print(
            f"  per-tyre Crr:      "
            f"FL={last_range.crr_FL:.4f}  FR={last_range.crr_FR:.4f}  "
            f"RL={last_range.crr_RL:.4f}  RR={last_range.crr_RR:.4f}"
        )
        console.print(f"  mass correction:   {last_range.mass_correction_kg:+.2f} kg")

    if emit_figures:
        console.print(
            f"[yellow]--emit-figures lands in W4. Stubbed; no figures written to {out}.[/yellow]"
        )


if __name__ == "__main__":
    app()
