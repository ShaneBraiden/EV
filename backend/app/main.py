"""AXIOM-W FastAPI app — ASGI entrypoint.

W1 status: ``/healthz`` returns 200 with build metadata. The asyncpg pool
wiring is stubbed (lands in W1-A1.8). Real per-section routers fill in W2–W4.

Run:
    uvicorn backend.app.main:app --reload
or:
    make backend
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from axiom_w import __version__
from backend.app.deps import close_db_pool, init_db_pool
from backend.app.routers import aero, overview, range_router, replay, tyres

GIT_SHA = os.environ.get("AXIOM_W_GIT_SHA", "dev")
SERVICE_NAME = "axiom-w-backend"


@asynccontextmanager
async def _lifespan(app: FastAPI):  # noqa: ARG001
    """Startup / shutdown hooks."""
    await init_db_pool()
    try:
        yield
    finally:
        await close_db_pool()


app = FastAPI(
    title="AXIOM-W backend",
    version=__version__,
    description=(
        "REST surface for the AXIOM-W EV Wheel Intelligence platform. "
        "Subscribe via Supabase Realtime for live telemetry; these endpoints "
        "are for history, replay, and the deck-friendly /healthz."
    ),
    lifespan=_lifespan,
)

# CORS — generous for the local demo (Vite dev server on :5173 + the
# Vercel pitch URL). Tightened in W6-A6.1 once we move to a real auth model.
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get(
        "BACKEND_CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,https://axiom-w.vercel.app",
    ).split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/healthz")
async def healthz() -> dict[str, object]:
    """Liveness + build-info probe for the dashboard slide."""
    return {
        "status": "ok",
        "service": SERVICE_NAME,
        "version": __version__,
        "git_sha": GIT_SHA,
        "now_utc": datetime.now(UTC).isoformat(timespec="milliseconds"),
    }


# Per-section routers (each provides /<section>/latest, /<section>/history).
app.include_router(overview.router, prefix="/overview", tags=["overview"])
app.include_router(tyres.router, prefix="/tyres", tags=["tyres"])
app.include_router(aero.router, prefix="/aero", tags=["aero"])
app.include_router(range_router.router, prefix="/range", tags=["range"])
# Local replay endpoint — same shape as the Vercel Edge Function so the
# fully-local stack works without Vercel.
app.include_router(replay.router, prefix="/api/replay", tags=["replay"])
