"""Per-page REST routers."""

from backend.app.routers import aero, overview, replay
from backend.app.routers import range_router as range_router  # ``range`` shadows builtin
from backend.app.routers import tyres

__all__ = ["aero", "overview", "range_router", "replay", "tyres"]
