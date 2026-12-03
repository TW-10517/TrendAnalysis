"""Database schema (docs/ARCHITECTURE.md, Data model).

Collected data is append-only: Response, Citation, ResponseLabel, BrandMention,
SiteObservation and PublishedReport rows can be inserted but never updated or
deleted (enforced by the listeners at the bottom of this module).
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    event,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


# Response status codes (ARCHITECTURE.md). not_collected_other covers November
# rows whose 未取得 reason matches none of the specific codes (DECISION D-009).
STATUS_CODES = (
    "ok",
    "not_shown",
    "blocked_captcha",
    "login_wall",
    "rate_limited",
    "timeout",
    "parse_failed",
    "not_collected_other",
)
COLLECTED_STATUSES = ("ok",)
QUESTION_GROUPS = ("A", "B", "C")
COLLECTOR_MODES = ("assisted", "agent", "automatic", "import")
BRAND_GROUPS = ("own", "own_related", "competitor_gpu", "npu_maker", "other")


class AITarget(Base):
    __tablename__ = "ai_targets"
    id: Mapped[str] = mapped_column(String(8), primary_key=True)  # A1, A3, A3b, A4
    name: Mapped[str] = mapped_column(String(80))
    kind: Mapped[str] = mapped_column(String(20), default="consumer_page")
    url_template: Mapped[str] = mapped_column(String(300), default="")
    allowed_modes: Mapped[list] = mapped_column(JSON, default=lambda: ["automatic"])
    display_order: Mapped[int] = mapped_column(Integer, default=0)


class Question(Base):
    __tablename__ = "questions"
    id: Mapped[str] = mapped_column(String(10), primary_key=True)  # Q01, N03 ...
    group: Mapped[str] = mapped_column(String(1))
    tags: Mapped[list] = mapped_column(JSON, default=list)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    display_order: Mapped[int] = mapped_column(Integer, default=0)
    versions: Mapped[list["QuestionVersion"]] = relationship(
        back_populates="question", order_by="QuestionVersion.version"
    )


class QuestionVersion(Base):
    __tablename__ = "question_versions"
    __table_args__ = (UniqueConstraint("question_id", "version"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    question_id: Mapped[str] = mapped_column(ForeignKey("questions.id"))
    version: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    minor: Mapped[bool] = mapped_column(Boolean, default=False)
    change_reason: Mapped[str] = mapped_column(Text, default="")
    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    valid_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    question: Mapped[Question] = relationship(back_populates="versions")


class QuestionSet(Base):
    __tablename__ = "question_sets"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    question_ids: Mapped[list] = mapped_column(JSON, default=list)


class Run(Base):
    """A survey run. Status fields change while a run is in progress; the
    answers it collects (Response) never change."""

    __tablename__ = "runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    month: Mapped[str] = mapped_column(String(7))  # 2026-11
    label: Mapped[str] = mapped_column(String(200), default="")
    status: Mapped[str] = mapped_column(String(20), default="pending")
    collector_modes: Mapped[dict] = mapped_column(JSON, default=dict)  # {ai_id: mode}
    attempts: Mapped[dict] = mapped_column(JSON, default=dict)  # {group: n}
    ai_timings: Mapped[dict] = mapped_column(JSON, default=dict)  # {ai_id: {start, end}}
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    snapshot: Mapped["QuestionSetSnapshot | None"] = relationship(back_populates="run")


class QuestionSetSnapshot(Base):
    __tablename__ = "question_set_snapshots"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("runs.id"), unique=True)
    question_version_ids: Mapped[list] = mapped_column(JSON, default=list)
    run: Mapped[Run] = relationship(back_populates="snapshot")


class Response(Base):
    __tablename__ = "responses"
    __table_args__ = (UniqueConstraint("run_id", "ai_id", "question_version_id", "attempt"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("runs.id"), index=True)
    ai_id: Mapped[str] = mapped_column(ForeignKey("ai_targets.id"))
    question_version_id: Mapped[int] = mapped_column(ForeignKey("question_versions.id"))
    attempt: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(24))
    status_reason: Mapped[str] = mapped_column(Text, default="")
    model_name: Mapped[str] = mapped_column(String(120), default="")
    web_search: Mapped[str] = mapped_column(String(8), default="unknown")  # yes/no/unknown
    text: Mapped[str] = mapped_column(Text, default="")
    screenshot_path: Mapped[str] = mapped_column(String(400), default="")
    html_path: Mapped[str] = mapped_column(String(400), default="")
    collector_mode: Mapped[str] = mapped_column(String(16), default="import")
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    citations: Mapped[list["Citation"]] = relationship(back_populates="response")


class Citation(Base):
    __tablename__ = "citations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    response_id: Mapped[int] = mapped_column(ForeignKey("responses.id"), index=True)
    position: Mapped[int] = mapped_column(Integer)
    site_name: Mapped[str] = mapped_column(String(300), default="")
    url_raw: Mapped[str] = mapped_column(Text, default="")
    url_canonical: Mapped[str] = mapped_column(Text, default="", index=True)
    title: Mapped[str] = mapped_column(Text, default="")
    domain: Mapped[str] = mapped_column(String(300), default="")
    placement: Mapped[str] = mapped_column(String(20), default="body")  # body/product_card/related
    anchor: Mapped[str] = mapped_column(String(200), default="")  # sentence / footnote ref
    galleria_nearby: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    citation_type: Mapped[str] = mapped_column(String(20), default="")  # own/competitor/third_party/official/other
    special: Mapped[str] = mapped_column(String(24), default="")  # no_sources/url_not_shown/collapsed
    collapsed_count: Mapped[int] = mapped_column(Integer, default=0)
    response: Mapped[Response] = relationship(back_populates="citations")


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("runs.id"), index=True)
    rules_version: Mapped[str] = mapped_column(String(40))
    dictionary_version: Mapped[str] = mapped_column(String(40))
    model: Mapped[str] = mapped_column(String(80), default="")
    prompt_version: Mapped[str] = mapped_column(String(40), default="")
    source: Mapped[str] = mapped_column(String(20), default="analyser")  # analyser / calibration
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ResponseLabel(Base):
    __tablename__ = "response_labels"
    __table_args__ = (UniqueConstraint("response_id", "analysis_run_id"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    response_id: Mapped[int] = mapped_column(ForeignKey("responses.id"), index=True)
    analysis_run_id: Mapped[int] = mapped_column(ForeignKey("analysis_runs.id"), index=True)
    interpretation: Mapped[str] = mapped_column(String(10), default="unclear")  # gpu/npu/both/unclear
    galleria_score: Mapped[int] = mapped_column(Integer, default=0)
    own_group_score: Mapped[int] = mapped_column(Integer, default=0)
    galleria_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reasons: Mapped[dict] = mapped_column(JSON, default=dict)  # {brand: reason}
    specs: Mapped[dict] = mapped_column(JSON, default=dict)
    own_domain_cited: Mapped[bool] = mapped_column(Boolean, default=False)
    sentiment: Mapped[str] = mapped_column(String(10), default="neutral")
    misinformation: Mapped[list] = mapped_column(JSON, default=list)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False)
    raw: Mapped[dict] = mapped_column(JSON, default=dict)


class BrandMention(Base):
    __tablename__ = "brand_mentions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    response_id: Mapped[int] = mapped_column(ForeignKey("responses.id"), index=True)
    analysis_run_id: Mapped[int] = mapped_column(ForeignKey("analysis_runs.id"), index=True)
    brand: Mapped[str] = mapped_column(String(120))
    rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    recommended: Mapped[bool] = mapped_column(Boolean, default=False)
    score: Mapped[int] = mapped_column(Integer, default=0)
    products: Mapped[list] = mapped_column(JSON, default=list)
    sentiment: Mapped[str] = mapped_column(String(10), default="neutral")


class Site(Base):
    __tablename__ = "sites"
    url_canonical: Mapped[str] = mapped_column(Text, primary_key=True)
    domain: Mapped[str] = mapped_column(String(300), default="")
    first_seen_run_id: Mapped[int | None] = mapped_column(ForeignKey("runs.id"), nullable=True)
    operator: Mapped[str] = mapped_column(String(300), default="")


class SiteObservation(Base):
    __tablename__ = "site_observations"
    __table_args__ = (UniqueConstraint("url_canonical", "run_id", "analysis_run_id"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    url_canonical: Mapped[str] = mapped_column(ForeignKey("sites.url_canonical"), index=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("runs.id"), index=True)
    analysis_run_id: Mapped[int | None] = mapped_column(ForeignKey("analysis_runs.id"), nullable=True)
    site_category: Mapped[str] = mapped_column(String(30), default="needs_checking")
    category_reason: Mapped[str] = mapped_column(Text, default="")
    affiliate_networks: Mapped[list] = mapped_column(JSON, default=list)
    own_products_linked: Mapped[bool] = mapped_column(Boolean, default=False)
    galleria_listed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    galleria_position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    galleria_models: Mapped[list] = mapped_column(JSON, default=list)
    competitors_listed: Mapped[list] = mapped_column(JSON, default=list)
    matched_competitors: Mapped[list] = mapped_column(JSON, default=list)
    last_updated: Mapped[str] = mapped_column(String(40), default="")
    contribution: Mapped[str] = mapped_column(String(10), default="none")  # strong/medium/weak/none
    next_action: Mapped[str] = mapped_column(Text, default="")
    priority: Mapped[int] = mapped_column(Integer, default=0)
    consecutive_months: Mapped[int] = mapped_column(Integer, default=0)
    citation_count: Mapped[int] = mapped_column(Integer, default=0)
    fetch_status: Mapped[str] = mapped_column(String(20), default="not_fetched")
    reviewed: Mapped[bool] = mapped_column(Boolean, default=False)


class Override(Base):
    """Human correction keyed by natural key so it survives re-labelling."""

    __tablename__ = "overrides"
    __table_args__ = (UniqueConstraint("target", "natural_key", "field"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    target: Mapped[str] = mapped_column(String(30))  # response_label / brand_mention / site_observation / brand_approval
    natural_key: Mapped[str] = mapped_column(String(400))
    field: Mapped[str] = mapped_column(String(60))
    value: Mapped[dict] = mapped_column(JSON)  # {"v": ...}
    author: Mapped[str] = mapped_column(String(120), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Product(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    model: Mapped[str] = mapped_column(String(200))
    brand: Mapped[str] = mapped_column(String(60), default="GALLERIA")
    gpu: Mapped[str] = mapped_column(String(80), default="")
    vram_gb: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ram_gb: Mapped[int | None] = mapped_column(Integer, nullable=True)
    price_jpy: Mapped[int | None] = mapped_column(Integer, nullable=True)
    valid_from: Mapped[str] = mapped_column(String(10), default="")


class Brand(Base):
    __tablename__ = "brands"
    name: Mapped[str] = mapped_column(String(120), primary_key=True)
    aliases: Mapped[list] = mapped_column(JSON, default=list)
    group: Mapped[str] = mapped_column(String(20), default="other")
    approved: Mapped[bool] = mapped_column(Boolean, default=True)
    context_rule: Mapped[str] = mapped_column(String(40), default="")  # e.g. needs_pc_context
    color: Mapped[str] = mapped_column(String(9), default="")


class Domain(Base):
    """Domain → citation type / site category labels, reused month to month."""

    __tablename__ = "domains"
    domain: Mapped[str] = mapped_column(String(300), primary_key=True)
    citation_type: Mapped[str] = mapped_column(String(20), default="")
    site_category: Mapped[str] = mapped_column(String(30), default="")
    operator: Mapped[str] = mapped_column(String(300), default="")


class CalibrationLabel(Base):
    """Original (agent-produced) labels from an imported survey, kept for calibration."""

    __tablename__ = "calibration_labels"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    response_id: Mapped[int] = mapped_column(ForeignKey("responses.id"), index=True)
    fields: Mapped[dict] = mapped_column(JSON, default=dict)


class PublishedReport(Base):
    __tablename__ = "published_reports"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("runs.id"), index=True)
    analysis_run_id: Mapped[int] = mapped_column(ForeignKey("analysis_runs.id"))
    compare_run_id: Mapped[int | None] = mapped_column(ForeignKey("runs.id"), nullable=True)
    payload: Mapped[dict] = mapped_column(JSON)  # KPIs with n and ranges, filters, summary
    published_by: Mapped[str] = mapped_column(String(120), default="")
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON)


class AppendOnlyError(RuntimeError):
    pass


APPEND_ONLY = (Response, Citation, ResponseLabel, BrandMention, SiteObservation, PublishedReport, CalibrationLabel)


def _forbid(kind: str):
    def listener(mapper, connection, target):  # noqa: ARG001
        raise AppendOnlyError(f"{type(target).__name__} rows are append-only; {kind} is not allowed")

    return listener


for _cls in APPEND_ONLY:
    event.listen(_cls, "before_update", _forbid("update"))
    event.listen(_cls, "before_delete", _forbid("delete"))
