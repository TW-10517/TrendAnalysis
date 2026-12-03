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


@router.get("/citations/summary")
def citation_summary(f: Filters = Depends(common_filters), session: Session = Depends(db)) -> dict:
    """T-024: the spec's citation analysis for the selected month and filters — top URLs, types,
    site categories, own domain cited but GALLERIA not named (per AI), and new / dropped URLs
    against the compare month (or the previous month), with the same AI and question filters."""
    from collections import Counter
    from dataclasses import replace

    from analysis import kpis as kpi_engine
    from backend.models import Run
    from backend.reporting import latest_observations

    from .kpis import _rows

    months = sorted(set(session.scalars(select(Run.month))), reverse=True)
    if not months:
        return {"months": [], "month": None}
    month = f.months[0] if f.months else months[0]
    prev = f.compare_month or next((m for m in months if m < month), None)
    cur = kpi_engine.collected(_rows(session, replace(f, months=[month], compare_month=None)))
    before = kpi_engine.collected(_rows(session, replace(f, months=[prev], compare_month=None))) if prev else []
    urls = lambda rows: {c["url"] for r in rows for c in r["citations"] if c["url"]}  # noqa: E731
    now, then = urls(cur), urls(before)
    runs = session.scalars(select(Run.id).where(Run.month == month)).all()
    obs = [o for rid in runs for o in latest_observations(session, rid)]
    return {
        "months": months, "month": month, "compare_month": prev,
        "n_answers": len(cur),
        "answers_with_citations": sum(1 for r in cur if any(c["url"] for c in r["citations"])),
        "top_urls": kpi_engine.top_urls(cur, limit=20),
        "top_domains": kpi_engine.top_domains(cur, limit=10),
        "by_citation_type": dict(Counter(c["type"] or "unknown" for r in cur for c in r["citations"] if c["url"])),
        "by_site_category": dict(Counter(o.site_category for o in obs)),
        "cited_not_named": [{"response_id": r["response_id"], "ai_id": r["ai_id"], "question_id": r["question_id"]}
                            for r in cur if r["own_domain_cited"] and r["galleria_score"] == 0],
        "new_urls": sorted(now - then) if prev else [],
        "dropped_urls": sorted(then - now),
    }
