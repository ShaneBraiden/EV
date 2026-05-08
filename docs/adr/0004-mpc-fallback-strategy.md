# ADR-0004 — MPC fallback strategy (50 ms target, 100 ms relaxation, AMPC distillation)

| | |
|---|---|
| Status | Accepted |
| Date | 2026-05-06 |
| Decider | Intern A + mentor (W3 lock at the W3 mentor check-in based on benchmark) |

## Context

The AeroShutter MPC must control an active wheel-cover shutter. The user-stated target loop time is 50 ms. The do-mpc + IPOPT solver, on a typical x86 laptop CPU with 4 states / N=20, has reported P95 latencies of 5–50 ms — which means **on a thermally-throttled laptop in a stuffy demo room, a 50 ms guarantee is fragile**.

The MPC is also a patent claim (claim 2 in [`IP_NOTES.md`](../IP_NOTES.md)). We cannot drop it without rewriting the claim.

## Decision

**Three-tiered fallback, all paths shipped:**

1. **Tier 1 — do-mpc at 50 ms** (target).
   File: `axiom_w/aeroshutter/mpc.py`. Loop: `axiom_w/aeroshutter/loop.py` with `AEROSHUTTER_LOOP_MS=50`.
   Trigger to advance: P95 ≤ 50 ms in the W3 benchmark (`experiments/2025-W3-mpc-cpu-budget/`).

2. **Tier 2 — do-mpc at 100 ms** (relaxation).
   Same `mpc.py`, `AEROSHUTTER_LOOP_MS=100`. Justification: shutter actuator bandwidth is ~10 Hz, so a 100 ms control rate is physically consistent with the plant. The patent claim language is written to cover "≤ 100 ms" rather than "≤ 50 ms" so this is not a re-claim.
   Trigger: P95 > 50 ms in W3.

3. **Tier 3 — Approximate-MPC NN distillation** (sub-1 ms).
   File: `axiom_w/aeroshutter/ampc_distill.py`. We sample 200k MPC solutions across the state space and fit a 3-layer MLP (sklearn `MLPRegressor`, ReLU, hidden=[64,64,32]). Inference: 50–500 µs depending on hardware. The patent claim explicitly covers an "approximate-MPC variant trained on solutions of the underlying MPC".
   Trigger: P95 > 100 ms in W3, or if we want the AeroShutter loop to run at 200 Hz on the demo laptop for visual smoothness.

The UI is **agnostic** to which tier is active. All three publish identical `AeroSnapshot` payloads with `mpc_status ∈ {"ok", "infeasible", "ampc_fallback"}` indicating the active path.

## Rationale

1. **Honesty.** Promising a 50 ms guarantee that we can't always deliver is a "demo magic" failure mode (R2). Better to ship three credible paths.
2. **Patent claim integrity.** The claim language covers all three paths, so the W6 IP-claims-map remains valid regardless of which tier is active at the demo.
3. **Demo robustness.** If a stakeholder asks "what happens on a slower CPU?", the answer is "we have an inference-only path that runs in under a millisecond" — a transparency win.
4. **Pedagogical value.** Both interns learn nominal MPC and a small MLP. This is a stronger CV story than either alone.

## Consequences

- **Positive.** Latency is bounded. The pitch deck slide-7 number is honest (50 ms typical, sub-1 ms in fallback).
- **Negative.** AMPC has a small fidelity loss vs the underlying MPC. Documented in W3 ablation in `experiments/2025-W3-mpc-cpu-budget/`.
- **Negative.** Three paths to maintain; mitigated because they share `cd_surrogate.py` and the same `AeroSnapshot` schema.

## Alternatives considered

- **Single MPC at 50 ms with hand-tuned solver settings.** Rejected — fragile to hardware variation, single-point-of-failure for the demo.
- **Drop the MPC entirely and use a saturation-based PID.** Considered as a W4 contingency (frees ~25h W5–W6) — but this kills patent claim 2. Mentor decides at W4 if the schedule absolutely requires it.
- **Drop horizon to N=10.** Helps latency but degrades the optimisation horizon below the shutter dynamics; rejected as a default. May be applied as a W3 tuning if N=20 narrowly misses 100 ms.

## Reversal cost

If a future deployment has guaranteed 50 ms compute (a real ECU rather than a demo laptop), the AMPC path can be retired by simply pinning `AEROSHUTTER_USE_AMPC=false`. Reversal cost: zero — both paths stay in the codebase as alternative entry points.
