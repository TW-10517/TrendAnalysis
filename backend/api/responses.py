"""Responses endpoints (T-014 → T-022 Response explorer)."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from analysis import kpis as kpi_engine
from backend import config
from backend.models import (
    AnalysisRun,
    Brand,
    BrandMention,
    Citation,
    Question,
    QuestionVersion,
    Response,
    ResponseLabel,
)

from .deps import db
from .filters import Filters, apply_to_responses, common_filters

router = APIRouter(tags=["responses"])


QUEUES = ("not_shown", "not_collected", "needs_review", "unknown_brands")


def _queue(stmt, queue: str | None):
    """Review queues (T-022): answers a person should look at."""
    if queue == "not_shown":
        return stmt.where(Response.status == "not_shown")
    if queue == "not_collected":
        return stmt.where(Response.status.not_in(("ok", "not_shown")))
    if queue == "needs_review":
        return stmt.where(Response.id.in_(select(ResponseLabel.response_id).where(ResponseLabel.needs_review.is_(True))))
    if queue == "unknown_brands":
        unapproved = select(Brand.name).where(Brand.approved.is_(False))
        return stmt.where(Response.id.in_(select(BrandMention.response_id).where(BrandMention.brand.in_(unapproved))))
    return stmt


def _latest_label(session: Session, response_id: int) -> ResponseLabel | None:
    return session.scalars(
        select(ResponseLabel).where(ResponseLabel.response_id == response_id)
        .order_by(ResponseLabel.analysis_run_id.desc()).limit(1)
    ).first()


@router.get("/responses")
def list_responses(
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    queue: str | None = Query(None),
    f: Filters = Depends(common_filters),
    session: Session = Depends(db),
) -> dict:
    if queue and queue not in QUEUES:
        raise HTTPException(status_code=400, detail=f"queue must be one of {', '.join(QUEUES)}")
    base = _queue(apply_to_responses(select(Response), f, session), queue)
    total = session.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = session.scalars(base.order_by(Response.run_id.desc(), Response.ai_id, Response.id)
                           .limit(limit).offset(offset)).all()
    ov = kpi_engine._overrides(session)
    items = []
    for r in rows:
        lab = _latest_label(session, r.id)
        row = _response_summary(session, r)
        row.update({"interpretation": lab.interpretation if lab else None,
                    "galleria_score": lab.galleria_score if lab else None,
                    "own_group_score": lab.own_group_score if lab else None,
                    "galleria_rank": lab.galleria_rank if lab else None,
                    "sentiment": lab.sentiment if lab else None,
                    "needs_review": lab.needs_review if lab else False})
        items.append(kpi_engine.apply_overrides(row, r.id, ov))
    return {"total": int(total), "limit": limit, "offset": offset, "items": items}


@router.get("/responses/{response_id}")
def get_response(response_id: int, session: Session = Depends(db)) -> dict | None:
    r = session.get(Response, response_id)
    if r is None:
        raise HTTPException(status_code=404, detail="response not found")
    citations = session.scalars(
        select(Citation).where(Citation.response_id == response_id).order_by(Citation.position)
    ).all()
    label = _latest_label(session, response_id)
    mentions = session.scalars(
        select(BrandMention).where(BrandMention.response_id == response_id)
    ).all() if label is None else session.scalars(
        select(BrandMention).where(
            BrandMention.response_id == response_id,
            BrandMention.analysis_run_id == label.analysis_run_id,
        )
    ).all()
    return {
        **_response_summary(session, r),
        "text": r.text,
        "citations": [
            {
                "position": c.position,
                "url_canonical": c.url_canonical,
                "url_raw": c.url_raw,
                "domain": c.domain,
                "title": c.title,
                "placement": c.placement,
                "citation_type": c.citation_type,
                "special": c.special,
            }
            for c in citations
        ],
        "label": {
            "interpretation": label.interpretation,
            "galleria_score": label.galleria_score,
            "own_group_score": label.own_group_score,
            "galleria_rank": label.galleria_rank,
            "reasons": label.reasons,
            "specs": label.specs,
            "own_domain_cited": label.own_domain_cited,
            "sentiment": label.sentiment,
            "needs_review": label.needs_review,
        } if label else None,
        "brands": [
            {"brand": m.brand, "rank": m.rank, "recommended": m.recommended,
             "score": m.score, "products": m.products}
            for m in mentions
        ],
        # corrections a person made; they win over the analyser everywhere (KPIs, exports, report)
        "overrides": {fld: v for (key, fld), v in kpi_engine._overrides(session).items() if key == f"response:{r.id}"},
        # words to highlight in the answer: every alias of the brands found in it
        "highlights": sorted({a for b in session.scalars(select(Brand).where(Brand.name.in_([m.brand for m in mentions])))
                              for a in [b.name, *(b.aliases or [])] if len(a) > 1}, key=len, reverse=True),
        "status_reason": r.status_reason,
        "model_name": r.model_name,
        "has_screenshot": bool(r.screenshot_path) and Path(r.screenshot_path).is_file(),
    }


@router.get("/responses/{response_id}/screenshot")
def screenshot(response_id: int, request: Request, session: Session = Depends(db)) -> FileResponse:
    """The page as captured (PNG). Saved HTML is never served: it is the AI's page, not ours to render."""
    r = session.get(Response, response_id)
    root = Path(getattr(request.app.state, "runs_dir", None) or config.RUNS_DIR).resolve()
    path = Path(r.screenshot_path).resolve() if r and r.screenshot_path else None
    if path is None or path.suffix.lower() != ".png" or root not in path.parents or not path.is_file():
        raise HTTPException(status_code=404, detail="no screenshot for this answer")
    return FileResponse(path, media_type="image/png")


def _response_summary(session: Session, r: Response) -> dict:
    qv = session.get(QuestionVersion, r.question_version_id)
    q = session.get(Question, qv.question_id) if qv else None
    return {
        "id": r.id,
        "run_id": r.run_id,
        "ai_id": r.ai_id,
        "question_id": q.id if q else None,
        "question_group": q.group if q else None,
        "question_text": qv.text if qv else "",
        "attempt": r.attempt,
        "status": r.status,
        "collector_mode": r.collector_mode,
        "collected_at": r.collected_at.isoformat() if r.collected_at else None,
    }
