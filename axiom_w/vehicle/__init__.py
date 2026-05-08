"""Vehicle layer — powertrain backbone, tyre forces, ground-truth ingest.

- :mod:`axiom_w.vehicle.fastsim_runner` wraps NREL FASTSim-2 for cycle simulation.
- :mod:`axiom_w.vehicle.tyre_mf89` wraps mechmotum/Magic-Formula-89 for per-tyre forces.
- :mod:`axiom_w.vehicle.argonne_loader` parses Argonne D3 dyno CSVs for validation.

Honesty notice: vehicle parameters live in ``axiom_w/vehicle/data/``. Mahindra/
Tata-equivalent CSVs are *not* shipped — see
``docs/adr/0005-no-oem-vehicle-csv.md`` (W2). The W1-W4 demo anchors on
FASTSim-bundled ``2020_tesla_model_3``.
"""
