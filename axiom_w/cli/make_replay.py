"""``axiom-w-replay`` — write a deterministic JSONL replay of a full pipeline run.

The replay JSONL is the **R7 mitigation** for the ``docs/RISKS.md`` Wi-Fi-fail
risk: when the pitch venue's network drops, the React frontend falls back to
``?replay=1`` and reads from this file via a Vercel Edge Function. The
deterministic reproduction of the same drive-cycle scenario means a
recovered demo looks identical to a live one — no faked screenshots.

Output schema: one JSON object per line, with a ``kind`` discriminator that
matches :data:`axiom_w.telemetry.schema.message_kind`. Each record carries
its own UTC timestamp + ``cycle_t_s`` so a replay player can pace it back
out at wall-clock-equivalent rates.

Patent-hygiene note: this is the **only** module where ``np.random`` /
``Math.random`` are allowed outside test code — and even here, only for
the deterministic seed. ``make ip-pass`` (W6) enforces the rule.
"""

from __future__ import annotations

import json
from pathlib import Path

import typer
from rich.console import Console

from axiom_w import __version__
from axiom_w.aeroshutter.mpc import AeroShutterMPC, MpcConfig
from axiom_w.cli.run_demo import _PipelineState, _step
from axiom_w.telemetry.schema import (
    AeroSnapshot,
    Heartbeat,
    RangeSnapshot,
    SubsystemHealth,
    SubsystemStatuses,
    TyreSnapshot,
    message_kind,
)
from axiom_w.vehicle.fastsim_runner import (
    CycleSpec,
    VehicleSpec,
    mock_cycle,
    run_cycle,
)

app = typer.Typer(
    no_args_is_help=False,
    add_completion=False,
    help="Write a deterministic replay JSONL.",
)
console = Console()


@app.command()
def main(
    cycle: str = typer.Option("wltc", "--cycle", help="Drive cycle slug."),
    vehicle: str = typer.Option(
        "2020_tesla_model_3",
        "--vehicle",
        help="Vehicle slug.",
    ),
    duration_s: int = typer.Option(
        90,
        "--duration-s",
        help="Seconds of cycle to record (truncates the loaded cycle).",
        min=1,
        max=3600,
    ),
    out: Path = typer.Option(
        Path("results/replay/wltc_90s.jsonl"),
        "--out",
        help="Output JSONL path.",
    ),
    use_mock: bool = typer.Option(
        False,
        "--mock",
        help="Use the deterministic mock_cycle generator instead of a real CSV.",
    ),
) -> None:
    """Generate a deterministic replay JSONL of one pipeline run."""
    console.rule(f"[bold]AXIOM-W replay[/bold] {__version__}")
    console.print(f"cycle:    [cyan]{cycle}[/cyan]")
    console.print(f"vehicle:  [cyan]{vehicle}[/cyan]")
    console.print(f"duration: [cyan]{duration_s} s[/cyan]")
    console.print(f"out:      [cyan]{out}[/cyan]")

    veh = VehicleSpec(name=vehicle)
    cyc = CycleSpec(name=cycle)

    if use_mock:
        df = mock_cycle(veh, cyc, duration_s=duration_s)
    else:
        df = run_cycle(veh, cyc).iloc[:duration_s].reset_index(drop=True)

    out.parent.mkdir(parents=True, exist_ok=True)

    state = _PipelineState()
    mpc = AeroShutterMPC(MpcConfig(horizon_steps=10, step_ms=100))

    n_lines = 0
    with out.open("w") as fh:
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
                publish_tick=(i % 2 == 0),
            )
            for tm in msgs["tyres"]:
                _emit(fh, tm)
                n_lines += 1
            if msgs["aero"] is not None:
                _emit(fh, msgs["aero"])
                n_lines += 1
            if msgs["range"] is not None:
                _emit(fh, msgs["range"])
                n_lines += 1
            # Heartbeat once per second.
            _emit(
                fh,
                Heartbeat(
                    cycle_t_s=t_s,
                    git_sha="dev",
                    version=__version__,
                    subsystem_status=SubsystemStatuses(
                        regenwear=SubsystemHealth.OK,
                        aeroshutter=SubsystemHealth.OK,
                        wheelrange=SubsystemHealth.OK,
                    ),
                    replay_mode=True,
                ),
            )
            n_lines += 1

    console.print(f"\n[green]wrote {n_lines} lines to {out}[/green]")


def _emit(
    fh,
    msg: TyreSnapshot | AeroSnapshot | RangeSnapshot | Heartbeat,
) -> None:
    """Serialise one message as a single JSONL line."""
    record = {"kind": message_kind(msg), "payload": json.loads(msg.model_dump_json())}
    fh.write(json.dumps(record, separators=(",", ":")))
    fh.write("\n")


if __name__ == "__main__":
    app()
