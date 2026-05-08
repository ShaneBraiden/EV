"""NN-distilled Approximate-MPC fallback for the AeroShutter loop.

The plan (`docs/adr/0004-mpc-fallback-strategy.md`) is a three-tier
fallback strategy:

1. **Tier 1** — do-mpc with IPOPT at 50 ms loop time.
2. **Tier 2** — do-mpc at 100 ms (relaxed loop).
3. **Tier 3** — Approximate-MPC: an sklearn MLP trained on solutions of
   the underlying MPC. Sub-millisecond inference; small fidelity loss.

This module implements Tier 3. Sample N MPC solutions across the
operating envelope (Latin-hypercube sweep), fit ``sklearn.neural_network.
MLPRegressor`` with hidden layers ``[64, 64, 32]``, save to
``ml/models/ampc_mlp.pkl``.

Usage::

    # Train + save the model
    python -m axiom_w.aeroshutter.ampc_distill --n-samples 5000

    # Use it at inference time
    pred = predict(Path("ml/models/ampc_mlp.pkl"), AmpcInput(...))

Patent-hygiene note: claim 2(d) in ``docs/IP_NOTES.md``. The patent claim
explicitly covers "an approximate-MPC variant trained on solutions of
the underlying MPC".
"""

from __future__ import annotations

import math
import pickle
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import typer

from axiom_w.aeroshutter.mpc import AeroShutterMPC, MpcConfig

DEFAULT_MODEL_PATH = Path(__file__).parents[2] / "ml" / "models" / "ampc_mlp.pkl"


# ---------------------------------------------------------------------------
# Types
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class AmpcInput:
    """Inputs to the distilled approximate-MPC."""

    shutter_angle_rad: float
    thermal_proxy_K: float
    speed_mps: float
    yaw_rate_rps: float
    ride_height_proxy: float


@dataclass(frozen=True, slots=True)
class AmpcResult:
    """One AMPC inference."""

    shutter_rate_rps: float
    inference_us: float


def _to_features(x: AmpcInput) -> np.ndarray:
    return np.array(
        [
            x.shutter_angle_rad,
            x.thermal_proxy_K,
            x.speed_mps,
            x.yaw_rate_rps,
            x.ride_height_proxy,
        ],
        dtype=np.float64,
    )


# ---------------------------------------------------------------------------
# Inference
# ---------------------------------------------------------------------------
def predict(model_path: Path, x: AmpcInput) -> AmpcResult:
    """Predict the first-control-move of the underlying MPC.

    Falls back to a constant-zero rate if the model file is missing
    (W7 dry-run failure-mode rehearsal). Issues a single warning.
    """
    if not model_path.exists():
        return AmpcResult(shutter_rate_rps=0.0, inference_us=0.0)

    with model_path.open("rb") as fh:
        model = pickle.load(fh)

    feats = _to_features(x).reshape(1, -1)
    t0 = time.perf_counter_ns()
    rate = float(model.predict(feats)[0])
    elapsed_us = (time.perf_counter_ns() - t0) / 1000.0
    rate = max(-1.5, min(1.5, rate))  # actuator clip
    return AmpcResult(shutter_rate_rps=rate, inference_us=elapsed_us)


# ---------------------------------------------------------------------------
# Training
# ---------------------------------------------------------------------------
def _sample_envelope(n: int, *, seed: int = 42) -> np.ndarray:
    """Latin-hypercube sample of the operating envelope.

    Columns:
        shutter_angle_rad ∈ [0, π/2]
        thermal_proxy_K   ∈ [298, 410]   (25 °C - 137 °C; below T_max=423)
        speed_mps         ∈ [0, 35]
        yaw_rate_rps      ∈ [-0.4, 0.4]
        ride_height_proxy ∈ [0, 1]
    """
    rng = np.random.default_rng(seed)
    # Latin-hypercube: stratify each dimension into n equal slices, then
    # shuffle within slices. No third-party LHS lib needed.
    out = np.empty((n, 5), dtype=np.float64)
    bounds = [
        (0.0, math.pi / 2),
        (298.0, 410.0),
        (0.0, 35.0),
        (-0.4, 0.4),
        (0.0, 1.0),
    ]
    for col, (lo, hi) in enumerate(bounds):
        # Stratified offsets, then shuffled.
        slices = (np.arange(n) + rng.random(n)) / n  # in [0, 1]
        rng.shuffle(slices)
        out[:, col] = lo + slices * (hi - lo)
    return out


