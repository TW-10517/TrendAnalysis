"""Site observation endpoints (T-014 → T-024 Site actions screen)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.models import Override, Site, SiteObservation
from backend.reporting import latest_per_url

from .deps import db
from .filters import Filters, apply_to_site_observations, common_filters

router = APIRouter(tags=["sites"])


@router.get("/sites")
def list_site_observations(
    limit: int = 100,
    offset: int = 0,
    queue: str | None = Query(None),
    f: Filters = Depends(common_filters),
    session: Session = Depends(db),
) -> dict:
    stmt = (
        select(SiteObservation)
        .order_by(SiteObservation.priority.asc(), SiteObservation.citation_count.desc())
    )
    stmt = apply_to_site_observations(stmt, f, session)
    actions = _actions(session)
    rows = latest_per_url(session.scalars(stmt))
    if queue == "review":  # pages the survey could not read or classify: a person checks them
        rows = [o for o in rows if o.site_category == "needs_checking" or o.fetch_status != "ok"]
    return {
        "total": len(rows),  # full count across pages
        "items": [_to_dict(session, r, actions) for r in rows[offset: offset + limit]],
    }


@router.get("/sites/driving")
def driving_sites(
    f: Filters = Depends(common_filters),
    session: Session = Depends(db),
) -> list[dict]:
    """Spec list: sites likely driving competitor recommendations — GALLERIA not listed and
    contribution strong or medium; most important first."""
    stmt = (
        select(SiteObservation)
        .where(SiteObservation.contribution.in_(("strong", "medium")), SiteObservation.galleria_listed.is_(False))
        .order_by(SiteObservation.priority.asc(), SiteObservation.consecutive_months.desc(),
                  SiteObservation.citation_count.desc())
    )
    stmt = apply_to_site_observations(stmt, f, session)
    rows = sorted(latest_per_url(session.scalars(stmt)),  # one row per URL and run, as in /sites
                  key=lambda o: (o.priority, -o.consecutive_months, -o.citation_count))
    actions = _actions(session)
    return [_to_dict(session, r, actions) for r in rows]


ACTION_STATUSES = ("todo", "in_progress", "done", "wont_do")


def _actions(session: Session) -> dict[str, dict]:
    """Owner / status / note per site: a decision record kept beside the frozen observations."""
    out: dict[str, dict] = {}
    for o in session.scalars(select(Override).where(Override.target == "site_action")):
        out.setdefault(o.natural_key.removeprefix("site:"), {})[o.field] = o.value.get("v")
    return out


class SiteAction(BaseModel):
    url: str
    owner: str | None = None
    status: str | None = None
    note: str | None = None


@router.put("/sites/action")
def set_action(body: SiteAction, session: Session = Depends(db)) -> dict:
    if session.get(Site, body.url) is None:
        raise HTTPException(status_code=404, detail="unknown site")
    if body.status is not None and body.status not in ACTION_STATUSES:
        raise HTTPException(status_code=400, detail=f"status must be one of {', '.join(ACTION_STATUSES)}")
    for fld in ("owner", "status", "note"):
        value = getattr(body, fld)
        if value is None:
            continue
        row = session.scalar(select(Override).where(Override.target == "site_action",
                                                     Override.natural_key == f"site:{body.url}", Override.field == fld))
        if row is None:
            session.add(Override(target="site_action", natural_key=f"site:{body.url}", field=fld, value={"v": value[:500]}))
        else:
            row.value = {"v": value[:500]}
    session.flush()
    return _actions(session).get(body.url, {})


def _to_dict(session: Session, o: SiteObservation, actions: dict[str, dict] | None = None) -> dict:
    site = session.get(Site, o.url_canonical)
    act = (actions if actions is not None else _actions(session)).get(o.url_canonical, {})
    return {
        "id": o.id,
        "owner": act.get("owner", ""),
        "action_status": act.get("status", "todo"),
        "note": act.get("note", ""),
        "matched_competitors": o.matched_competitors,
        "url_canonical": o.url_canonical,
        "domain": site.domain if site else "",
        "operator": site.operator if site else "",
        "run_id": o.run_id,
        "site_category": o.site_category,
        "category_reason": o.category_reason,
        "affiliate_networks": o.affiliate_networks,
        "galleria_listed": o.galleria_listed,
        "galleria_position": o.galleria_position,
        "galleria_models": o.galleria_models,
        "competitors_listed": o.competitors_listed,
        "last_updated": o.last_updated,
        "contribution": o.contribution,
        "next_action": o.next_action,
        "priority": o.priority,
        "consecutive_months": o.consecutive_months,
        "citation_count": o.citation_count,
        "fetch_status": o.fetch_status,
    }
