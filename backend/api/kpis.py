"""KPI endpoints (T-014 → T-019 Overview, T-023 Heatmap, T-025 Compare, T-026 Competitors)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from analysis import kpis as kpi_engine
from analysis.stability import stability_rows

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
    ok = kpi_engine.collected(rows)
    return {
        "n_rows": len(rows),
        "n_collected": len(ok),
        "kpis": kpi_engine.kpis(ok),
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
    base_rows = kpi_engine.collected(_rows(session, base))
    other_rows = kpi_engine.collected(_rows(session, other))
    return {
        "base": {"months": f.months, "kpis": kpi_engine.kpis(base_rows), "n": len(base_rows)},
        "compare": {"months": [f.compare_month], "kpis": kpi_engine.kpis(other_rows), "n": len(other_rows)},
        "diff": kpi_engine.compare(kpi_engine.kpis(base_rows), kpi_engine.kpis(other_rows)),
    }


@router.get("/kpis/stability")
def stability(
    f: Filters = Depends(common_filters),
    session: Session = Depends(db),
) -> dict:
    """揺れ確認: how often the same (ai, question) returns the same label across attempts."""
    run_ids = f.run_ids(session)
    rows: list[dict] = []
    for rid in run_ids:
        rows.extend(r.asdict() for r in stability_rows(session, rid))
    if f.ai_ids:
        rows = [r for r in rows if r["ai_id"] in f.ai_ids]
    if f.question_ids:
        rows = [r for r in rows if r["question_id"] in f.question_ids]
    total = len(rows)
    disagreed = sum(1 for r in rows if not r["agree"])
    summary = {
        "total_groups": total,
        "disagree_groups": disagreed,
        "agree_rate": {"k": total - disagreed, "n": total,
                       "value": None if total == 0 else round((total - disagreed) / total, 4)},
    }
    return {"rows": rows, "summary": summary}


@router.get("/kpis/breakdown")
def breakdown(
    by: str,
    f: Filters = Depends(common_filters),
    session: Session = Depends(db),
) -> dict:
    if by not in ("ai_id", "question_id", "group"):
        raise HTTPException(status_code=400, detail="by must be ai_id, question_id or group")
    rows = kpi_engine.collected(_rows(session, f))
    return {"by": by, "breakdown": kpi_engine.breakdown(rows, by)}
