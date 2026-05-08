"""Cd surrogate for the active aerodynamic wheel cover.

Two complementary entry points are exposed:

1. :func:`predict_analytical` — a closed-form, dependency-free surrogate
   derived directly from active-grille-shutter (AGS) literature. Available
   from W1; used as the W3 model's *baseline* and as the demo fallback when
   the trained XGBoost model has not been built or is not loadable.

2. :func:`predict` — loads the trained XGBoost surrogate
   (``ml/models/cd_xgb.json``) and returns a Cd value. Implemented in
   W3-A3.2 once the dataset and model are produced; until then it falls
   back to :func:`predict_analytical` and emits a warning.

Analytical form (W1; Pacejka-style closed form):

    Cd(θ, v, yaw) = Cd_baseline(yaw)
                    − ΔCd_max · (1 − f_leak) · sin²(θ) · g(v)

with:
- Cd_baseline(yaw) ≈ Cd0  +  yaw penalty  +  ride-height penalty
- ΔCd_max ≈ 0.008 (active-grille-shutter literature; Kuthada et al. SAE 2019)
- f_leak ≈ 0.10 (FKFS Stuttgart Part 2)
- θ: shutter angle in radians; **0 = open, π/2 = closed**, so sin²(θ) goes
  from 0 (no reduction) at fully-open to 1 (max reduction) at fully-closed
- g(v): a sigmoid that turns the shutter on at high speed where the drag
  payoff is largest

This is the source-of-truth for **claim 2(a)** in ``docs/IP_NOTES.md``.

Honesty notice: the surrogate is calibrated against published analytical
theory, not against real CFD or wind-tunnel data on a wheel-cover prototype.
This is repeated, verbatim, on the deck's "What we don't claim" slide.
"""

from __future__ import annotations

import math
import warnings
from dataclasses import dataclass
from pathlib import Path

import numpy as np


# ---------------------------------------------------------------------------
# Inputs / outputs
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class CdInput:
    """Inputs to the Cd surrogate."""

    speed_mps: float
    yaw_rate_rps: float
    ride_height_proxy: float  # 0..1
    shutter_angle_rad: float  # 0 = open, π/2 = closed


@dataclass(frozen=True, slots=True)
class CdSurrogateConfig:
    """Configuration for the analytical surrogate."""

    cd_baseline_open: float = 0.232
    """Open-shutter baseline Cd at yaw = 0."""

    delta_cd_max: float = 0.008
    """Maximum drag-coefficient reduction full-open → full-closed."""

    f_leak: float = 0.10
    """Leakage fraction; reduces the achievable ΔCd."""

    yaw_penalty: float = 0.04
    """Cd uplift per (rad/s) of |yaw_rate|; scaled by speed sigmoid below."""

    speed_sigmoid_v0_mps: float = 12.0
    """Speed at which the sigmoid is at 0.5 — below this, shutter has no
    significant effect (boundary-layer regime change)."""

    speed_sigmoid_k: float = 0.4
    """Steepness of the sigmoid in 1/(m/s)."""

    ride_height_penalty: float = 0.005
    """Cd uplift when the ride height proxy goes from 1 (high) to 0 (low)."""


DEFAULT_CONFIG = CdSurrogateConfig()


# ---------------------------------------------------------------------------
# Analytical surrogate (closed form)
# ---------------------------------------------------------------------------
def _speed_sigmoid(v: float, cfg: CdSurrogateConfig) -> float:
    return 1.0 / (1.0 + math.exp(-cfg.speed_sigmoid_k * (v - cfg.speed_sigmoid_v0_mps)))


def predict_analytical(x: CdInput, cfg: CdSurrogateConfig | None = None) -> float:
    """Closed-form Cd surrogate; dependency-free.

    Args:
        x: input features.
        cfg: configuration; ``None`` uses the default.

    Returns:
        Cd as a float (typical 0.20–0.28).
    """
    c = cfg or DEFAULT_CONFIG

    # Yaw lift: |yaw_rate| pushes Cd up; we soft-saturate so far-out yaw
    # rates don't make the model explode.
    yaw_term = c.yaw_penalty * math.tanh(2.0 * abs(x.yaw_rate_rps))

    # Ride-height penalty: lower ride height (proxy → 0) increases Cd
    # because of underbody flow disturbance.
    rh_term = c.ride_height_penalty * (1.0 - max(0.0, min(1.0, x.ride_height_proxy)))

    # Closed-shutter reduction. sin²(θ) → 0 at θ=0 (open), 1 at θ=π/2 (closed).
    g_v = _speed_sigmoid(x.speed_mps, c)
    angle = max(0.0, min(math.pi / 2, x.shutter_angle_rad))
    delta = c.delta_cd_max * (1.0 - c.f_leak) * (math.sin(angle) ** 2) * g_v

    cd = (c.cd_baseline_open + yaw_term + rh_term) - delta
    # Floor at a physical minimum.
    return float(max(0.18, cd))


