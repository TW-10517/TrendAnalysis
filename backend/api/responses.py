"""Responses endpoints (T-014 → T-022 Response explorer)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.models import (
    AnalysisRun,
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


@router.get("/responses")
def list_responses(
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    f: Filters = Depends(common_filters),
    session: Session = Depends(db),
) -> dict:
    base = select(Response).order_by(Response.collected_at.desc())
    base = apply_to_responses(base, f, session)
    total = session.scalar(
        apply_to_responses(select(func.count()).select_from(Response), f, session)
    ) or 0
    rows = session.scalars(base.limit(limit).offset(offset)).all()
    return {
        "total": int(total),
        "limit": limit,
        "offset": offset,
        "items": [_response_summary(session, r) for r in rows],
    }


@router.get("/responses/{response_id}")
def get_response(response_id: int, session: Session = Depends(db)) -> dict | None:
    r = session.get(Response, response_id)
    if r is None:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="response not found")
    citations = session.scalars(
        select(Citation).where(Citation.response_id == response_id).order_by(Citation.position)
    ).all()
    # Latest label for this response (by analysis run id).
    label = session.scalars(
        select(ResponseLabel)
        .where(ResponseLabel.response_id == response_id)
        .order_by(ResponseLabel.analysis_run_id.desc())
        .limit(1)
    ).first()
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
    }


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
