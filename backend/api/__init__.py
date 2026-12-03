"""T-014: API layer. Routers are mounted under /api by `register(app)`.

The backend serves the React build; this package adds JSON endpoints for
every dashboard screen (T-019..T-028). All endpoints share one filter
schema defined in `.filters`.
"""
from __future__ import annotations

from fastapi import FastAPI


def register(app: FastAPI) -> None:
    from . import (
        citations, collect, exports, kpis, overrides, overview, publish, questions, reports, responses, runs,
        settings, sites,
    )
    for module in (runs, questions, responses, kpis, overview, citations, sites,
                   settings, overrides, publish, exports, reports, collect):
        app.include_router(module.router, prefix="/api")
