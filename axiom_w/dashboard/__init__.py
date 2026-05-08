"""Streamlit "engineering-view" dashboard.

Run with::

    streamlit run axiom_w/dashboard/app.py

Reads from the deterministic replay JSONL written by
:mod:`axiom_w.cli.make_replay`. Always renders — no live Supabase
dependency — which makes it the W7 dry-run fallback if the React app
fails for any reason.

This is the "engineering view" promised in ``docs/PLAN.md`` §6 (the
recommended hybrid that takes the Streamlit dashboard from Plan 1 and
the Tremor KPI cards from Plan 3). The React webapp under ``frontend/``
is the OEM-pitch driver-facing UI; this Streamlit app is the technical
deep-dive shown to the IP committee.
"""
