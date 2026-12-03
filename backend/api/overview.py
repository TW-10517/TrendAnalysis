"""T-019: everything the Overview screen shows, computed in one place so the numbers match
the KPI API and the monthly report."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import replace
from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from analysis import kpis as kpi_engine
from backend.models import AITarget, Brand, QuestionVersion, Run
from backend.reporting import risks

from .deps import db
from .filters import Filters, common_filters
from .kpis import _rows

router = APIRouter(tags=["overview"])

OWN_FAMILY = "GALLERIA / Dospara / Thirdwave"
MOUSE_FAMILY = "Mouse (G-Tune, NEXTGEAR, DAIV)"
# Sub-brands counted with their maker, so a maker is not split across several bars.
FAMILY = {name: MOUSE_FAMILY for name in ("マウスコンピューター", "G-Tune", "NEXTGEAR", "DAIV")}


def _family(name: str, groups: dict[str, str]) -> str:
    if groups.get(name) in ("own", "own_related"):
        return OWN_FAMILY
    return FAMILY.get(name, name)


def brand_families(rows: list[dict], groups: dict[str, str]) -> list[dict]:
    """Answers (A/B, collected) naming each maker family; one count per answer."""
    counts = Counter(f for r in rows for f in {_family(b, groups) for b in r["brands"]})
    return [{"family": f, "answers": n, "own": f == OWN_FAMILY, "rank": rank}
            for rank, (f, n) in enumerate(counts.most_common(), start=1)]


def heatmap(rows: list[dict]) -> list[dict]:
    """Group B: GALLERIA's best rank per question and AI over attempts.
    rank None + named True = mentioned without a ranking; named False = not mentioned."""
    cells: dict[str, dict[str, dict]] = defaultdict(dict)
    for r in rows:
        if r["group"] != "B":
            continue
        c = cells[r["question_id"]].setdefault(r["ai_id"], {"rank": None, "named": False, "answers": 0})
        c["answers"] += 1
        if r["galleria_score"] != 0:
            c["named"] = True
            if r["galleria_rank"] and (c["rank"] is None or r["galleria_rank"] < c["rank"]):
                c["rank"] = r["galleria_rank"]
    return [{"question_id": q, "cells": v} for q, v in sorted(cells.items())]


def own_citations(rows: list[dict]) -> list[dict]:
    """Per AI: answers citing dospara.co.jp / galleria.net, and how many of them name GALLERIA."""
    out: dict[str, dict] = {}
    for r in rows:
        if r["own_domain_cited"]:
            e = out.setdefault(r["ai_id"], {"ai_id": r["ai_id"], "citing": 0, "named": 0})
            e["citing"] += 1
            e["named"] += r["galleria_score"] != 0
    return sorted(out.values(), key=lambda e: e["ai_id"])


def _iso(t: datetime | None) -> str | None:
    return t.isoformat() if t else None


@router.get("/overview")
def overview(f: Filters = Depends(common_filters), session: Session = Depends(db)) -> dict:
    months = sorted(set(session.scalars(select(Run.month))), reverse=True)
    if not months:
        return {"empty": True, "months": []}
    if not f.months:
        f = replace(f, months=[months[0]])
    current = _rows(session, replace(f, compare_month=None))
    ab = kpi_engine.collected([r for r in current if r["group"] in ("A", "B")])
    k = kpi_engine.kpis(current)
    diff = None
    if f.compare_month:
        earlier = kpi_engine.kpis(_rows(session, replace(f, months=[f.compare_month], compare_month=None)))
        diff = kpi_engine.compare(earlier, k)

    groups = {b.name: b.group for b in session.scalars(select(Brand))}
    families = brand_families(ab, groups)
    own = next((e for e in families if e["own"]), None)
    cites = own_citations(ab)
    runs = session.scalars(select(Run).where(Run.month.in_(f.months)).order_by(Run.id))
    # Ordered by version, so the latest wording wins.
    questions = {qv.question_id: qv.text
                 for qv in session.scalars(select(QuestionVersion).order_by(QuestionVersion.version))}
    return {
        "empty": False,
        "months": months,
        "month": f.months[0],
        "compare_month": f.compare_month,
        "runs": [{"id": r.id, "label": r.label, "started_at": _iso(r.started_at), "ended_at": _iso(r.ended_at)}
                 for r in runs],
        "n_rows": len(current),
        "n_collected": k["n_collected"],
        "kpis": k,
        "diff": diff,
        "own_cited_named": {"k": sum(e["named"] for e in cites), "n": sum(e["citing"] for e in cites)},
        "own_family_rank": {"rank": own["rank"] if own else None, "answers": own["answers"] if own else 0,
                            "leader": families[0] if families else None},
        "by_ai": [{"ai_id": a, "n": v["n_collected"], "mention_rate": v["mention_rate"],
                   "first_place_rate": v["first_place_rate"]}
                  for a, v in kpi_engine.breakdown(current, "ai_id").items()],
        "brand_families": families[:8],
        "heatmap": heatmap(ab),
        "own_citations": cites,
        "risks": risks(session, ab, k),
        "ai_names": {a.id: a.name for a in session.scalars(select(AITarget))},
        "question_text": questions,
    }


@router.get("/heatmap")
def heatmap_grid(f: Filters = Depends(common_filters), session: Session = Depends(db)) -> dict:
    """T-023: AI × question for groups A–C. Per cell: mean GALLERIA and own-group score over
    collected attempts, best ranks, and the answers behind it so a cell can open them."""
    months = sorted(set(session.scalars(select(Run.month))), reverse=True)
    if not months:
        return {"months": [], "month": None, "rows": [], "ais": []}
    if not f.months:
        f = replace(f, months=[months[0]])
    rows = _rows(session, replace(f, compare_month=None))
    cells: dict[str, dict[str, dict]] = defaultdict(dict)
    for r in rows:
        if r["group"] not in ("A", "B", "C"):
            continue
        c = cells[r["question_id"]].setdefault(r["ai_id"], {"galleria": [], "own_group": [], "rank": None,
                                                              "response_ids": [], "statuses": []})
        c["response_ids"].append(r["response_id"])
        c["statuses"].append(r["status"])
        if r["status"] != "ok":
            continue
        c["galleria"].append(r["galleria_score"])
        c["own_group"].append(r["own_group_score"])
        if r["galleria_rank"] and (c["rank"] is None or r["galleria_rank"] < c["rank"]):
            c["rank"] = r["galleria_rank"]

    def mean(xs):
        return round(sum(xs) / len(xs), 2) if xs else None

    groups = {q: g for q, g in ((r["question_id"], r["group"]) for r in rows)}
    texts = {qv.question_id: qv.text for qv in session.scalars(select(QuestionVersion).order_by(QuestionVersion.version))}
    out = [{"question_id": q, "group": groups[q], "text": texts.get(q, ""),
            "cells": {ai: {"galleria": mean(c["galleria"]), "own_group": mean(c["own_group"]), "rank": c["rank"],
                           "collected": len(c["galleria"]), "answers": len(c["response_ids"]),
                           "response_ids": c["response_ids"], "statuses": sorted(set(c["statuses"]))}
                      for ai, c in sorted(ais.items())}}
           for q, ais in sorted(cells.items(), key=lambda kv: (groups[kv[0]], kv[0]))]
    return {"months": months, "month": f.months[0], "rows": out,
            "ais": sorted({ai for row in out for ai in row["cells"]}),
            "ai_names": {a.id: a.name for a in session.scalars(select(AITarget))}}
