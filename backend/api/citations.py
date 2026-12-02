"""Citation endpoints (T-014 → T-024 Citations screen)."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.models import Citation, Response

from .deps import db
from .filters import Filters, apply_to_citations, common_filters

router = APIRouter(tags=["citations"])


@router.get("/citations/top")
def top_urls(
    limit: int = 20,
    f: Filters = Depends(common_filters),
    session: Session = Depends(db),
) -> list[dict]:
    stmt = (
        select(
            Citation.url_canonical,
            Citation.domain,
            func.count().label("n"),
        )
        .where(Citation.url_canonical != "")
        .group_by(Citation.url_canonical, Citation.domain)
        .order_by(func.count().desc(), Citation.url_canonical)
        .limit(limit)
    )
    stmt = apply_to_citations(stmt, f, session)
    return [
        {"url_canonical": u, "domain": d, "count": int(n)}
        for u, d, n in session.execute(stmt).all()
    ]


@router.get("/citations/types")
def citation_types(
    f: Filters = Depends(common_filters),
    session: Session = Depends(db),
) -> dict:
    stmt = (
        select(Citation.citation_type, func.count())
        .group_by(Citation.citation_type)
    )
    stmt = apply_to_citations(stmt, f, session)
    return {t or "unknown": int(n) for t, n in session.execute(stmt).all()}
