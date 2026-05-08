# ADR-0002 — No PyTorch in the ML stack

| | |
|---|---|
| Status | Accepted |
| Date | 2026-05-06 |
| Decider | Intern A + mentor (W1) |

## Context

The ML workload in AXIOM-W is two regressors:

1. The **RegenWear TWP regressor** — input ~30 features, output 4-corner mass-loss + PM10 fraction.
2. The **AeroShutter Cd surrogate** — input 4 features, output 1 scalar.

Plus the **AMPC distillation** — a 3-layer MLP (~10k params) approximating the do-mpc solver.

The choice is between:

- **A. PyTorch + scikit-learn + XGBoost.** The "deep-learning-native" stack.
- **B. scikit-learn + XGBoost only.** Pure CPU inference, no GPU, no deep-learning framework.

## Decision

**B — scikit-learn + XGBoost only.**

## Rationale

1. **Workload fit.** Tabular regression with ≤30 features is XGBoost's home turf. Tree-based gradient boosting beats deep learning on this scale of data, by every public benchmark (e.g., Shwartz-Ziv & Armon 2022, "Tabular Data: Deep Learning is Not All You Need").
2. **Dependency footprint.** PyTorch + CUDA + cuDNN adds ~3 GB to the Docker image and ~10 GB to a developer install. The W6 target is `Dockerfile.demo` < 400 MB.
3. **Inference latency on laptop CPU.** XGBoost predicts in 50 µs/sample; sklearn MLPRegressor in 200 µs/sample. Both comfortably inside the AMPC sub-1 ms budget. PyTorch CPU inference adds JIT-compile latency on cold start.
4. **Internship scope.** PyTorch fluency is non-trivial for a 2-month internship by 2 CSE interns. Adding it sacrifices time on the actual deliverable (the platform).
5. **Reproducibility.** A pickled `xgb.Booster` + a pickled sklearn `MLPRegressor` are platform-portable artefacts. PyTorch checkpoints often have CUDA-version dependencies.

## Consequences

- **Negative.** Cannot attempt a transformer-based or RL-based AeroShutter controller — but [`PLAN.md`](../PLAN.md) §2 already lists those as out-of-scope.
- **Negative.** No on-device GPU acceleration on Android — mitigated because the Compose stub does not run inference; ML always runs server-side.
- **Positive.** `pyproject.toml` dependency tree is shallow and stable.
- **Positive.** `make ip-pass` (the W6 patent-hygiene grep) does not need to special-case PyTorch's `torch.randn` etc.

## Alternatives considered

- **JAX.** Rejected — same dependency-footprint argument as PyTorch + smaller community.
- **TensorFlow.** Rejected — even larger footprint than PyTorch + Google deprecation risk.
- **Pure NumPy custom MLP.** Rejected — sklearn's MLPRegressor is already pure NumPy under the hood and has tested optimisers; no value in reimplementing.

## Reversal cost

If a future ML workload (e.g., a video-derived road-surface classifier) genuinely needs deep learning, PyTorch can be added as an optional `[ml-dl]` extra without breaking existing code. Reversal cost: ~8 person-hours to add the extra; existing models stay on XGBoost/sklearn.
