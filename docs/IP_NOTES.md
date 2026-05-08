# AXIOM-W — IP Notes (private claims map)

> **Confidential.** Not for distribution outside Wheels India IP committee + named project members. Even though Plan 3 deprioritises filing inside the 8 weeks, the option must stay open. This document is the W6 deliverable for that option.

> **Status (W1):** placeholder. Filled progressively, finalised in the W6 patent-hygiene pass (A6.7, 6h).

---

## 1. Purpose

This document records, per claim element, the source-of-truth file/function in this repository and the published prior-art anchors that frame the claim. It enables:

1. A future Indian provisional spec (Form 2) to be drafted in 1–2 weeks rather than 4–6 by an attorney unfamiliar with the codebase.
2. Section 3(k) defence ("computer programme per se" exclusion) by tying every claim element to a physical EV wheel/aero/brake actuator and a quantified technical effect.
3. Section 7(2) proof-of-right verification — every named inventor identifiable to a specific git commit range.

---

## 2. Inventor identification

| Role | Name | git author | Commit range W1–W8 |
|---|---|---|---|
| Inventor (Intern A) | TBD | TBD | TBD |
| Inventor (Intern B) | TBD | TBD | TBD |
| Mentor | TBD | (not an inventor — supervisory role) | n/a |

(Filled in W1 once HR provides verified intern name + git author email.)

---

## 3. Proof-of-right

Per Nippon Steel Corp v. Controller (Delhi HC, Dec 2025), an Employee Agreement + internal IP policy is sufficient as proof-of-right under Section 7(2). The W1 verification step (R9 in [`RISKS.md`](RISKS.md)) confirms this is in place; if absent, a Section 68 assignment deed is executed before any code is written.

| Item | Status | Reference |
|---|---|---|
| Intern A engagement letter contains IP-assignment clause | TBD (W1) | HR file ref. TBD |
| Intern B engagement letter contains IP-assignment clause | TBD (W1) | HR file ref. TBD |
| Wheels India internal IP policy version | TBD (W1) | TBD |

---

## 4. Independent claim sketches (placeholders)

> These are *not* claim language — they are claim-shape sketches to discipline the W6 hygiene pass. A patent attorney drafts the actual claims.

### Claim 1 — RegenWear (system + method + non-transitory CRM triple)

**Title sketch.** A system for predicting tyre wear and tyre-wear-particle emissions in an electric vehicle, comprising a regenerative-vs-friction-brake torque-channel separator and a calibrated wear regressor.

**Element ↔ source-of-truth mapping** (filled W6).

| Claim element | File | Function | Test | Effect |
|---|---|---|---|---|
| (a) torque-channel separator | `axiom_w/regenwear/regen_split.py` | TBD | TBD | TBD |
| (b) Pacejka-MF-89 force layer per corner | `axiom_w/vehicle/tyre_mf89.py` | TBD | TBD | TBD |
| (c) Grosch-style wear law calibrated to JRC anchor | `axiom_w/regenwear/wear_model.py` | TBD | TBD | 110 mg/km mean (JRC 2024) |
| (d) XGBoost TWP regressor | `axiom_w/regenwear/...` | TBD | TBD | TBD |
| (e) per-trip mg/km TWP-budget signal | `axiom_w/telemetry/schema.py::TyreSnapshot` | TBD | TBD | TBD |

**Prior-art anchors.**
- JRC 2024 review (Sustainability 16(2):522).
- OECD 2020 Non-Exhaust Emissions report.
- SAE 2025-01-8757 (Honda Ando, "Tire Wear Life Prediction Using Machine Learning Technique") — paywalled; obtain in W2.
- Tactile Mobility, ENSO, Pirelli Cyber Tyre, Continental ContiSense, Goodyear SightLine — all closed-source marketing material.

**Section 3(k) defence.**
- Coupled to physical actuator (regen torque allocation in the EV powertrain).
- Quantified technical effect (mg/km PM10 per tyre against held-out test set).

---

### Claim 2 — AeroShutter (system + method + non-transitory CRM)

**Title sketch.** A model-predictive control system for an active aerodynamic wheel cover in an electric vehicle, comprising a learned drag coefficient surrogate and a brake-disc thermal proxy.

**Element ↔ source-of-truth mapping** (filled W6).

| Claim element | File | Function | Test | Effect |
|---|---|---|---|---|
| (a) Cd surrogate over (speed, yaw, ride-height proxy, shutter angle) | `axiom_w/aeroshutter/cd_surrogate.py` | TBD | `ml/models/cd_xgb.json` | MAE ≤ 0.005 |
| (b) brake-disc thermal RC model | `axiom_w/aeroshutter/mpc.py` | TBD | TBD | T_disc compliance |
| (c) MPC with energy-vs-thermal cost | `axiom_w/aeroshutter/mpc.py` | TBD | TBD | TBD |
| (d) NN-distilled ApproxMPC fallback | `axiom_w/aeroshutter/ampc_distill.py` | TBD | TBD | sub-1 ms inference |
| (e) 50 ms loop driver with documented relaxation path | `axiom_w/aeroshutter/loop.py` | TBD | TBD | P95 ≤ 50 ms (or 100 ms fallback) |

