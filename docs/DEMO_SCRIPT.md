# AXIOM-W — Demo Script (v0)

> Storyboard for the 3-minute Screen Studio sizzle reel. Voiceover script lives in `pitch/sizzle/voiceover.md`. Final reel: `pitch/sizzle/axiom-w-3min-1080p.mp4`.

This v0 is a stake-in-the-ground; finalised at W4 (storyboard) and W7 (final cut).

---

## Target

A Tata Motors / Mahindra EV / Hyundai-Kia VP who will spend 8 minutes on this. The first 3 minutes are the sizzle reel; the remainder is the live demo + Q&A. The reel plays first because it controls the framing.

## Tone

- Confident, not hype.
- Numbers, not adjectives. Say "1.4 mg/km PM10 per tyre" not "industry-leading particulate prediction."
- One on-screen number per beat. Two if both are absolute essentials.
- Voiceover: Indian-accented English, unhurried (~140 wpm), pausing at every transition.

---

## Structure (3 beats × ~60 s)

### Beat 1 — The problem (0:00–0:55)

**On-screen.** Slow zoom-out from a tyre tread macro shot to a four-corner overhead diagram of a generic D-segment EV. Animated overlays: regulatory pressure (Euro 7 type-approval limits effective 2028), tyre-particulate emissions (~110 mg/km/vehicle per JRC 2024), the absence of any open-source software stack that fuses regen-aware tyre wear, active aerodynamics, and per-tyre rolling resistance.

**Voiceover.** *"Tyre wear is now regulated. EU Regulation 2024/1257 — Euro 7 — introduces the first mass-based tyre-abrasion limit. The Joint Research Centre measured a hundred-and-ten milligrams per kilometre, on average. Today, no production stack predicts this in real time, controls aerodynamic drag against brake-cooling, and estimates rolling resistance per tyre — together. We built one."*

**Beat-end frame.** Title card: "AXIOM-W — EV Wheel Intelligence". Subtitle: "Three subsystems. One software platform."

### Beat 2 — The platform (0:55–2:00)

**On-screen.** Quick cuts (≤4 s each), all real screen captures from the running stack. No mocks, no After Effects.

1. Terminal: `make demo` boots in < 90 s. Timer overlay.
2. React Overview page: three KPI cards animating live (wear gain, Cd reduction, range gain).
3. React Tyres page: 4-corner card colour-pulses as wear rate updates.
4. React Aero page: shutter-angle gauge moving in response to MPC; solve-time histogram filling.
5. React Range page: range ribbon with EKF covariance band.
6. Compose APK on Pixel 7 emulator: same 4-corner Tyre card.
7. HuggingFace Space: Gradio inference returns Cd value; on-screen latency badge.

**Voiceover.** *"AXIOM-W runs on a Python simulation backbone validated against open Argonne dynamometer data — eight percent energy MAPE on a representative D-segment EV. The active-aero MPC solves under fifty milliseconds. Per-tyre rolling resistance updates every second from longitudinal dynamics alone, no extra sensors. The driver app sees what matters: range, four-corner tyre health, three actionable tips."*

### Beat 3 — The integration (2:00–2:50)

**On-screen.** Architecture diagram (the one in [`ARCHITECTURE.md`](ARCHITECTURE.md) §1, animated). The three subsystem boxes pulse in sequence; arrows light up to show the coupling: TWP-budget → MPC weight, per-tyre Crr → wear law, both back into FASTSim.

**Voiceover.** *"What's new is not any one subsystem. It's the coupling. Tyre-particulate budget feeds the aero controller's brake-cooling weight. Per-tyre rolling resistance feeds the wear model. Three signals, one platform, deployable on a single embedded controller — or in the cloud, as you see today."*

**Beat-end frame.** Architecture diagram fades to a single line: *"Open dyno ground truth. OEM-agnostic. Drop-in CSV per vehicle."*

### Outro (2:50–3:00)

**On-screen.** Wheels India logo + AXIOM-W wordmark + a one-line CTA: "v0.3.0-pitch — Wheels India Limited, 2026". Optional: GitHub-Pending icon (no URL, repo is private).

**Voiceover.** Silence — let the logo land.

---

## Assets needed (W4–W7)

- [ ] Tyre macro shot (W6 royalty-free — Pexels CC0).
- [ ] D-segment EV silhouette SVG (W6 — Intern B in Figma).
- [ ] Architecture diagram animation (W6 — Intern B in Rive or Lottie).
- [ ] Screen captures: Overview / Tyres / Aero / Range / Compose / HF Space (W6 — Screen Studio).
- [ ] Voiceover record (W6 — Intern A, room-treated mic, -14 LUFS master).
- [ ] Wheels India logo (provided by Wheels India IP/comms team, W4).

## Music

Sub-licensed cinematic synth (Artlist / Soundstripe — Wheels India to confirm subscription) at -20 LUFS bed, ducking under voiceover beats.

---

## Frame composition rules

- 1080p @ 60 fps.
- Safe-area margin 5%.
- Numbers in JetBrains Mono, headlines in Inter.
- Three on-brand colours only: slate-900 (background), emerald-500 (positive), rose-500 (warning). Tyre-corner colour ramps stay in this palette.
- No gradients on text. No drop shadows. No skeuomorphism.

---

## Timing budget

| Beat | Duration | Cumulative |
|---|---|---|
| Title in | 3 s | 0:03 |
| Beat 1 (problem) | 52 s | 0:55 |
| Title card | 5 s | 1:00 |
| Beat 2 (platform) | 60 s | 2:00 |
| Beat 3 (integration) | 50 s | 2:50 |
| Outro | 10 s | 3:00 |

Hard ceiling: 3:10. Hard floor: 2:50. Anything outside this range is a recut.

---

## Failure modes & mitigations

| If… | Then… |
|---|---|
| Voiceover record is rough (W6) | Re-record W7 first half-day; budget 4h |
| Architecture animation slips | Replace with a static SVG with arrows; voice-over carries |
| Screen captures show solver warnings | Re-capture from a clean replay-mode run |
| Final cut > 3:10 | Cut Beat 3 first frame (architecture diagram → straight to closing line) |
| Compose APK doesn't render in time | Sub a Pixel emulator screenshot still — call out "live demo will show the Compose app" |

---

## Audio mastering

- Voiceover dialed to -14 LUFS integrated.
- Music bed -20 LUFS, ducked to -28 LUFS under voice.
- True peak < -1 dBTP.
- Output codec: H.264 in MP4, 10 Mbps target, AAC 320 kbps stereo.
