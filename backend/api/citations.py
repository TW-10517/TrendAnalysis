"""Citation endpoints (T-014 → T-024 Citations screen)."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.models import Citation, Response  # noqa: F401 - used by diff endpoint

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


@router.get("/citations/diff")
def citations_diff(
    month: str,
    compare_month: str,
    session: Session = Depends(db),
) -> dict:
    """URLs cited in `month` but not in `compare_month` (new) and the reverse (dropped)."""
    from backend.models import Run

    def urls_for(m: str) -> dict[str, tuple[str, int]]:
        run_ids = list(session.scalars(select(Run.id).where(Run.month == m)).all())
        if not run_ids:
            return {}
        rows = session.execute(
            select(Citation.url_canonical, Citation.domain, func.count())
            .join(Response, Response.id == Citation.response_id)
            .where(Response.run_id.in_(run_ids), Citation.url_canonical != "")
            .group_by(Citation.url_canonical, Citation.domain)
        ).all()
        return {u: (d, int(n)) for u, d, n in rows}

    cur = urls_for(month)
    prev = urls_for(compare_month)
    new = [{"url_canonical": u, "domain": cur[u][0], "count": cur[u][1]}
           for u in cur if u not in prev]
    dropped = [{"url_canonical": u, "domain": prev[u][0], "count": prev[u][1]}
               for u in prev if u not in cur]
    new.sort(key=lambda r: (-r["count"], r["url_canonical"]))
    dropped.sort(key=lambda r: (-r["count"], r["url_canonical"]))
    return {"month": month, "compare_month": compare_month, "new": new, "dropped": dropped}
