"""Shared filter parameters (T-014 acceptance: every endpoint takes the same set).

The dependency `common_filters` turns the query string into a `Filters` dataclass
and exposes helpers that apply the filters to Response / Citation / SiteObservation
queries. Each filter is independent and may be omitted.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from fastapi import Query
from sqlalchemy import Select, and_, or_, select
from sqlalchemy.orm import Session

from backend.models import (
    AnalysisRun,
    BrandMention,
    Citation,
    Question,
    QuestionVersion,
    Response,
    ResponseLabel,
    Run,
    SiteObservation,
)


@dataclass
class Filters:
    months: list[str] = field(default_factory=list)   # e.g. ["2026-11", "2026-12"]
    compare_month: Optional[str] = None               # single YYYY-MM for compare-to
    ai_ids: list[str] = field(default_factory=list)   # A1, A3, A3b, A4
    groups: list[str] = field(default_factory=list)   # A, B, C
    question_ids: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    brands: list[str] = field(default_factory=list)   # canonical brand name
    interpretation: list[str] = field(default_factory=list)  # gpu/npu/both/unclear
    citation_types: list[str] = field(default_factory=list)  # own/competitor/...
    site_categories: list[str] = field(default_factory=list)
    collector_modes: list[str] = field(default_factory=list)
    comparable_only: bool = False

    def run_ids(self, session: Session) -> list[int]:
        """Resolve month filters (+ compare) to concrete run ids."""
        months = list(self.months)
        if self.compare_month and self.compare_month not in months:
            months.append(self.compare_month)
        if not months:
            return []
        q = select(Run.id).where(Run.month.in_(months))
        return list(session.scalars(q).all())


def common_filters(
    months: list[str] = Query(default=[]),
    compare_month: Optional[str] = Query(default=None),
    ai: list[str] = Query(default=[]),
    group: list[str] = Query(default=[]),
    question: list[str] = Query(default=[]),
    tag: list[str] = Query(default=[]),
    brand: list[str] = Query(default=[]),
    interpretation: list[str] = Query(default=[]),
    citation_type: list[str] = Query(default=[]),
    site_category: list[str] = Query(default=[]),
    collector_mode: list[str] = Query(default=[]),
    comparable_only: bool = Query(default=False),
) -> Filters:
    return Filters(
        months=months,
        compare_month=compare_month,
        ai_ids=ai,
        groups=group,
        question_ids=question,
        tags=tag,
        brands=brand,
        interpretation=interpretation,
        citation_types=citation_type,
        site_categories=site_category,
        collector_modes=collector_mode,
        comparable_only=comparable_only,
    )


def apply_to_responses(stmt: Select, f: Filters, session: Session) -> Select:
    """Narrow a Response-returning select by every filter that applies to it."""
    if f.months or f.compare_month:
        ids = f.run_ids(session)
        stmt = stmt.where(Response.run_id.in_(ids) if ids else False)
    if f.ai_ids:
        stmt = stmt.where(Response.ai_id.in_(f.ai_ids))
    if f.collector_modes:
        stmt = stmt.where(Response.collector_mode.in_(f.collector_modes))
    if f.groups or f.question_ids or f.tags:
        stmt = stmt.join(QuestionVersion, QuestionVersion.id == Response.question_version_id)
        stmt = stmt.join(Question, Question.id == QuestionVersion.question_id)
        if f.groups:
            stmt = stmt.where(Question.group.in_(f.groups))
        if f.question_ids:
            stmt = stmt.where(Question.id.in_(f.question_ids))
        if f.tags:
            # tags is a JSON list; the portable check is a substring match
            # on the serialised JSON. SQLite's json1 is available too but
            # this stays engine-agnostic for tests.
            from sqlalchemy import func
            conds = [func.json_extract(Question.tags, "$").like(f"%\"{t}\"%") for t in f.tags]
            stmt = stmt.where(or_(*conds))
    if f.interpretation or f.brands:
        # Join labels/mentions via subquery to keep the outer rows unique.
        if f.interpretation:
            labels = (
                select(ResponseLabel.response_id)
                .where(ResponseLabel.interpretation.in_(f.interpretation))
            )
            stmt = stmt.where(Response.id.in_(labels))
        if f.brands:
            mentions = (
                select(BrandMention.response_id)
                .where(BrandMention.brand.in_(f.brands))
            )
            stmt = stmt.where(Response.id.in_(mentions))
    return stmt


def apply_to_citations(stmt: Select, f: Filters, session: Session) -> Select:
    """Narrow a Citation-returning select by every filter that applies."""
    stmt = stmt.join(Response, Response.id == Citation.response_id)
    stmt = apply_to_responses(stmt, f, session)
    if f.citation_types:
        stmt = stmt.where(Citation.citation_type.in_(f.citation_types))
    return stmt


def apply_to_site_observations(stmt: Select, f: Filters, session: Session) -> Select:
    """Narrow a SiteObservation-returning select."""
    if f.months or f.compare_month:
        ids = f.run_ids(session)
        stmt = stmt.where(SiteObservation.run_id.in_(ids) if ids else False)
    if f.site_categories:
        stmt = stmt.where(SiteObservation.site_category.in_(f.site_categories))
    return stmt
