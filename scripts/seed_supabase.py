"""Seed the Supabase database with the static demo data.

W1 status: stub.

Real implementation in W5-B5.3 (4h):
- Insert the 3 demo tips into ``axiom_w.tips``.
- Insert one initial heartbeat so the dashboard has something to render
  on first load.

Run:
    python scripts/seed_supabase.py
"""

from __future__ import annotations

import sys


def main() -> int:
    print(
        "seed_supabase lands in W5-B5.3 (4h). "
        "Until then, write tips manually via the Supabase SQL editor."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
