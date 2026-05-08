"""AeroShutter — model-predictive control of an active aerodynamic wheel cover.

Submodules:

- :mod:`axiom_w.aeroshutter.cd_surrogate` : XGBoost Cd model over (speed, yaw,
  ride height proxy, shutter angle).
- :mod:`axiom_w.aeroshutter.mpc`          : do-mpc problem (state {shutter
  angle, thermal proxy}; control {shutter rate}).
- :mod:`axiom_w.aeroshutter.ampc_distill` : NN-distilled ApproxMPC fallback
  (sub-1 ms inference).
- :mod:`axiom_w.aeroshutter.loop`         : 50 ms loop driver, with
  ``--fallback-100ms`` flag.

The three-tiered fallback strategy is documented in
``docs/adr/0004-mpc-fallback-strategy.md``.

Honesty notice: the Cd surrogate is calibrated against analytical active-
grille-shutter theory (SAE 2019), *not* against real CFD or wind-tunnel data
on a wheel-cover prototype. This is repeated, verbatim, on the deck's "What
we don't claim" slide.
"""
