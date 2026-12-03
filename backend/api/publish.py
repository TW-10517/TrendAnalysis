"""Published snapshots (T-015).

Publishing freezes a run's KPIs, n and Wilson ranges into a PublishedReport.
A later correction creates a new draft (recomputed on the fly by /api/kpis),
but the published snapshot is immutable — enforced by the append-only
listener on PublishedReport.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from analysis import kpis as kpi_engine
from backend import reporting
from backend.models import AnalysisRun, PublishedReport, Run

from .deps import db

router = APIRouter(tags=["publish"])


class PublishIn(BaseModel):
    compare_run_id: Optional[int] = None
    published_by: str = ""


@router.post("/runs/{run_id}/publish", status_code=201)
def publish(run_id: int, body: PublishIn, session: Session = Depends(db)) -> dict:
    run = session.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="run not found")
    ar = kpi_engine.latest_analysis(session, run_id)
    if ar is None:
        raise HTTPException(status_code=400, detail="no analysis run for this run yet")
    kpis = kpi_engine.kpis(kpi_engine.dataset(session, run_id, ar.id))
    bundle = reporting.build_bundle(session, run_id, compare_run_id=body.compare_run_id)
    payload = {
        "run_id": run_id,
        "analysis_run_id": ar.id,
        "month": run.month,
        "n": kpis["n_collected"],
        "kpis": kpis,
        # the whole report, summary included, is frozen here (REQ-F10, review P3-4 #3)
        "report": reporting.bundle_to_dict(bundle),
    }
    if body.compare_run_id is not None:
        c_run = session.get(Run, body.compare_run_id)
        if c_run is None:
            raise HTTPException(status_code=400, detail="compare_run not found")
        c_ar = kpi_engine.latest_analysis(session, body.compare_run_id)
        c_kpis = kpi_engine.kpis(kpi_engine.dataset(session, body.compare_run_id, c_ar.id if c_ar else None))
        payload["compare"] = {
            "run_id": body.compare_run_id,
            "month": c_run.month,
            "n": c_kpis["n_collected"],
            "kpis": c_kpis,
        }
    report = PublishedReport(
        run_id=run_id,
        analysis_run_id=ar.id,
        compare_run_id=body.compare_run_id,
        payload=payload,
        published_by=body.published_by,
    )
    session.add(report)
    session.flush()
    return _dict(report)


@router.get("/runs/{run_id}/published")
def list_published(run_id: int, session: Session = Depends(db)) -> list[dict]:
    rows = session.scalars(
        select(PublishedReport)
        .where(PublishedReport.run_id == run_id)
        .order_by(PublishedReport.published_at.desc())
    ).all()
    return [_dict(r) for r in rows]


@router.get("/published/{report_id}")
def get_published(report_id: int, session: Session = Depends(db)) -> dict:
    r = session.get(PublishedReport, report_id)
    if r is None:
        raise HTTPException(status_code=404, detail="published report not found")
    return _dict(r)


def _dict(r: PublishedReport) -> dict:
    return {
        "id": r.id,
        "run_id": r.run_id,
        "analysis_run_id": r.analysis_run_id,
        "compare_run_id": r.compare_run_id,
        "published_by": r.published_by,
        "published_at": r.published_at.isoformat() if r.published_at else None,
        "payload": r.payload,
    }
