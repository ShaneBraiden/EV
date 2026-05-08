"""RegenWear — regen-aware tyre-wear and tyre-wear-particle estimation.

Submodules:

- :mod:`axiom_w.regenwear.regen_split`  : regen-vs-friction-brake torque allocation
- :mod:`axiom_w.regenwear.wear_model`   : Grosch-style abrasion law calibrated to JRC 2024
- :mod:`axiom_w.regenwear.calibrate`    : fits the wear coefficients so the cycle-mean
                                          lands at the JRC 110 mg/km anchor

Honesty notice: regen torque is dynamically equivalent to friction-brake
torque at the tyre/road interface. RegenWear predicts wear *given* a
torque-blending strategy, not "regen reduces wear". This nuance is enforced
in the demo voiceover (``docs/DEMO_SCRIPT.md`` Beat 2).
"""
