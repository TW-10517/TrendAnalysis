"""Questions endpoints (T-014 → T-021 Questions screen).

Read-only in T-014; write endpoints land here with T-021. A text change
creates a new QuestionVersion (and closes the previous one); `minor=True`
is a typo fix that overwrites the latest version's text in place.
"""
from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.models import Question, QuestionVersion, utcnow

from .deps import db

router = APIRouter(tags=["questions"])

ID_RE = re.compile(r"^[A-Z]{1,3}\d{2,3}$")


def _serialise(q: Question) -> dict:
    versions = sorted(q.versions, key=lambda v: v.version)
    latest = versions[-1] if versions else None
    return {
        "id": q.id,
        "group": q.group,
        "tags": list(q.tags or []),
        "active": q.active,
        "display_order": q.display_order,
        "text": latest.text if latest else "",
        "version": latest.version if latest else 0,
        "versions": len(versions),
    }


@router.get("/questions")
def list_questions(
    group: list[str] = Query(default=[]),
    session: Session = Depends(db),
) -> list[dict]:
    stmt = select(Question).order_by(Question.display_order)
    if group:
        stmt = stmt.where(Question.group.in_(group))
    return [_serialise(q) for q in session.scalars(stmt)]


@router.get("/questions/{question_id}")
def get_question(question_id: str, session: Session = Depends(db)) -> dict:
    q = session.get(Question, question_id)
    if q is None:
        raise HTTPException(status_code=404, detail="question not found")
    versions = sorted(q.versions, key=lambda v: v.version)
    return {
        "id": q.id,
        "group": q.group,
        "tags": list(q.tags or []),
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


class QuestionCreate(BaseModel):
    id: str = Field(..., max_length=10)
    group: str = Field(..., pattern=r"^[A-C]$")
    text: str = Field(..., min_length=1, max_length=2000)
    tags: list[str] = Field(default_factory=list)
    display_order: int | None = None


@router.post("/questions", status_code=201)
def create_question(body: QuestionCreate, session: Session = Depends(db)) -> dict:
    if not ID_RE.match(body.id):
        raise HTTPException(status_code=422, detail="id must match [A-Z]{1,3}[0-9]{2,3}")
    if session.get(Question, body.id):
        raise HTTPException(status_code=409, detail=f"question {body.id} already exists")
    display_order = body.display_order
    if display_order is None:
        max_order = session.scalar(select(Question.display_order).order_by(Question.display_order.desc()))
        display_order = (max_order or 0) + 10
    q = Question(id=body.id, group=body.group, tags=body.tags, active=True, display_order=display_order)
    session.add(q)
    session.flush()
    session.add(QuestionVersion(question_id=body.id, version=1, text=body.text,
                                minor=False, change_reason="initial"))
    session.flush()
    session.refresh(q)
    return _serialise(q)


class QuestionPatch(BaseModel):
    text: str | None = None
    tags: list[str] | None = None
    active: bool | None = None
    display_order: int | None = None
    minor: bool = False
    change_reason: str = ""


@router.patch("/questions/{question_id}")
def patch_question(question_id: str, body: QuestionPatch, session: Session = Depends(db)) -> dict:
    q = session.get(Question, question_id)
    if q is None:
        raise HTTPException(status_code=404, detail="question not found")
    if body.tags is not None:
        q.tags = body.tags
    if body.active is not None:
        q.active = body.active
    if body.display_order is not None:
        q.display_order = body.display_order

    if body.text is not None:
        versions = sorted(q.versions, key=lambda v: v.version)
        latest = versions[-1] if versions else None
        if latest is None:
            session.add(QuestionVersion(question_id=q.id, version=1, text=body.text,
                                        minor=False, change_reason=body.change_reason or "initial"))
        elif body.minor:
            latest.text = body.text
            latest.change_reason = body.change_reason or latest.change_reason
            latest.minor = True
        elif latest.text != body.text:
            if not body.change_reason:
                raise HTTPException(status_code=422, detail="change_reason is required for a new version")
            now = utcnow()
            latest.valid_to = now
            session.add(QuestionVersion(
                question_id=q.id, version=latest.version + 1, text=body.text,
                minor=False, change_reason=body.change_reason, valid_from=now,
            ))
    session.flush()
    session.refresh(q)
    return _serialise(q)
