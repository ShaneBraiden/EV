"""``axiom-w local`` -- one command, fully-local AXIOM-W demo.

What it does
------------
1. **Generate** the deterministic 90 s replay JSONL if missing
   (`results/replay/wltc_90s.jsonl`).
2. **Start** the FastAPI backend on port 8000 (background subprocess).
3. **Optionally start** the Streamlit dashboard on port 8501 (background).
4. **Wait** for both to be healthy, print URLs + `curl` examples, then
   block on Ctrl+C.

No external services required. No Supabase. No Vercel. No Docker.

Usage::

    axiom-w-local                    # FastAPI + Streamlit
    axiom-w-local --no-streamlit     # FastAPI only
    axiom-w-local --port 8000        # custom backend port
    axiom-w-local --regenerate-replay  # force a fresh replay JSONL
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from contextlib import suppress
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from axiom_w import __version__

console = Console()
app = typer.Typer(no_args_is_help=False, add_completion=False)


REPLAY_PATH_DEFAULT = Path("results/replay/wltc_90s.jsonl")


def _generate_replay(replay_path: Path, *, cycle: str, vehicle: str, duration_s: int) -> None:
    """Run make_replay if the JSONL is missing or stale."""
    if replay_path.exists() and replay_path.stat().st_size > 0:
        console.print(f"[green][ok][/green] replay JSONL: [cyan]{replay_path}[/cyan]")
        return
    console.print(f"[yellow]...[/yellow] generating replay JSONL -> {replay_path}")
    cmd = [
        sys.executable,
        "-m",
        "axiom_w.cli.make_replay",
        "--cycle",
        cycle,
        "--vehicle",
        vehicle,
        "--duration-s",
        str(duration_s),
        "--out",
        str(replay_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        console.print(f"[red][fail][/red] make_replay failed:\n{res.stderr}")
        raise typer.Exit(1)
    console.print(f"[green][ok][/green] replay JSONL written ({replay_path.stat().st_size} bytes)")


def _wait_http(url: str, *, timeout_s: float = 15.0, label: str = "service") -> bool:
    """Poll ``url`` until it returns 200 OR timeout."""
    deadline = time.monotonic() + timeout_s
    last_err: str | None = None
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as r:
                if 200 <= r.status < 300:
                    return True
        except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
            last_err = str(e)
        time.sleep(0.3)
    console.print(f"[red][fail][/red] {label} not ready at {url} after {timeout_s:.0f}s ({last_err})")
    return False


def _start_backend(port: int, replay_path: Path) -> subprocess.Popen[bytes]:
    env = os.environ.copy()
    env["AXIOM_W_REPLAY_PATH"] = str(replay_path.resolve())
    env["BACKEND_PORT"] = str(port)
    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "backend.app.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "--log-level",
        "warning",
    ]
    return subprocess.Popen(cmd, env=env)


def _start_streamlit(port: int, replay_path: Path) -> subprocess.Popen[bytes]:
    env = os.environ.copy()
    env["AXIOM_W_REPLAY_PATH"] = str(replay_path.resolve())
    cmd = [
        sys.executable,
        "-m",
        "streamlit",
        "run",
        "axiom_w/dashboard/app.py",
        "--server.headless",
        "true",
        "--server.port",
        str(port),
        "--server.address",
        "127.0.0.1",
        "--browser.gatherUsageStats",
        "false",
        "--logger.level",
        "error",
    ]
    return subprocess.Popen(cmd, env=env)


@app.command()
def main(
    cycle: str = typer.Option("wltc", "--cycle"),
    vehicle: str = typer.Option("2020_tesla_model_3", "--vehicle"),
    duration_s: int = typer.Option(90, "--duration-s", min=10, max=3600),
    backend_port: int = typer.Option(8000, "--port"),
    streamlit_port: int = typer.Option(8501, "--streamlit-port"),
    replay_path: Path = typer.Option(REPLAY_PATH_DEFAULT, "--replay-path"),
    no_streamlit: bool = typer.Option(False, "--no-streamlit"),
    regenerate_replay: bool = typer.Option(
        False, "--regenerate-replay", help="Force regenerate the replay JSONL."
    ),
) -> None:
    """Start the fully-local AXIOM-W demo: replay + FastAPI + Streamlit."""
    console.rule(f"[bold]AXIOM-W[/bold] | local demo | {__version__}")

    if regenerate_replay and replay_path.exists():
        replay_path.unlink()
    _generate_replay(
        replay_path, cycle=cycle, vehicle=vehicle, duration_s=duration_s
    )

    procs: list[tuple[str, subprocess.Popen[bytes]]] = []
    try:
        # Backend.
        console.print(f"[yellow]...[/yellow] starting FastAPI on :{backend_port}")
        backend = _start_backend(backend_port, replay_path)
        procs.append(("backend", backend))
        if not _wait_http(
            f"http://127.0.0.1:{backend_port}/healthz",
            timeout_s=15.0,
            label="FastAPI",
        ):
            raise typer.Exit(1)
        console.print(f"[green][ok][/green] FastAPI ready: http://127.0.0.1:{backend_port}")

        # Streamlit (optional).
        streamlit_url: str | None = None
        if not no_streamlit:
            console.print(f"[yellow]...[/yellow] starting Streamlit on :{streamlit_port}")
            streamlit = _start_streamlit(streamlit_port, replay_path)
            procs.append(("streamlit", streamlit))
            if not _wait_http(
                f"http://127.0.0.1:{streamlit_port}",
                timeout_s=20.0,
                label="Streamlit",
            ):
                console.print("[yellow]continuing without dashboard[/yellow]")
            else:
                streamlit_url = f"http://127.0.0.1:{streamlit_port}"
                console.print(f"[green][ok][/green] Streamlit ready: {streamlit_url}")

        # Print the cheat sheet.
        cheat = Table.grid(padding=(0, 1))
        cheat.add_row("[bold]Backend[/bold]", f"http://127.0.0.1:{backend_port}")
        cheat.add_row("    /healthz", f"curl http://127.0.0.1:{backend_port}/healthz")
        cheat.add_row(
            "    Overview KPIs",
            f"curl http://127.0.0.1:{backend_port}/overview/latest",
        )
        cheat.add_row(
            "    Tyre history",
            f"curl 'http://127.0.0.1:{backend_port}/tyres/history?limit=8'",
        )
        cheat.add_row(
            "    Replay (per kind)",
            f"curl 'http://127.0.0.1:{backend_port}/api/replay/aero?limit=4'",
        )
        if streamlit_url:
            cheat.add_row("[bold]Dashboard[/bold]", streamlit_url)
        cheat.add_row(
            "[bold]React webapp[/bold]",
            "cd frontend && pnpm install && pnpm dev   # connects to local FastAPI",
        )
        console.print(Panel(cheat, title="ready", title_align="left"))

        console.print(
            "[dim]press Ctrl+C to stop everything[/dim]",
        )

        # Block until interrupted; surface any subprocess crashes.
        while True:
            time.sleep(0.5)
            for name, p in procs:
                if p.poll() is not None:
                    console.print(
                        f"[red][fail][/red] subprocess [bold]{name}[/bold] exited unexpectedly "
                        f"(code {p.returncode})"
                    )
                    raise typer.Exit(2)
    except KeyboardInterrupt:
        console.print("\n[yellow]...[/yellow] shutting down")
    finally:
        for name, p in reversed(procs):
            with suppress(ProcessLookupError, OSError):
                if p.poll() is None:
                    if hasattr(signal, "CTRL_BREAK_EVENT"):  # Windows
                        try:
                            p.send_signal(signal.CTRL_BREAK_EVENT)
                        except (OSError, ValueError):
                            p.terminate()
                    else:
                        p.terminate()
            try:
                p.wait(timeout=4.0)
            except subprocess.TimeoutExpired:
                with suppress(ProcessLookupError, OSError):
                    p.kill()
            console.print(f"[green][ok][/green] stopped [bold]{name}[/bold]")


if __name__ == "__main__":
    app()