**Prior-art anchors.**
- SAE 2019-01-0660 et seq. (Kuthada/Wiedemann/Wickern, AGS analytical theory).
- Yang IEEE TVT 2020.
- Caillet SAE 2015.
- Standard Motor Products: closed-shutter cuts CO₂ by ~2%.

**Section 3(k) defence.**
- Coupled to physical actuator (active wheel-cover shutter).
- Quantified technical effect (kWh/100km drag-energy delta).

---

### Claim 3 — WheelRange (system + method + non-transitory CRM)

**Title sketch.** A system for live per-tyre rolling-resistance estimation in an electric vehicle from longitudinal-dynamics regression with forgetting-factor recursive least squares and a load-transfer-weighted disaggregation.

**Element ↔ source-of-truth mapping** (filled W6).

| Claim element | File | Function | Test | Effect |
|---|---|---|---|---|
| (a) RLS-with-forgetting on `(m, Crr, Cd)` | `axiom_w/wheelrange/rls_forgetting.py` | TBD | TBD | per-axle Crr MAE |
| (b) EKF wrapping per-tyre state | `axiom_w/wheelrange/ekf.py` | TBD | TBD | per-tyre Crr MAE + covariance |
| (c) load-transfer-weighted disaggregation | `axiom_w/wheelrange/...` | TBD | TBD | TBD |
| (d) range projection from current Crr + cycle anticipator + battery curve | `axiom_w/wheelrange/range_estimator.py` | TBD | TBD | km projection ±band |

**Prior-art anchors.**
- Vahidi (2005), "Recursive least squares with forgetting for online estimation of vehicle mass and road grade".
- Rhode & Gauterin (2014) RGTLS.

**Section 3(k) defence.**
- Coupled to physical actuator (range estimate informs powertrain torque allocation).
- Quantified technical effect (per-tyre Crr MAE on synthetic ground-truth, km projection accuracy on Argonne D3).

---

### Claim 4 — Fused-three-in-one (the strongest claim of the bundle)

**Title sketch.** An EV wheel-intelligence system comprising the regen-aware tyre-wear estimation of claim 1, the active-aero MPC of claim 2, and the per-tyre rolling-resistance estimation of claim 3, wherein the TWP-budget signal of claim 1 informs the brake-cooling cost weight of claim 2, and the per-tyre Crr signal of claim 3 informs the wear-law coefficient and the powertrain Crr split.

**Element ↔ source-of-truth mapping** (filled W6).

| Claim element | File | Function | Test | Effect |
|---|---|---|---|---|
| Inter-subsystem coupling (TWP → MPC weight) | `axiom_w/aeroshutter/mpc.py` | TBD | TBD | TBD |
| Inter-subsystem coupling (Crr → wear coeff) | `axiom_w/regenwear/wear_model.py` | TBD | TBD | TBD |
| Single-process simbus orchestration | `axiom_w/simbus.py` | TBD | TBD | TBD |

**Prior-art search.** No fused stack is currently published. The closest art is Tactile Mobility's "vehicle-DNA" platform, which does not publish technical detail; Continental ContiSense addresses tyre sensing but not active-aero integration.

A formal novelty search by an attorney is required before this claim is filed; the W6 hygiene pass produces the search materials.

---

## 5. Repository hygiene rules

The repo stays **private** through W8. Any pre-filing public push destroys novelty in the EU and Section 31 in India.

- 2FA enforced on every account with access to the team's chosen git remote.
- Branch protection on `main`: required reviews, no force-push, signed commits.
- Reviewer-list rules (e.g. CODEOWNERS on GitHub, MR approvers on GitLab) require an IP-team reviewer for `/legal`, `/license`, `/docs/IP_NOTES.md`.
- Audit log retained.
- No public Gists, blog posts, LinkedIn screenshots, or conference demos through W8.
- No pre-filing arXiv preprint.

If a future filing is decided, the repository state on the filing date is hash-stamped (`git tag --signed v1.0.0-provisional`) and a tarball is archived as evidence — the commit hash becomes the priority-date receipt.

`NOTICE` and `README.md` add a "Patent Pending — Indian Provisional Application No. ___, filed __/__/___" line **only after filing**, never before.

---

## 6. Foreign-filing considerations

If a future Indian provisional is filed:

- Section 39 Foreign Filing Permit (Form 25) before any non-Indian filing.
- Complete spec + PCT within 12 months from priority.
- National-phase entry decisions at 30/31 months.
- US 35 U.S.C. §102(b)(1) grace period is 12 months — partial fallback.
- EU has **no** grace period — any pre-filing public disclosure (open GitHub repo, blog post, conference demo, public Gist) destroys novelty.
- Japan/Korea/Australia/Canada/Mexico have 12-month grace periods.

---

## 7. Open IP questions (W1 mentor agenda)

1. Wheels India IP committee's preferred external attorney (De Penning Chennai? LKS Chennai? Other?).
2. Whether a defensive-publication fallback (IP.com / Research Disclosure) is acceptable as a backstop if the W4 mentor decides to file a provisional inside the 8 weeks.
3. Whether SAE 2025-01-8757 (Honda Ando) describes the same RegenWear technique. Wheels India to purchase SAE Mobilus access (~$33).
4. Whether Wheels India has an existing arrangement with ipindiaonline.gov.in for e-filing under a corporate Class-3 DSC.
