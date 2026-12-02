"""Settings endpoints (T-014 → T-028 Settings screen).

Read-only in P4; write endpoints (approve unknown brand, change collector mode)
will be added with T-028 once the frontend form is defined.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.models import AITarget, Brand, Domain, Product, Setting

from .deps import db

router = APIRouter(prefix="/settings", tags=["settings"])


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
