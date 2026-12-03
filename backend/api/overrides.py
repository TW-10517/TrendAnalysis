"""Corrections (T-015).

Overrides are keyed by a natural key (e.g. "response:123") and a field name,
so re-labelling keeps every correction applied — the analysis_run id does
not appear in the key. Overrides never mutate the append-only label row;
they are read back by `analysis/kpis.dataset` and applied on top.
"""
from __future__ import annotations

from typing import Any

from analysis import kpis as kpi_engine
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.models import Override, Response

from .deps import db

router = APIRouter(tags=["overrides"])

# What a correction may change. Every field here is read by analysis/kpis.
ALLOWED_RESPONSE_FIELDS = {
    "interpretation", "galleria_score", "own_group_score", "sentiment",
}


class OverrideIn(BaseModel):
    target: str  # response_label / brand_mention / site_observation / brand_approval
    natural_key: str
    field: str
    value: Any
    author: str = ""


@router.get("/overrides")
def list_overrides(session: Session = Depends(db)) -> list[dict]:
    rows = session.scalars(select(Override).order_by(Override.created_at.desc())).all()
    return [_dict(o) for o in rows]


@router.post("/overrides", status_code=201)
def create_override(body: OverrideIn, session: Session = Depends(db)) -> dict:
    if body.target == "response_label" and body.field not in ALLOWED_RESPONSE_FIELDS:
        raise HTTPException(
            status_code=400,
            detail=f"response_label field must be one of {sorted(ALLOWED_RESPONSE_FIELDS)}",
        )
    if body.target == "response_label":
        prefix, _, rid = body.natural_key.partition(":")
        if prefix != "response" or not rid.isdigit() or session.get(Response, int(rid)) is None:
            raise HTTPException(status_code=400, detail="natural_key must be response:<id> of an existing answer")
        try:
            kpi_engine.validate_override(body.field, body.value)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

    # Replace the existing override for the same natural_key + field (overrides are
    # a decision record, not append-only history).
    existing = session.scalar(
        select(Override).where(
            Override.target == body.target,
            Override.natural_key == body.natural_key,
            Override.field == body.field,
        )
    )
    if existing is not None:
        existing.value = {"v": body.value}
        existing.author = body.author
        session.flush()
        return _dict(existing)

    row = Override(
        target=body.target,
        natural_key=body.natural_key,
        field=body.field,
        value={"v": body.value},
        author=body.author,
    )
    session.add(row)
    session.flush()
    return _dict(row)


def _dict(o: Override) -> dict:
    return {
        "id": o.id,
        "target": o.target,
        "natural_key": o.natural_key,
        "field": o.field,
        "value": o.value.get("v") if isinstance(o.value, dict) else o.value,
        "author": o.author,
        "created_at": o.created_at.isoformat() if o.created_at else None,
    }