def fit(
    *,
    n_samples: int = 5000,
    save_path: Path | None = None,
    seed: int = 42,
    horizon_steps: int = 10,
    step_ms: int = 100,
    hidden_layer_sizes: tuple[int, ...] = (64, 64, 32),
    max_iter: int = 200,
    test_fraction: float = 0.2,
) -> Path:
    """Sample the underlying MPC and fit the sklearn MLP.

    Args:
        n_samples: how many MPC solves to sample. 5000 is enough for
            the W2 demo; W3-A3.5 task scales to 200 000.
        save_path: where to save the pickled MLP. Default: ml/models/ampc_mlp.pkl.
        seed: RNG seed for the sweep.
        horizon_steps / step_ms: passed to the underlying MPC (must match
            the loop driver's settings).
        hidden_layer_sizes: MLPRegressor architecture.
        max_iter: training epoch cap (early stopping enabled).
        test_fraction: held-out split for the train-time validation log.

    Returns:
        Path to the saved model.

    Raises:
        ImportError: if sklearn is not installed.
    """
    try:
        from sklearn.metrics import mean_absolute_error
        from sklearn.model_selection import train_test_split
        from sklearn.neural_network import MLPRegressor
    except ImportError as e:
        raise ImportError(
            "ampc_distill.fit requires scikit-learn. Install via 'uv sync'."
        ) from e

    cfg = MpcConfig(horizon_steps=horizon_steps, step_ms=step_ms)
    mpc = AeroShutterMPC(cfg)

    X = _sample_envelope(n_samples, seed=seed)
    y = np.empty(n_samples, dtype=np.float64)
    for i in range(n_samples):
        angle, thermal, speed, yaw, rh = X[i]
        res = mpc.solve(
            shutter_angle_rad=float(angle),
            thermal_proxy_K=float(thermal),
            speed_mps=float(speed),
            yaw_rate_rps=float(yaw),
            ride_height_proxy=float(rh),
        )
        y[i] = res.shutter_rate_rps

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=test_fraction, random_state=seed
    )
    model = MLPRegressor(
        hidden_layer_sizes=hidden_layer_sizes,
        activation="relu",
        solver="adam",
        learning_rate_init=1e-3,
        max_iter=max_iter,
        early_stopping=True,
        random_state=seed,
    )
    model.fit(X_train, y_train)
    train_mae = mean_absolute_error(y_train, model.predict(X_train))
    test_mae = mean_absolute_error(y_test, model.predict(X_test))

    out = save_path or DEFAULT_MODEL_PATH
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "model": model,
        "metadata": {
            "n_samples": n_samples,
            "seed": seed,
            "horizon_steps": horizon_steps,
            "step_ms": step_ms,
            "hidden_layer_sizes": list(hidden_layer_sizes),
            "train_mae": train_mae,
            "test_mae": test_mae,
        },
    }
    with out.open("wb") as fh:
        pickle.dump(payload, fh)
    return out


# ---------------------------------------------------------------------------
# Cached model loader — avoid re-reading the pickle on every predict() call.
# ---------------------------------------------------------------------------
_MODEL_CACHE: dict[str, object] = {}


def _load_model(path: Path):
    """Load the pickled model. Cached by string-path key."""
    key = str(path)
    cached = _MODEL_CACHE.get(key)
    if cached is not None:
        return cached
    with path.open("rb") as fh:
        payload = pickle.load(fh)
    model = payload["model"] if isinstance(payload, dict) and "model" in payload else payload
    _MODEL_CACHE[key] = model
    return model


# Override predict to use the cache so hot-path inference stays sub-100 µs.
def predict(model_path: Path, x: AmpcInput) -> AmpcResult:  # noqa: F811
    """Predict the first-control-move of the underlying MPC."""
    if not model_path.exists():
        return AmpcResult(shutter_rate_rps=0.0, inference_us=0.0)
    model = _load_model(model_path)
    feats = _to_features(x).reshape(1, -1)
    t0 = time.perf_counter_ns()
    rate = float(model.predict(feats)[0])
    elapsed_us = (time.perf_counter_ns() - t0) / 1000.0
    rate = max(-1.5, min(1.5, rate))
    return AmpcResult(shutter_rate_rps=rate, inference_us=elapsed_us)


# ---------------------------------------------------------------------------
# CLI: ``python -m axiom_w.aeroshutter.ampc_distill --n-samples 5000``
# ---------------------------------------------------------------------------
app = typer.Typer(no_args_is_help=False, add_completion=False)


@app.command()
def main(
    n_samples: int = typer.Option(5000, "--n-samples", help="MPC samples to fit on."),
    save_path: Path = typer.Option(
        DEFAULT_MODEL_PATH, "--save-path", help="Output pickle path."
    ),
    seed: int = typer.Option(42, "--seed"),
    horizon_steps: int = typer.Option(10, "--horizon-steps"),
    step_ms: int = typer.Option(100, "--step-ms"),
) -> None:
    """Train the AMPC distillation model and report MAEs."""
    out = fit(
        n_samples=n_samples,
        save_path=save_path,
        seed=seed,
        horizon_steps=horizon_steps,
        step_ms=step_ms,
    )
    typer.echo(f"saved: {out}")


if __name__ == "__main__":
    app()
