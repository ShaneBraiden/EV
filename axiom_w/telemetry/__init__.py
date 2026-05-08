"""Telemetry contracts and writers.

This package contains the canonical message schemas
(:mod:`axiom_w.telemetry.schema`) and the Supabase publisher
(:mod:`axiom_w.telemetry.supabase_writer`).

The schemas are mirrored in:
- ``frontend/src/lib/schemas.ts`` (zod)
- ``mobile/app/src/main/java/in/wheels/axiomw/data/`` (Kotlin data classes)

Schema drift breaks the demo. ``make notices`` (W6) cross-checks all three.
"""
