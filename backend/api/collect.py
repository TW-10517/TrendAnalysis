"""Collect: one button. Starts (or resumes) this month's automatic collection, then analysis."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from backend import config
from backend.collect_job import CollectJob

router = APIRouter(prefix="/collect", tags=["collect"])


def _llm():
    from analysis.llm import OllamaClient

    llm = OllamaClient()
    llm.resolve_model()
    return llm


def job(request: Request) -> CollectJob:
    app = request.app
    if getattr(app.state, "collect_job", None) is None:
        if getattr(app.state, "controller", None) is None:
            from collector.runner import RunController

            app.state.controller = RunController(app.state.sessions, getattr(app.state, "runs_dir", None) or config.RUNS_DIR)
        from analysis.pipeline import analyse_run

        app.state.collect_job = CollectJob(app.state.sessions, app.state.controller, analyse_run, _llm)
    return app.state.collect_job


class Start(BaseModel):
    month: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}$")


@router.post("/start")
def start(body: Start, request: Request) -> dict:
    try:
        return job(request).start(body.month)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except RuntimeError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e


@router.post("/stop")
def stop(request: Request) -> dict:
    return job(request).stop()


@router.get("/status")
def status(request: Request) -> dict:
    return job(request).status()
