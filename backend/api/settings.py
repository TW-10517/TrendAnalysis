"""Settings endpoints (T-014 → T-028 Settings screen).

Reads landed in T-014. T-028 adds the writes the Settings screen needs:
upsert a brand (approve unknown ones, change colour / aliases / context),
upsert a domain label, change allowed collector modes per AI, and set
misc values (e.g. the local LLM model).

Settings rows are mutable by design — they are configuration, not survey
data, so the append-only listener doesn't guard them.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.models import AITarget, Brand, Domain, Product, Setting

from .deps import db

router = APIRouter(prefix="/settings", tags=["settings"])

ALLOWED_MODES = {"assisted", "agent", "automatic"}


@router.get("/brands")
def list_brands(session: Session = Depends(db)) -> list[dict]:
    rows = session.scalars(select(Brand).order_by(Brand.group, Brand.name)).all()
    return [
        {
            "name": b.name,
            "aliases": b.aliases,
            "group": b.group,
            "approved": b.approved,
            "context_rule": b.context_rule,
            "color": b.color,
        }
        for b in rows
    ]


@router.get("/brands/unapproved")
def unapproved_brands(session: Session = Depends(db)) -> list[dict]:
    rows = session.scalars(select(Brand).where(Brand.approved.is_(False))).all()
    return [{"name": b.name, "aliases": b.aliases, "group": b.group} for b in rows]


@router.get("/domains")
def list_domains(session: Session = Depends(db)) -> list[dict]:
    rows = session.scalars(select(Domain).order_by(Domain.domain)).all()
    return [
        {
            "domain": d.domain,
            "citation_type": d.citation_type,
            "site_category": d.site_category,
            "operator": d.operator,
        }
        for d in rows
    ]


@router.get("/ai-targets")
def list_ai_targets(session: Session = Depends(db)) -> list[dict]:
    rows = session.scalars(select(AITarget).order_by(AITarget.display_order)).all()
    return [
        {
            "id": a.id,
            "name": a.name,
            "kind": a.kind,
            "allowed_modes": a.allowed_modes,
            "display_order": a.display_order,
        }
        for a in rows
    ]


@router.get("/products")
def list_products(session: Session = Depends(db)) -> list[dict]:
    rows = session.scalars(select(Product).order_by(Product.brand, Product.model)).all()
    return [
        {
            "id": p.id,
            "brand": p.brand,
            "model": p.model,
            "gpu": p.gpu,
            "vram_gb": p.vram_gb,
            "ram_gb": p.ram_gb,
            "price_jpy": p.price_jpy,
        }
        for p in rows
    ]


@router.get("/")
def misc_settings(session: Session = Depends(db)) -> dict:
    return {s.key: s.value for s in session.scalars(select(Setting)).all()}


# --- writes (T-028) -------------------------------------------------------------

class BrandBody(BaseModel):
    aliases: list[str] | None = None
    group: str | None = None
    approved: bool | None = None
    context_rule: str | None = None
    color: str | None = Field(default=None, max_length=9)


@router.post("/brands", status_code=201)
def create_brand(name: str, body: BrandBody, session: Session = Depends(db)) -> dict:
    name = name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="name is required")
    if session.get(Brand, name):
        raise HTTPException(status_code=409, detail=f"brand {name} already exists")
    b = Brand(
        name=name,
        aliases=body.aliases or [name],
        group=body.group or "other",
        approved=True if body.approved is None else body.approved,
        context_rule=body.context_rule or "",
        color=body.color or "",
    )
    session.add(b)
    return {"name": b.name, "aliases": list(b.aliases), "group": b.group,
            "approved": b.approved, "context_rule": b.context_rule, "color": b.color}


@router.patch("/brands/{name}")
def patch_brand(name: str, body: BrandBody, session: Session = Depends(db)) -> dict:
    b = session.get(Brand, name)
    if b is None:
        raise HTTPException(status_code=404, detail=f"brand {name} not found")
    if body.aliases is not None:
        b.aliases = body.aliases
    if body.group is not None:
        b.group = body.group
    if body.approved is not None:
        b.approved = body.approved
    if body.context_rule is not None:
        b.context_rule = body.context_rule
    if body.color is not None:
        b.color = body.color
    return {"name": b.name, "aliases": list(b.aliases), "group": b.group,
            "approved": b.approved, "context_rule": b.context_rule, "color": b.color}


class DomainBody(BaseModel):
    citation_type: str | None = None
    site_category: str | None = None
    operator: str | None = None


@router.put("/domains/{domain}")
def upsert_domain(domain: str, body: DomainBody, session: Session = Depends(db)) -> dict:
    d = session.get(Domain, domain)
    if d is None:
        d = Domain(domain=domain)
        session.add(d)
    if body.citation_type is not None:
        d.citation_type = body.citation_type
    if body.site_category is not None:
        d.site_category = body.site_category
    if body.operator is not None:
        d.operator = body.operator
    return {"domain": d.domain, "citation_type": d.citation_type,
            "site_category": d.site_category, "operator": d.operator}


class AITargetBody(BaseModel):
    allowed_modes: list[str]


@router.patch("/ai-targets/{ai_id}")
def patch_ai_target(ai_id: str, body: AITargetBody, session: Session = Depends(db)) -> dict:
    a = session.get(AITarget, ai_id)
    if a is None:
        raise HTTPException(status_code=404, detail=f"AI target {ai_id} not found")
    unknown = [m for m in body.allowed_modes if m not in ALLOWED_MODES]
    if unknown:
        raise HTTPException(status_code=422, detail=f"unknown mode(s): {', '.join(unknown)}")
    if not body.allowed_modes:
        raise HTTPException(status_code=422, detail="at least one mode is required")
    a.allowed_modes = body.allowed_modes
    return {"id": a.id, "name": a.name, "kind": a.kind,
            "allowed_modes": list(a.allowed_modes), "display_order": a.display_order}


class SettingBody(BaseModel):
    value: dict


@router.put("/{key}")
def put_setting(key: str, body: SettingBody, session: Session = Depends(db)) -> dict:
    s = session.get(Setting, key)
    if s is None:
        s = Setting(key=key, value=body.value)
        session.add(s)
    else:
        s.value = body.value
    return {"key": s.key, "value": s.value}
