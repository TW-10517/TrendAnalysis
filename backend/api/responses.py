"""Responses endpoints (T-014 reads; T-022 adds status/needs_review filters + screenshot)."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend import config
from backend.models import (
    AnalysisRun,
    BrandMention,
    Citation,
    Override,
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
    status: list[str] = Query(default=[]),
    needs_review: bool = Query(default=False),
    f: Filters = Depends(common_filters),
    session: Session = Depends(db),
) -> dict:
    base = select(Response).order_by(Response.collected_at.desc())
    base = apply_to_responses(base, f, session)
    count_base = apply_to_responses(select(func.count()).select_from(Response), f, session)
    if status:
        base = base.where(Response.status.in_(status))
        count_base = count_base.where(Response.status.in_(status))
    if needs_review:
        sub = select(ResponseLabel.response_id).where(ResponseLabel.needs_review.is_(True))
        base = base.where(Response.id.in_(sub))
        count_base = count_base.where(Response.id.in_(sub))
    total = session.scalar(count_base) or 0
    rows = session.scalars(base.limit(limit).offset(offset)).all()
    return {
        "total": int(total),
        "limit": limit,
        "offset": offset,
        "items": [_response_summary(session, r) for r in rows],
    }


@router.get("/responses/{response_id}/screenshot")
def response_screenshot(response_id: int, session: Session = Depends(db)) -> FileResponse:
    r = session.get(Response, response_id)
    if r is None:
        raise HTTPException(status_code=404, detail="response not found")
    if not r.screenshot_path:
        raise HTTPException(status_code=404, detail="no screenshot captured")
    path = Path(r.screenshot_path).resolve()
    # Only serve files under RUNS_DIR — guards against stored paths escaping the sandbox.
    runs_root = Path(config.RUNS_DIR).resolve()
    if runs_root not in path.parents or not path.is_file():
        raise HTTPException(status_code=404, detail="screenshot file missing")
    return FileResponse(path, media_type="image/png")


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
        "label": _label_dict(session, response_id, label) if label else None,
        "brands": [
            {"brand": m.brand, "rank": m.rank, "recommended": m.recommended,
             "score": m.score, "products": m.products}
            for m in mentions
        ],
    }


def _label_dict(session: Session, response_id: int, label: ResponseLabel) -> dict:
    """Serialise a label and derive the kit's 判定者 provenance from raw + overrides."""
    base = (label.raw or {}).get("judge") or ("llm" if (label.raw or {}).get("llm_used") else "rules")
    corrected = session.scalar(
        select(func.count()).select_from(Override).where(
            Override.target == "response_label",
            Override.natural_key == f"response:{response_id}",
        )
    ) or 0
    judge = f"{base}→人" if corrected else base
    return {
        "interpretation": label.interpretation,
        "galleria_score": label.galleria_score,
        "own_group_score": label.own_group_score,
        "galleria_rank": label.galleria_rank,
        "reasons": label.reasons,
        "specs": label.specs,
        "own_domain_cited": label.own_domain_cited,
        "sentiment": label.sentiment,
        "needs_review": label.needs_review,
        "misinformation": label.misinformation,
        "judge": judge,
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
