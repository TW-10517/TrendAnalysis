"""Questions endpoints (T-014 → T-021 Questions screen)."""
from __future__ import annotations

import csv
import io
import re

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response as FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.models import Question, QuestionVersion, utcnow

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


# ---- T-021: managing the question bank. Wording changes always add a version; nothing is deleted,
# so earlier months keep the exact text they asked. -------------------------------------------------
GROUPS = ("A", "B", "C", "D")
PREFIX = {"A": "Q", "B": "Q", "C": "N", "D": "D"}
TAG = re.compile(r"^[a-z0-9_]{1,40}$")


class NewQuestion(BaseModel):
    group: str
    text: str = Field(min_length=2, max_length=500)
    tags: list[str] = []
    id: str | None = Field(default=None, pattern=r"^[A-Z]{1,2}\d{2,3}$")


class TextChange(BaseModel):
    text: str = Field(min_length=2, max_length=500)
    reason: str = ""
    minor: bool = False  # typo / punctuation: same wording for month comparisons


class QuestionPatch(BaseModel):
    tags: list[str] | None = None
    active: bool | None = None


class Order(BaseModel):
    ids: list[str]


class CsvBody(BaseModel):
    csv: str


def _check(group: str, tags: list[str]) -> list[str]:
    if group not in GROUPS:
        raise HTTPException(status_code=400, detail=f"group must be one of {', '.join(GROUPS)}")
    bad = [t for t in tags if not TAG.match(t)]
    if bad:
        raise HTTPException(status_code=400, detail=f"tags use lowercase letters, digits and _ only: {bad}")
    return sorted(set(tags))


def _next_id(session: Session, group: str) -> str:
    prefix = PREFIX[group]
    nums = [int(m.group(1)) for i in session.scalars(select(Question.id)) if (m := re.fullmatch(prefix + r"(\d+)", i))]
    return f"{prefix}{(max(nums) if nums else 0) + 1:02d}"


def _add_version(session: Session, q: Question, text: str, reason: str, minor: bool) -> QuestionVersion:
    text = text.strip()
    current = q.versions[-1] if q.versions else None
    if current and current.text == text:
        raise HTTPException(status_code=400, detail="the text is unchanged")
    if current and not minor and not reason.strip():
        raise HTTPException(status_code=400, detail="say why the wording changed (it starts a new comparison series)")
    now = utcnow()
    if current:
        current.valid_to = now
    v = QuestionVersion(question_id=q.id, version=(current.version + 1) if current else 1, text=text,
                        minor=bool(current) and minor, change_reason=reason.strip(), valid_from=now)
    session.add(v)
    q.versions.append(v)
    return v


@router.post("/questions", status_code=201)
def create_question(body: NewQuestion, session: Session = Depends(db)) -> dict:
    tags = _check(body.group, body.tags)
    qid = body.id or _next_id(session, body.group)
    if session.get(Question, qid):
        raise HTTPException(status_code=409, detail=f"{qid} already exists")
    order = (session.scalar(select(func.max(Question.display_order))) or 0) + 1
    q = Question(id=qid, group=body.group, tags=tags, active=True, display_order=order)
    session.add(q)
    _add_version(session, q, body.text, "created", False)
    session.flush()
    return get_question(qid, session)


@router.put("/questions/{question_id}/text")
def change_text(question_id: str, body: TextChange, session: Session = Depends(db)) -> dict:
    q = session.get(Question, question_id)
    if q is None:
        raise HTTPException(status_code=404, detail="question not found")
    _add_version(session, q, body.text, body.reason, body.minor)
    session.flush()
    return get_question(question_id, session)


@router.patch("/questions/{question_id}")
def patch_question(question_id: str, body: QuestionPatch, session: Session = Depends(db)) -> dict:
    q = session.get(Question, question_id)
    if q is None:
        raise HTTPException(status_code=404, detail="question not found")
    if body.tags is not None:
        q.tags = _check(q.group, body.tags)
    if body.active is not None:
        q.active = body.active  # retire / restore; history and past answers stay
    session.flush()
    return get_question(question_id, session)


@router.post("/questions/order")
def reorder(body: Order, session: Session = Depends(db)) -> list[dict]:
    qs = {q.id: q for q in session.scalars(select(Question))}
    unknown = [i for i in body.ids if i not in qs]
    if unknown or len(set(body.ids)) != len(body.ids):
        raise HTTPException(status_code=400, detail=f"unknown or repeated questions: {unknown}")
    rest = sorted((q for i, q in qs.items() if i not in body.ids), key=lambda q: q.display_order)
    for n, q in enumerate([qs[i] for i in body.ids] + rest, start=1):
        q.display_order = n
    session.flush()
    return list_questions([], session)


CSV_COLUMNS = ["id", "group", "text", "tags", "active", "version"]


@router.get("/questions-export.csv")
def export_csv(session: Session = Depends(db)) -> FileResponse:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CSV_COLUMNS, quoting=csv.QUOTE_ALL, lineterminator="\r\n")
    w.writeheader()
    for q in list_questions([], session):
        w.writerow({"id": q["id"], "group": q["group"], "text": q["text"], "tags": " ".join(q["tags"]),
                    "active": "yes" if q["active"] else "no", "version": q["version"]})
    return FileResponse(("\ufeff" + buf.getvalue()).encode("utf-8"), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": 'attachment; filename="questions.csv"'})


@router.post("/questions-import")
def import_csv(body: CsvBody, session: Session = Depends(db)) -> dict:
    """Add new questions and change wording from a CSV (id, group, text, tags, active).
    A changed text becomes a new version with the reason 'CSV import'. Rows are all checked first."""
    rows = list(csv.DictReader(io.StringIO(body.csv.lstrip("\ufeff"))))
    if not rows or not {"group", "text"} <= set(rows[0]):
        raise HTTPException(status_code=400, detail="the CSV needs at least the columns group and text")
    plan = []
    for n, r in enumerate(rows, start=2):
        group, text = (r.get("group") or "").strip().upper(), (r.get("text") or "").strip()
        tags = [t for t in re.split(r"[ ,;]+", r.get("tags") or "") if t]
        try:
            tags = _check(group, tags)
        except HTTPException as e:
            raise HTTPException(status_code=400, detail=f"line {n}: {e.detail}") from e
        if len(text) < 2:
            raise HTTPException(status_code=400, detail=f"line {n}: text is empty")
        plan.append(((r.get("id") or "").strip(), group, text, tags, (r.get("active") or "yes").strip().lower() not in ("no", "false", "0")))
    added, changed = [], []
    for qid, group, text, tags, active in plan:
        q = session.get(Question, qid) if qid else None
        if q is None:
            created = create_question(NewQuestion(group=group, text=text, tags=tags, id=qid or None), session)
            added.append(created["id"])
            continue
        if q.group != group:
            raise HTTPException(status_code=400, detail=f"{qid}: the group cannot change ({q.group} → {group})")
        if q.versions[-1].text != text:
            _add_version(session, q, text, "CSV import", False)
            changed.append(qid)
        q.tags, q.active = tags, active
    session.flush()
    return {"added": added, "changed": changed}
