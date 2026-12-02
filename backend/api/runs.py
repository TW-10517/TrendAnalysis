"""Runs endpoints (T-014 → T-020 Run survey screen)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.models import Response, Run

from .deps import db

router = APIRouter(tags=["runs"])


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
def run_progress(run_id: int, session: Session = Depends(db)) -> dict:
    run = session.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="run not found")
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
    return {
        "run_id": run_id,
        "status": run.status,
        "collector_modes": run.collector_modes,
        "ai_timings": run.ai_timings,
        "responses_by_ai": by_ai,
        "ok_by_ai": ok_by_ai,
    }


def _run_summary(session: Session, run: Run) -> dict:
    total = session.scalar(
        select(func.count()).select_from(Response).where(Response.run_id == run.id)
    ) or 0
    ok = session.scalar(
        select(func.count()).select_from(Response)
        .where(Response.run_id == run.id, Response.status == "ok")
    ) or 0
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
