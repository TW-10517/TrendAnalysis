"""KPI endpoints (T-014 → T-019 Overview, T-023 Heatmap, T-025 Compare, T-026 Competitors)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from analysis import kpis as kpi_engine

from .deps import db
from .filters import Filters, common_filters

router = APIRouter(tags=["kpis"])


def _rows(session: Session, f: Filters) -> list[dict]:
    """Build the dataset across every run the filters select."""
    run_ids = f.run_ids(session)
    if not run_ids:
        return []
    rows: list[dict] = []
    for rid in run_ids:
        rows.extend(kpi_engine.dataset(
            session, rid,
            ai_ids=f.ai_ids or None,
            groups=f.groups or None,
            question_ids=f.question_ids or None,
        ))
    if f.brands:
        rows = [r for r in rows if any(b in f.brands for b in r["brands"])]
    if f.interpretation:
        rows = [r for r in rows if r["interpretation"] in f.interpretation]
    return rows


@router.get("/kpis")
def get_kpis(
    f: Filters = Depends(common_filters),
    session: Session = Depends(db),
) -> dict:
    rows = _rows(session, f)
    k = kpi_engine.kpis(rows)  # filters to collected A/B answers itself (review P3-4 #5)
    return {
        "n_rows": len(rows),
        "n_collected": k["n_collected"],
        "kpis": k,
    }


@router.get("/kpis/compare")
def compare(
    f: Filters = Depends(common_filters),
    session: Session = Depends(db),
) -> dict:
    if not f.months or not f.compare_month:
        raise HTTPException(status_code=400, detail="months and compare_month are required")
    base = Filters(months=f.months, ai_ids=f.ai_ids, groups=f.groups,
                   question_ids=f.question_ids, brands=f.brands,
                   interpretation=f.interpretation, collector_modes=f.collector_modes)
    other = Filters(months=[f.compare_month], ai_ids=f.ai_ids, groups=f.groups,
                    question_ids=f.question_ids, brands=f.brands,
                    interpretation=f.interpretation, collector_modes=f.collector_modes)
    current = kpi_engine.kpis(_rows(session, base))
    earlier = kpi_engine.kpis(_rows(session, other))
    # change = selected months − compare_month (review P3-4 #11)
    return {
        "base": {"months": f.months, "kpis": current, "n": current["n_collected"]},
        "compare": {"months": [f.compare_month], "kpis": earlier, "n": earlier["n_collected"]},
        "diff": kpi_engine.compare(earlier, current),
    }


@router.get("/kpis/breakdown")
def breakdown(
    by: str,
    f: Filters = Depends(common_filters),
    session: Session = Depends(db),
) -> dict:
    if by not in ("ai_id", "question_id", "group"):
        raise HTTPException(status_code=400, detail="by must be ai_id, question_id or group")
    rows = _rows(session, f)
    return {"by": by, "breakdown": kpi_engine.breakdown(rows, by)}
