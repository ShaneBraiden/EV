"""AXIOM-W FastAPI backend.

Layered:
- ``backend.app.main`` — ASGI app, root router, lifespan.
- ``backend.app.deps`` — DI helpers (asyncpg pool, Supabase client).
- ``backend.app.routers.*`` — per-page routers (overview / tyres / aero /
  range / ws).

The Realtime path is direct from the React/Compose clients to Supabase
Realtime — these REST routers are a fallback and a "we have a real API"
slide for the deck.
"""
