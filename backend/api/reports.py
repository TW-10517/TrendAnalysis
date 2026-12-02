"""Monthly report endpoints (T-017)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response as FastAPIResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend import reporting

from .deps import db

router = APIRouter(prefix="/reports", tags=["reports"])


class SummaryIn(BaseModel):
    text: str


@router.get("/{run_id}")
def get_report(
    run_id: int,
    compare: int | None = Query(default=None),
    session: Session = Depends(db),
) -> dict:
    try:
        bundle = reporting.build_bundle(session, run_id, compare_run_id=compare)
    except ValueError:
        raise HTTPException(status_code=404, detail="run not found")
    return {
        "run_id": bundle.run_id,
        "month": bundle.month,
        "generated_at": bundle.generated_at,
        "analyser": bundle.analyser,
        "summary": bundle.summary,
        "items": bundle.items,
    }


@router.post("/{run_id}/summary/draft")
def draft_summary(run_id: int, session: Session = Depends(db)) -> dict:
    """Return a suggested summary from the numbers. Does not save."""
    try:
        bundle = reporting.build_bundle(session, run_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="run not found")
    return {"text": reporting.draft_summary_from_numbers(bundle)}


@router.put("/{run_id}/summary", status_code=200)
def put_summary(run_id: int, body: SummaryIn, session: Session = Depends(db)) -> dict:
    reporting.save_summary(session, run_id, body.text)
    return {"text": body.text}


@router.get("/{run_id}/pdf")
def get_pdf(run_id: int, session: Session = Depends(db)) -> FastAPIResponse:
    try:
        bundle = reporting.build_bundle(session, run_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="run not found")
    data = reporting.render_pdf(bundle)
    return FastAPIResponse(
        content=data, media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="report_{bundle.month}.pdf"'},
    )


@router.get("/{run_id}/pptx")
def get_pptx(run_id: int, session: Session = Depends(db)) -> FastAPIResponse:
    try:
        bundle = reporting.build_bundle(session, run_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="run not found")
    data = reporting.render_pptx(bundle)
    return FastAPIResponse(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        headers={"Content-Disposition": f'attachment; filename="report_{bundle.month}.pptx"'},
    )