def predict_analytical_batch(
    speeds: np.ndarray,
    yaw_rates: np.ndarray,
    ride_heights: np.ndarray,
    shutter_angles: np.ndarray,
    cfg: CdSurrogateConfig | None = None,
) -> np.ndarray:
    """Vectorised analytical surrogate over equal-length arrays."""
    if not (
        speeds.shape == yaw_rates.shape == ride_heights.shape == shutter_angles.shape
    ):
        raise ValueError("All input arrays must share the same shape.")
    c = cfg or DEFAULT_CONFIG

    yaw_term = c.yaw_penalty * np.tanh(2.0 * np.abs(yaw_rates))
    rh_term = c.ride_height_penalty * (1.0 - np.clip(ride_heights, 0.0, 1.0))
    g_v = 1.0 / (1.0 + np.exp(-c.speed_sigmoid_k * (speeds - c.speed_sigmoid_v0_mps)))
    angle = np.clip(shutter_angles, 0.0, math.pi / 2)
    delta = c.delta_cd_max * (1.0 - c.f_leak) * (np.sin(angle) ** 2) * g_v

    cd = (c.cd_baseline_open + yaw_term + rh_term) - delta
    return np.maximum(cd, 0.18)


# ---------------------------------------------------------------------------
# Trained-model entry point (XGBoost, lands W3-A3.2)
# ---------------------------------------------------------------------------
def predict(model_path: Path, x: CdInput) -> float:
    """Return predicted Cd from the trained XGBoost model.

    Falls back to :func:`predict_analytical` (with a warning) if the model
    file is not present yet or cannot be loaded — useful both during W1/W2
    when the model has not been trained and during the W7 dry-run failure-
    mode rehearsal where we kill the model file to test graceful degradation.
    """
    if not model_path.exists():
        warnings.warn(
            f"Cd model not found at {model_path}; falling back to analytical surrogate. "
            "This is expected pre-W3.",
            stacklevel=2,
        )
        return predict_analytical(x)

    try:
        import xgboost as xgb  # type: ignore[import-not-found]
    except ImportError:
        warnings.warn(
            "xgboost not installed; falling back to analytical surrogate.",
            stacklevel=2,
        )
        return predict_analytical(x)

    booster = xgb.Booster()
    booster.load_model(str(model_path))
    feats = np.array([[x.speed_mps, x.yaw_rate_rps, x.ride_height_proxy, x.shutter_angle_rad]])
    dmat = xgb.DMatrix(feats)
    cd = float(booster.predict(dmat)[0])
    return cd


def predict_batch(model_path: Path, xs: list[CdInput]) -> list[float]:
    """Vectorised batch prediction.

    Used by the MPC during state-space sweeps. Falls back to the analytical
    surrogate if the model file is missing.
    """
    if not model_path.exists():
        speeds = np.array([x.speed_mps for x in xs])
        yaws = np.array([x.yaw_rate_rps for x in xs])
        rhs = np.array([x.ride_height_proxy for x in xs])
        angs = np.array([x.shutter_angle_rad for x in xs])
        return list(predict_analytical_batch(speeds, yaws, rhs, angs))

    try:
        import xgboost as xgb  # type: ignore[import-not-found]
    except ImportError:
        return [predict_analytical(x) for x in xs]

    booster = xgb.Booster()
    booster.load_model(str(model_path))
    feats = np.array(
        [[x.speed_mps, x.yaw_rate_rps, x.ride_height_proxy, x.shutter_angle_rad] for x in xs]
    )
    dmat = xgb.DMatrix(feats)
    return [float(v) for v in booster.predict(dmat)]
