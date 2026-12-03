"""Runs endpoints (T-014 reads; T-020 writes: create, start/stop, assisted, finish, agent import)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.models import Response, Run

from .deps import db

router = APIRouter(tags=["runs"])


def get_controller(request: Request) -> Any:
    """Shared RunController held on app.state. Tests override this."""
    return request.app.state.run_controller


# ---- reads -----------------------------------------------------------------


@router.get("/runs")
def list_runs(session: Session = Depends(db)) -> list[dict]:
    rows = session.scalars(select(Run).order_by(Run.month.desc(), Run.id.desc())).all()
    return [_run_summary(session, r) for r in rows]


@router.get("/runs/{run_id}")
def get_run(run_id: int, session: Session = Depends(db)) -> dict:
    run = session.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="run not found")
    return _run_summary(session, run)


@router.get("/runs/{run_id}/progress")
def run_progress(run_id: int, session: Session = Depends(db),
                 controller: Any = Depends(get_controller)) -> dict:
    run = session.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="run not found")
    db_counts = _response_counts(session, run_id)
    live: dict = {}
    try:
        live = controller.progress(run_id) or {}
    except (FileNotFoundError, KeyError):
        live = {}
    return {
        "run_id": run_id,
        "status": run.status,
        "collector_modes": run.collector_modes,
        "ai_timings": run.ai_timings,
        "responses_by_ai": db_counts["by_ai"],
        "ok_by_ai": db_counts["ok_by_ai"],
        "per_ai": live.get("per_ai", {}),
        "running": live.get("running", False),
        "current": live.get("current"),
    }


def _response_counts(session: Session, run_id: int) -> dict:
    by_ai = dict(session.execute(
        select(Response.ai_id, func.count())
        .where(Response.run_id == run_id)
        .group_by(Response.ai_id)
    ).all())
    ok_by_ai = dict(session.execute(
        select(Response.ai_id, func.count())
        .where(Response.run_id == run_id, Response.status == "ok")
        .group_by(Response.ai_id)
    ).all())
    return {"by_ai": by_ai, "ok_by_ai": ok_by_ai}


def _run_summary(session: Session, run: Run) -> dict:
    counts = _response_counts(session, run.id)
    total = sum(counts["by_ai"].values())
    ok = sum(counts["ok_by_ai"].values())
    return {
        "id": run.id,
        "month": run.month,
        "label": run.label,
        "status": run.status,
        "collector_modes": run.collector_modes,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "ended_at": run.ended_at.isoformat() if run.ended_at else None,
        "responses": total,
        "ok": ok,
    }


# ---- writes (T-020) --------------------------------------------------------


ALLOWED_MODES = {"assisted", "agent", "automatic"}


class RunCreate(BaseModel):
    month: str = Field(pattern=r"^\d{4}-\d{2}$")
    label: str = ""
    question_ids: list[str] = Field(..., min_length=1)
    modes: dict[str, str] = Field(..., min_length=1)
    attempts: dict[str, int] | None = None


class AssistedCapture(BaseModel):
    ai_id: str
    status: str | None = None
    status_reason: str = ""


class AgentImport(BaseModel):
    folder: str = Field(..., min_length=1)


@router.post("/runs", status_code=201)
def create_run(body: RunCreate, controller: Any = Depends(get_controller)) -> dict:
    for ai, mode in body.modes.items():
        if mode not in ALLOWED_MODES:
            raise HTTPException(status_code=422, detail=f"unknown mode {mode!r} for {ai}")
    try:
        run_id = controller.create_run(
            month=body.month, label=body.label, question_ids=body.question_ids,
            modes=body.modes, attempts=body.attempts,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return {"id": run_id}


@router.post("/runs/{run_id}/start")
def start_run(run_id: int, ais: list[str] | None = None,
              controller: Any = Depends(get_controller)) -> dict:
    try:
        controller.start_automatic(run_id, ais)
    except RuntimeError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    return {"ok": True}


@router.post("/runs/{run_id}/stop")
def stop_run(run_id: int, controller: Any = Depends(get_controller)) -> dict:
    controller.stop(run_id)
    return {"ok": True}


@router.post("/runs/{run_id}/assisted/open")
def assisted_open(run_id: int, ai_id: str, controller: Any = Depends(get_controller)) -> dict:
    item = controller.assisted_open(run_id, ai_id)
    if item is None:
        return {"item": None}
    return {"item": _item_dict(item)}


@router.post("/runs/{run_id}/assisted/capture")
def assisted_capture(run_id: int, body: AssistedCapture,
                     controller: Any = Depends(get_controller)) -> dict:
    try:
        item = controller.assisted_capture(run_id, body.ai_id, status=body.status,
                                           reason=body.status_reason)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return {"item": _item_dict(item)}


@router.post("/runs/{run_id}/finish")
def finish_run(run_id: int, force: bool = False,
               controller: Any = Depends(get_controller),
               session: Session = Depends(db)) -> dict:
    """Finish a run. Blocks with 409 when the validator finds problems, unless force=true."""
    from backend.validator import validate_run

    problems = [p.asdict() for p in validate_run(session, run_id)]
    if problems and not force:
        raise HTTPException(status_code=409, detail={
            "message": "validation failed; pass force=true to finish anyway",
            "problems": problems,
        })
    try:
        result = controller.finish(run_id)
    except RuntimeError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return {**result, "problems": problems}


@router.post("/runs/{run_id}/validate")
def validate(run_id: int, session: Session = Depends(db)) -> dict:
    """Run the pre-finish validator without side effects."""
    from backend.validator import validate_run

    problems = [p.asdict() for p in validate_run(session, run_id)]
    return {"ok": not problems, "problems": problems}


@router.post("/runs/{run_id}/import-agent")
def import_agent(run_id: int, body: AgentImport, request: Request,
                 session: Session = Depends(db)) -> dict:
    """Import a folder that a separate AI agent filled per docs/reference/AGENT_PROMPT.md."""
    from backend.importer import import_run

    run = session.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="run not found")
    folder = Path(body.folder)
    if not folder.is_dir():
        raise HTTPException(status_code=400, detail=f"not a directory: {body.folder}")
    try:
        import_run(folder, session, run=run)
    except Exception as e:  # noqa: BLE001 - surface the validation error to the user
        raise HTTPException(status_code=400, detail=f"{type(e).__name__}: {e}"[:300]) from e
    session.commit()
    return _run_summary(session, run)


def _item_dict(item) -> dict:
    return {"key": item.key, "ai_id": item.ai_id, "question_id": item.question_id,
            "question_text": item.question_text, "attempt": item.attempt}
