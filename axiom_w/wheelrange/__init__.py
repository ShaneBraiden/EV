"""WheelRange — per-tyre rolling-resistance live estimation.

Submodules:

- :mod:`axiom_w.wheelrange.rls_forgetting` : Vahidi-2005 RLS-with-forgetting on
  ``(mass, Crr, Cd)``, per-axle.
- :mod:`axiom_w.wheelrange.ekf`            : ``filterpy`` EKF wrapping the
  per-tyre state.
- :mod:`axiom_w.wheelrange.range_estimator`: range projection from current Crr
  + cycle anticipator + battery curve.

Honesty notice: per-tyre disaggregation in production needs a 6-axis IMU +
suspension-travel sensors. This implementation derives load-transfer
asymmetry from the FASTSim simulation directly, so it is *correct under the
sim* but not measurable on a stock vehicle without those sensors. Repeated
verbatim on the deck's "What we don't claim" slide.
"""
