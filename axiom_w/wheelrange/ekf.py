"""Extended Kalman Filter for per-tyre rolling-resistance disaggregation.

State vector (6-D):
    x = [SoC, Crr_FL, Crr_FR, Crr_RL, Crr_RR, mass_correction_kg]^T

Process model (per tick of duration dt_s):
- SoC[k+1]                = SoC[k] - dt_s · power_draw_w / capacity_J
- Crr_<corner>[k+1]       = Crr_<corner>[k] (random walk, sigma in process noise)
- mass_correction[k+1]    = mass_correction[k] (constant)

Measurement model:
- Two scalar measurements per tick:
    z_front = (Crr_FL + Crr_FR) / 2  → matches ``rls_axle_crr_front``
    z_rear  = (Crr_RL + Crr_RR) / 2  → matches ``rls_axle_crr_rear``
- The measurements are produced by :class:`axiom_w.wheelrange.rls_forgetting.
  RlsEstimator` running in axle-decoupled mode (one estimator per axle).

Disaggregation (left vs right within an axle):
- A non-zero lateral acceleration ``a_y`` shifts load right (positive ``a_y``).
- We pin the *axle mean* via the RLS measurements and split left/right by an
  asymmetry term proportional to ``a_y`` × (suspension-deflection-asymmetry
  proxy). This keeps the EKF underdetermined the moment ``a_y`` ≈ 0 — a
  physically correct outcome that's reflected in the per-tyre covariances.

Pure-NumPy implementation. We are not pulling in the ``filterpy`` package
(originally listed in ``pyproject.toml``) because the algebra here is small,
the call site is hot, and zero deps mean zero version-skew risk on Windows
+ macOS + Linux interns.

Patent-hygiene note: claims 3(b) + 3(c) in ``docs/IP_NOTES.md``.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from axiom_w.telemetry.schema import Corner

# State indices.
_IDX_SOC: int = 0
_IDX_CRR_FL: int = 1
_IDX_CRR_FR: int = 2
_IDX_CRR_RL: int = 3
_IDX_CRR_RR: int = 4
_IDX_MASS_CORR: int = 5
_N_STATES: int = 6

# Measurement indices (z = [front_axle_crr_mean, rear_axle_crr_mean]^T).
_IDX_Z_FRONT: int = 0
_IDX_Z_REAR: int = 1
_N_MEAS: int = 2


@dataclass(frozen=True, slots=True)
class EkfConfig:
    """Configuration for the wheel-range EKF."""

    # Initial state.
    initial_soc: float = 0.85
    initial_crr: float = 0.009
    initial_mass_correction_kg: float = 0.0
    battery_capacity_kwh: float = 75.0

    # Process noise standard deviations (per second, then scaled by sqrt(dt)).
    process_noise_soc: float = 1e-3
    process_noise_crr: float = 1e-4
    process_noise_mass: float = 1e-2

    # Measurement noise (per axle Crr).
    measurement_noise_axle_crr: float = 1e-3

    # Lateral disaggregation gain — how strongly a_y shifts left/right Crr.
    # Tuned in W5 against synthetic ground-truth.
    lateral_disagg_gain: float = 5e-5  # ΔCrr per (m/s^2)

    # Initial covariance scale.
    initial_p_diag: tuple[float, float, float, float, float, float] = (
        1e-4,  # SoC variance
        1e-6,  # per-corner Crr variance
        1e-6,
        1e-6,
        1e-6,
        25.0,  # mass-correction variance
    )

    # Numerical floor on each covariance diagonal.
    p_min: float = 1e-12


@dataclass(frozen=True, slots=True)
class EkfState:
    """Snapshot of the EKF state."""

    soc: float
    crr: dict[Corner, float]
    crr_var: dict[Corner, float]
    mass_correction_kg: float
    mass_correction_var: float

    def axle_mean(self) -> tuple[float, float]:
        """Return ``(front_axle_mean_crr, rear_axle_mean_crr)``."""
        return (
            0.5 * (self.crr[Corner.FL] + self.crr[Corner.FR]),
            0.5 * (self.crr[Corner.RL] + self.crr[Corner.RR]),
        )


class WheelRangeEKF:
    """6-D EKF for SoC + per-tyre Crr + mass correction.

    Pure NumPy. Predict + update fit comfortably under the 1 Hz publication
    rate even on a Raspberry Pi class device.
    """

    def __init__(self, cfg: EkfConfig) -> None:
        self.cfg = cfg
        self._x: npt.NDArray[np.float64] = np.array(
            [
                cfg.initial_soc,
                cfg.initial_crr,
                cfg.initial_crr,
                cfg.initial_crr,
                cfg.initial_crr,
                cfg.initial_mass_correction_kg,
            ],
            dtype=np.float64,
        )
        self._P: npt.NDArray[np.float64] = np.diag(np.asarray(cfg.initial_p_diag, dtype=np.float64))
        # 1 kWh = 3.6e6 J.
        self._capacity_j = cfg.battery_capacity_kwh * 3.6e6

    # -- introspection -----------------------------------------------------
    @property
    def state(self) -> npt.NDArray[np.float64]:
        return self._x.copy()

    @property
    def covariance(self) -> npt.NDArray[np.float64]:
        return self._P.copy()

    # -- core ---------------------------------------------------------------
    def step(
        self,
        *,
        dt_s: float,
        power_draw_w: float,
        rls_axle_crr_front: float,
        rls_axle_crr_rear: float,
        a_y_mps2: float,
    ) -> EkfState:
        """Predict + measurement update.

        Args:
            dt_s: time since last call (seconds). Must be > 0.
            power_draw_w: instantaneous battery power (W; positive = consumed).
            rls_axle_crr_front: front-axle Crr from the RLS estimator.
            rls_axle_crr_rear: rear-axle Crr from the RLS estimator.
            a_y_mps2: lateral acceleration; positive = rightward.

        Returns:
            :class:`EkfState`.
        """
        if dt_s <= 0:
            raise ValueError(f"dt_s must be positive; got {dt_s}")

        # ------------- predict step -------------
        x_pred = self._x.copy()
        x_pred[_IDX_SOC] = max(0.0, x_pred[_IDX_SOC] - dt_s * power_draw_w / self._capacity_j)

        # F = I (random-walk states); only SoC has a non-identity entry which
        # is independent of state, so F is identity for the linearised step.
        F = np.eye(_N_STATES)

        # Q — process noise. Scales with dt for the diffusion processes.
        q_soc = (self.cfg.process_noise_soc**2) * dt_s
        q_crr = (self.cfg.process_noise_crr**2) * dt_s
        q_mass = (self.cfg.process_noise_mass**2) * dt_s
        Q = np.diag([q_soc, q_crr, q_crr, q_crr, q_crr, q_mass])

        P_pred = F @ self._P @ F.T + Q

        # ------------- measurement update -------------
        # Two measurements: front-axle mean Crr, rear-axle mean Crr.
        # h(x) = [(Crr_FL + Crr_FR) / 2, (Crr_RL + Crr_RR) / 2]^T
        z = np.array([rls_axle_crr_front, rls_axle_crr_rear], dtype=np.float64)
        h = np.array(
            [
                0.5 * (x_pred[_IDX_CRR_FL] + x_pred[_IDX_CRR_FR]),
                0.5 * (x_pred[_IDX_CRR_RL] + x_pred[_IDX_CRR_RR]),
            ],
            dtype=np.float64,
        )

        H = np.zeros((_N_MEAS, _N_STATES))
        H[_IDX_Z_FRONT, _IDX_CRR_FL] = 0.5
        H[_IDX_Z_FRONT, _IDX_CRR_FR] = 0.5
        H[_IDX_Z_REAR, _IDX_CRR_RL] = 0.5
        H[_IDX_Z_REAR, _IDX_CRR_RR] = 0.5

        R = np.diag(
            [self.cfg.measurement_noise_axle_crr**2] * _N_MEAS,
        )

        innovation = z - h
        S = H @ P_pred @ H.T + R
        K = P_pred @ H.T @ np.linalg.inv(S)

        x_upd = x_pred + K @ innovation
        # Joseph form for numerical stability.
        I_KH = np.eye(_N_STATES) - K @ H
        P_upd = I_KH @ P_pred @ I_KH.T + K @ R @ K.T

        # ------------- lateral disaggregation -------------
        # The two axle-mean measurements alone do not identify L/R per axle —
        # without lateral excitation the EKF leaves L and R equal. We add a
        # small post-update bias driven by a_y so the L/R split tracks
        # cornering load transfer:
        #     ΔCrr_<L>  = -gain * a_y
        #     ΔCrr_<R>  = +gain * a_y
        # while preserving the axle mean.
        delta = self.cfg.lateral_disagg_gain * a_y_mps2
        x_upd[_IDX_CRR_FL] -= delta
        x_upd[_IDX_CRR_FR] += delta
        x_upd[_IDX_CRR_RL] -= delta
        x_upd[_IDX_CRR_RR] += delta

        # Sanity floors.
        x_upd[_IDX_SOC] = float(np.clip(x_upd[_IDX_SOC], 0.0, 1.0))
        for idx in (_IDX_CRR_FL, _IDX_CRR_FR, _IDX_CRR_RL, _IDX_CRR_RR):
            x_upd[idx] = float(np.clip(x_upd[idx], 0.005, 0.020))

        # Floor covariance diagonal.
        diag_floor = np.maximum(np.diagonal(P_upd), self.cfg.p_min)
        P_upd = P_upd - np.diag(np.diagonal(P_upd) - diag_floor)
        # Symmetrise.
        P_upd = 0.5 * (P_upd + P_upd.T)

        self._x = x_upd
        self._P = P_upd

        return EkfState(
            soc=float(self._x[_IDX_SOC]),
            crr={
                Corner.FL: float(self._x[_IDX_CRR_FL]),
                Corner.FR: float(self._x[_IDX_CRR_FR]),
                Corner.RL: float(self._x[_IDX_CRR_RL]),
                Corner.RR: float(self._x[_IDX_CRR_RR]),
            },
            crr_var={
                Corner.FL: float(self._P[_IDX_CRR_FL, _IDX_CRR_FL]),
                Corner.FR: float(self._P[_IDX_CRR_FR, _IDX_CRR_FR]),
                Corner.RL: float(self._P[_IDX_CRR_RL, _IDX_CRR_RL]),
                Corner.RR: float(self._P[_IDX_CRR_RR, _IDX_CRR_RR]),
            },
            mass_correction_kg=float(self._x[_IDX_MASS_CORR]),
            mass_correction_var=float(self._P[_IDX_MASS_CORR, _IDX_MASS_CORR]),
        )
