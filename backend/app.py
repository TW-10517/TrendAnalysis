"""FastAPI application. Run with: python -m backend (binds to 127.0.0.1 only)."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI

from . import config
from .db import init_db, make_engine, session_factory, session_scope
from .seed import seed


def create_app(db_path: Path | str | None = None) -> FastAPI:
    engine = make_engine(db_path)
    init_db(engine)
    factory = session_factory(engine)
    with session_scope(factory) as s:
        seed(s)

    app = FastAPI(title="AI Recommendation Monitor", version="0.1.0")
    app.state.engine = engine
    app.state.sessions = factory

    # Lazy on-demand browser for POST /api/ask (T-033). Tests override this.
    from .collector_runtime import LazyBrowserCollector
    app.state.ask_collector = LazyBrowserCollector()

    # Monthly run controller (T-020). Tests inject a fake via app.dependency_overrides.
    from collector.runner import RunController
    app.state.run_controller = RunController(factory)

    @app.on_event("shutdown")
    def _close_collector() -> None:
        app.state.ask_collector.shutdown()

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    try:  # API routers are added in P4 (T-014)
        from .api import register
    except ImportError:
        register = None
    if register:
        register(app)

    dist = config.ROOT / "frontend" / "dist"
    if dist.exists():  # serve the built dashboard; client-side routes fall back to index.html
        from fastapi.responses import FileResponse
        from fastapi.staticfiles import StaticFiles

        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str):
            target = (dist / path).resolve()
            if path and target.is_file() and dist.resolve() in target.parents:
                return FileResponse(target)
            return FileResponse(dist / "index.html")
    return app
