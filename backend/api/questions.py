"""Questions endpoints (T-014 → T-021 Questions screen)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.models import Question, QuestionVersion

from .deps import db

router = APIRouter(tags=["questions"])


@router.get("/questions")
def list_questions(
    group: list[str] = Query(default=[]),
    session: Session = Depends(db),
) -> list[dict]:
    stmt = select(Question).order_by(Question.display_order)
    if group:
        stmt = stmt.where(Question.group.in_(group))
    out = []
    for q in session.scalars(stmt):
        versions = sorted(q.versions, key=lambda v: v.version)
        latest = versions[-1] if versions else None
        out.append({
            "id": q.id,
            "group": q.group,
            "tags": q.tags,
            "active": q.active,
            "display_order": q.display_order,
            "text": latest.text if latest else "",
            "version": latest.version if latest else 0,
            "versions": len(versions),
        })
    return out


@router.get("/questions/{question_id}")
def get_question(question_id: str, session: Session = Depends(db)) -> dict:
    q = session.get(Question, question_id)
    if q is None:
        raise HTTPException(status_code=404, detail="question not found")
    versions = sorted(q.versions, key=lambda v: v.version)
    return {
        "id": q.id,
        "group": q.group,
        "tags": q.tags,
        "active": q.active,
        "display_order": q.display_order,
        "versions": [
            {
                "version": v.version,
                "text": v.text,
                "minor": v.minor,
                "change_reason": v.change_reason,
                "valid_from": v.valid_from.isoformat(),
                "valid_to": v.valid_to.isoformat() if v.valid_to else None,
            }
            for v in versions
        ],
    }
