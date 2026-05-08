"""Recursive Least Squares with forgetting factor — Vahidi 2005, original implementation.

Implements joint online estimation of (mass, Cd, Crr) from longitudinal-dynamics
regression. The regression equation is

    F_traction = m·a + 0.5·rho·Cd·A·v^2 + m·g·Crr

which we rearrange as a linear combination

    y = phi^T · theta

with

    y(k)     = F_traction(k)                                    [N]
    phi(k)   = [ a(k) + g·1,  0.5·rho·A·v(k)^2,  g·... ]^T      [N per parameter]

Strictly speaking ``m`` and ``Crr`` are coupled via ``m·g·Crr``, so we
re-parameterise as

    theta = [ m,  beta_cd,  beta_crr ]
    phi   = [ a + g·crr_proxy,  0.5·rho·A·v^2,  m_nominal·g ]

This is what Vahidi (2005) calls the "decoupled" form. We use a slowly-
adapting nominal mass for the third regressor row to keep the regression
linear; the EKF downstream tightens this further using load-transfer-
weighted asymmetry.

Forgetting factor lambda in (0, 1] sets effective memory horizon:

    N_eff ≈ 1 / (1 - lambda)

Default lambda = 0.985 → N_eff ≈ 67 samples ≈ 7 s at 10 Hz. Tracks slow
tyre-pressure drift, rejects high-frequency road noise.

Reference (algorithmic):
    Vahidi, A., Stefanopoulou, A., & Peng, H. (2005), "Recursive least
    squares with forgetting for online estimation of vehicle mass and
    road grade." *Vehicle System Dynamics* 43(1): 31-55.

Patent-hygiene note: this is claim 3(a) in ``docs/IP_NOTES.md``.

This file contains an original re-implementation of the algorithm from the
above paper. No source code from any third-party repository was copied.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt


# ---------------------------------------------------------------------------
# Constants (physical)
# ---------------------------------------------------------------------------
GRAVITY_MPS2: float = 9.80665
"""Standard gravity in m/s^2."""

AIR_DENSITY_SEA_LEVEL_KGM3: float = 1.225
"""Air density at 15°C, sea level."""


# ---------------------------------------------------------------------------
# Dataclasses
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class RlsConfig:
    """Configuration for the RLS estimator."""

    forgetting_factor: float = 0.985
    """lambda ∈ (0, 1]; default 0.985 → N_eff ≈ 67 samples."""

    initial_mass_kg: float = 1900.0
    """Prior on vehicle mass (kg). Used to bootstrap theta."""

    initial_cd: float = 0.23
    """Prior on drag coefficient (-)."""

    initial_crr: float = 0.009
    """Prior on rolling-resistance coefficient (-)."""

    initial_covariance_scale: float = 1e3
    """P0 = scale * I; large value = low confidence in priors."""

    air_density_kgm3: float = AIR_DENSITY_SEA_LEVEL_KGM3
    frontal_area_m2: float = 2.22
    """Default frontal area for a Tesla Model 3-class vehicle."""

    grade_rad: float = 0.0
    """Road grade angle in radians; positive = uphill. The W4 demo runs
    with grade=0; W5 broadens to MIDC where grade information is available."""

    # Numerical floor on each diagonal of P to prevent the covariance
    # collapsing when a regressor is poorly excited (well-known RLS
    # pathology; see Vahidi §3.2).
    p_min: float = 1e-6


@dataclass(frozen=True, slots=True)
class RlsState:
    """Output of one RLS update."""

    mass_kg: float
    cd: float
    crr: float
    covariance_trace: float
    """tr(P); high values flag poorly-identified parameters."""


# ---------------------------------------------------------------------------
# Estimator
# ---------------------------------------------------------------------------
class RlsEstimator:
    """RLS-with-forgetting on (mass, Cd, Crr).

    Usage::

        est = RlsEstimator(RlsConfig())
        for tick in stream:
            state = est.update(
                f_traction_n=tick.f_traction,
                a_mps2=tick.accel,
                v_mps=tick.speed,
            )
            ...
    """

    def __init__(self, cfg: RlsConfig) -> None:
        self.cfg = cfg
        # Parameter vector theta = [mass_kg, Cd, Crr]^T.
        self._theta: npt.NDArray[np.float64] = np.array(
            [cfg.initial_mass_kg, cfg.initial_cd, cfg.initial_crr],
            dtype=np.float64,
        )
        # Covariance matrix P (3x3).
        self._P: npt.NDArray[np.float64] = np.eye(3, dtype=np.float64) * cfg.initial_covariance_scale
        # Cached environment.
        self._rho = cfg.air_density_kgm3
        self._A = cfg.frontal_area_m2
        self._sin_grade = float(np.sin(cfg.grade_rad))
        self._cos_grade = float(np.cos(cfg.grade_rad))

    # -- introspection ------------------------------------------------------
    @property
    def theta(self) -> npt.NDArray[np.float64]:
        """Current parameter vector ``[mass_kg, Cd, Crr]`` (read-only view)."""
        return self._theta.copy()

    @property
    def covariance(self) -> npt.NDArray[np.float64]:
        """Current 3x3 covariance matrix (copy)."""
        return self._P.copy()

    # -- environment setters (W5) ------------------------------------------
    def set_air_density(self, rho_kgm3: float) -> None:
        """Update air density; used by weather-aware drives."""
        self._rho = rho_kgm3

    def set_frontal_area(self, area_m2: float) -> None:
        self._A = area_m2

    def set_grade(self, grade_rad: float) -> None:
        self._sin_grade = float(np.sin(grade_rad))
        self._cos_grade = float(np.cos(grade_rad))

    # -- core algorithm -----------------------------------------------------
    def update(self, *, f_traction_n: float, a_mps2: float, v_mps: float) -> RlsState:
        """One RLS step.

        Args:
            f_traction_n: longitudinal traction force at the wheel (N). Negative
                under braking (regen + friction). The caller is responsible for
                producing a clean traction signal; we recommend rejecting samples
                below |F| < 50 N (coast) where the regressor is poorly excited.
            a_mps2: longitudinal acceleration (m/s^2) — ideally body-frame.
            v_mps: vehicle speed (m/s); must be non-negative.

        Returns:
            :class:`RlsState`.

        Notes:
            We use the bilinear form::

                y       = f_traction_n - m_nominal·g·sin(grade)   [grade compensation]
                phi[0]  = a + g·sin(grade)                         [mass row]
                phi[1]  = 0.5·rho·A·v^2                            [Cd row]
                phi[2]  = m_nominal·g·cos(grade)                   [Crr row]

            ``m_nominal`` is the *current* theta[0] — this is the slowly-adapting
            decoupling described in Vahidi §3.1. It is updated each tick *after*
            the full RLS step.
        """
        if v_mps < 0:
            raise ValueError(f"Speed must be non-negative; got {v_mps}")

        m_nominal = float(self._theta[0])
        g_sin = GRAVITY_MPS2 * self._sin_grade
        g_cos = GRAVITY_MPS2 * self._cos_grade

        # Regressor and target.
        phi = np.array(
            [a_mps2 + g_sin, 0.5 * self._rho * self._A * v_mps**2, m_nominal * g_cos],
            dtype=np.float64,
        )
        y = float(f_traction_n) - m_nominal * g_sin

        # Predicted output and innovation.
        y_hat = float(phi @ self._theta)
        innovation = y - y_hat

        lam = self.cfg.forgetting_factor
        # Gain: K = P phi / (lambda + phi^T P phi)
        Pphi = self._P @ phi
        denom = lam + float(phi @ Pphi)
        # Numerical guard against poorly-excited regressors: if denom collapses
        # toward lambda, skip the update rather than blow up.
        if denom < 1e-9:
            return RlsState(
                mass_kg=float(self._theta[0]),
                cd=float(self._theta[1]),
                crr=float(self._theta[2]),
                covariance_trace=float(np.trace(self._P)),
            )

        K = Pphi / denom

        # Parameter update.
        self._theta = self._theta + K * innovation

        # Covariance update: P = (I - K phi^T) P / lambda
        P_new = (np.eye(3) - np.outer(K, phi)) @ self._P / lam
        # Symmetrise (drift can creep in over millions of ticks).
        P_new = 0.5 * (P_new + P_new.T)
        # Floor diagonal to prevent collapse (Vahidi §3.2).
        diag = np.maximum(np.diagonal(P_new), self.cfg.p_min)
        P_new = P_new - np.diag(np.diagonal(P_new) - diag)
        self._P = P_new

        # Sanity-clip parameters into physically plausible bounds. We only clip
        # the *exposed* state; theta itself can drift and self-correct on the
        # next innovation. This is purely a defensive UI hygiene step.
        mass_clipped = float(np.clip(self._theta[0], 800.0, 3500.0))
        cd_clipped = float(np.clip(self._theta[1], 0.18, 0.45))
        crr_clipped = float(np.clip(self._theta[2], 0.005, 0.020))

        return RlsState(
            mass_kg=mass_clipped,
            cd=cd_clipped,
            crr=crr_clipped,
            covariance_trace=float(np.trace(self._P)),
        )


# ---------------------------------------------------------------------------
# Convenience: batch driver
# ---------------------------------------------------------------------------
def estimate_batch(
    *,
    f_traction_n: npt.NDArray[np.float64],
    a_mps2: npt.NDArray[np.float64],
    v_mps: npt.NDArray[np.float64],
    cfg: RlsConfig | None = None,
) -> list[RlsState]:
    """Run the RLS estimator over a numpy batch of samples.

    Used by :func:`axiom_w.cli.run_demo` and the W5 RLS-vs-EKF ablation
    notebook. Returns one :class:`RlsState` per input sample.
    """
    if not (len(f_traction_n) == len(a_mps2) == len(v_mps)):
        raise ValueError("All input arrays must have the same length.")

    est = RlsEstimator(cfg or RlsConfig())
    out: list[RlsState] = []
    for f, a, v in zip(f_traction_n, a_mps2, v_mps, strict=True):
        out.append(est.update(f_traction_n=float(f), a_mps2=float(a), v_mps=float(v)))
    return out
