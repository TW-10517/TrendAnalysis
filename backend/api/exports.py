"""Data exports (T-016).

Three tables per the survey spec: responses (raw answers), citations
(citation log), sites (site survey). Each is available as:
- CSV (UTF-8 with BOM, QUOTE_ALL so multi-line cells stay in one cell)
- XLSX (openpyxl, cells longer than Excel's 32,767 limit are truncated
  with a marker)

A monthly ZIP bundles all three CSVs plus a README that records the
filters, collector modes, analyser version and export date.

Exports use the same shared filter schema as the read endpoints
(T-014). File names record the active filters so a reader can tell
one export from another.
"""
from __future__ import annotations

import csv
import io
import json
import re
import zipfile
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import Response as FastAPIResponse
from openpyxl import Workbook
from openpyxl.utils import get_column_letter
from sqlalchemy import select
from sqlalchemy.orm import Session

from analysis import kpis as kpi_engine
from backend.models import (
    AnalysisRun,
    BrandMention,
    Citation,
    Question,
    QuestionVersion,
    Response,
    ResponseLabel,
    Run,
    Site,
    SiteObservation,
)

from .deps import db
from .filters import Filters, apply_to_citations, apply_to_responses, apply_to_site_observations, common_filters

router = APIRouter(prefix="/export", tags=["export"])

UTF8_BOM = "﻿"
XLSX_CELL_LIMIT = 32_767
XLSX_TRUNCATE_MARKER = "…[truncated]"


# Column lists per the survey spec ---------------------------------------------

RESPONSE_COLUMNS = [
    "response_id", "run_id", "month", "ai_id", "question_id", "question_group",
    "question_version", "question_text", "attempt", "status", "collector_mode",
    "model_name", "web_search", "collected_at",
    "interpretation", "galleria_score", "own_group_score", "galleria_rank",
    "own_domain_cited", "sentiment", "needs_review",
    "brands_recommended", "brands_all", "products", "reasons", "specs", "cited_urls",
    "misinformation", "text",
]
CITATION_COLUMNS = [
    "response_id", "run_id", "month", "ai_id", "question_id",
    "position", "url_canonical", "url_raw", "domain", "title",
    "placement", "citation_type", "special", "collapsed_count",
]
SITE_COLUMNS = [
    "run_id", "month", "url_canonical", "domain", "operator",
    "site_category", "category_reason", "affiliate_networks",
    "galleria_listed", "galleria_position", "galleria_models",
    "competitors_listed", "last_updated", "contribution",
    "next_action", "priority", "consecutive_months",
    "citation_count", "fetch_status",
]


# Row builders -----------------------------------------------------------------

def _response_rows(session: Session, f: Filters) -> list[dict[str, Any]]:
    stmt = apply_to_responses(select(Response).order_by(Response.id), f, session)
    ov = kpi_engine._overrides(session)  # exports show corrected labels like every other view
    out: list[dict[str, Any]] = []
    for r in session.scalars(stmt).all():
        run = session.get(Run, r.run_id)
        qv = session.get(QuestionVersion, r.question_version_id)
        q = session.get(Question, qv.question_id) if qv else None
        label = session.scalar(
            select(ResponseLabel)
            .where(ResponseLabel.response_id == r.id)
            .order_by(ResponseLabel.analysis_run_id.desc())
            .limit(1)
        )
        mentions = session.scalars(
            select(BrandMention)
            .where(BrandMention.response_id == r.id,
                   BrandMention.analysis_run_id == (label.analysis_run_id if label else None))
        ).all() if label else []
        ranked = sorted(mentions, key=lambda m: (m.rank or 99, m.brand))
        out.append({
            "response_id": r.id,
            "run_id": r.run_id,
            "month": run.month if run else "",
            "ai_id": r.ai_id,
            "question_id": q.id if q else "",
            "question_group": q.group if q else "",
            "question_version": qv.version if qv else 0,
            "question_text": qv.text if qv else "",
            "attempt": r.attempt,
            "status": r.status,
            "collector_mode": r.collector_mode,
            "model_name": r.model_name,
            "web_search": r.web_search,
            "collected_at": r.collected_at.isoformat() if r.collected_at else "",
            "interpretation": label.interpretation if label else "",
            "galleria_score": label.galleria_score if label else "",
            "own_group_score": label.own_group_score if label else "",
            "galleria_rank": label.galleria_rank if label else "",
            "own_domain_cited": label.own_domain_cited if label else "",
            "sentiment": label.sentiment if label else "",
            "needs_review": label.needs_review if label else "",
            "brands_recommended": "; ".join(
                f"{m.brand}({m.rank})" if m.rank else m.brand
                for m in ranked
                if m.recommended
            ),
            # spec columns: every brand with rank and score, products, reasons, specs, citations, errors
            "brands_all": "; ".join(
                f"{m.brand}(rank {m.rank or '-'}, score {m.score})"
                for m in ranked
            ),
            "products": "; ".join(f"{m.brand}: {', '.join(map(str, m.products))}" for m in mentions if m.products),
            "reasons": _json_or_blank(label.reasons if label else None),
            "specs": _json_or_blank(label.specs if label else None),
            "cited_urls": " ".join(c.url_canonical for c in sorted(r.citations, key=lambda c: c.position) if c.url_canonical),
            "misinformation": _json_or_blank(label.misinformation if label else None),
            "text": r.text,
        })
        kpi_engine.apply_overrides(out[-1], r.id, ov)
    return out


def _json_or_blank(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False) if value else ""


def _citation_rows(session: Session, f: Filters) -> list[dict[str, Any]]:
    stmt = apply_to_citations(select(Citation).order_by(Citation.response_id, Citation.position), f, session)
    out: list[dict[str, Any]] = []
    for c in session.scalars(stmt).all():
        r = session.get(Response, c.response_id)
        run = session.get(Run, r.run_id) if r else None
        qv = session.get(QuestionVersion, r.question_version_id) if r else None
        out.append({
            "response_id": c.response_id,
            "run_id": r.run_id if r else "",
            "month": run.month if run else "",
            "ai_id": r.ai_id if r else "",
            "question_id": qv.question_id if qv else "",
            "position": c.position,
            "url_canonical": c.url_canonical,
            "url_raw": c.url_raw,
            "domain": c.domain,
            "title": c.title,
            "placement": c.placement,
            "citation_type": c.citation_type,
            "special": c.special,
            "collapsed_count": c.collapsed_count,
        })
    return out


def _site_rows(session: Session, f: Filters) -> list[dict[str, Any]]:
    stmt = apply_to_site_observations(
        select(SiteObservation).order_by(SiteObservation.priority, SiteObservation.citation_count.desc()),
        f, session,
    )
    out: list[dict[str, Any]] = []
    for o in session.scalars(stmt).all():
        run = session.get(Run, o.run_id)
        site = session.get(Site, o.url_canonical)
        out.append({
            "run_id": o.run_id,
            "month": run.month if run else "",
            "url_canonical": o.url_canonical,
            "domain": site.domain if site else "",
            "operator": site.operator if site else "",
            "site_category": o.site_category,
            "category_reason": o.category_reason,
            "affiliate_networks": "; ".join(o.affiliate_networks or []),
            "galleria_listed": "" if o.galleria_listed is None else bool(o.galleria_listed),
            "galleria_position": o.galleria_position if o.galleria_position is not None else "",
            "galleria_models": "; ".join(o.galleria_models or []),
            "competitors_listed": "; ".join(o.competitors_listed or []),
            "last_updated": o.last_updated,
            "contribution": o.contribution,
            "next_action": o.next_action,
            "priority": o.priority,
            "consecutive_months": o.consecutive_months,
            "citation_count": o.citation_count,
            "fetch_status": o.fetch_status,
        })
    return out


# Serialisers ------------------------------------------------------------------

def to_csv(columns: list[str], rows: list[dict[str, Any]]) -> bytes:
    """CSV UTF-8 with BOM, QUOTE_ALL so Japanese multi-line cells stay in one cell."""
    buf = io.StringIO()
    buf.write(UTF8_BOM)
    writer = csv.DictWriter(buf, fieldnames=columns, quoting=csv.QUOTE_ALL,
                            extrasaction="ignore", lineterminator="\r\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: _safe_text("" if row.get(k) is None else row[k]) for k in columns})
    return buf.getvalue().encode("utf-8")


FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def _safe_text(value: Any) -> Any:
    """AI answer text is data: a leading = + - @ must not become a spreadsheet formula
    (review P3-4 #4). Numbers are left alone."""
    if isinstance(value, str) and value.startswith(FORMULA_START):
        return "'" + value
    return value


def _xlsx_cell(value: Any) -> Any:
    if isinstance(value, str) and len(value) > XLSX_CELL_LIMIT:
        return value[: XLSX_CELL_LIMIT - len(XLSX_TRUNCATE_MARKER)] + XLSX_TRUNCATE_MARKER
    return value


def to_xlsx(sheet_name: str, columns: list[str], rows: list[dict[str, Any]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_name[:31]  # Excel sheet name limit
    ws.append(columns)
    for r_i, row in enumerate(rows, start=2):
        for c_i, c in enumerate(columns, start=1):
            cell = ws.cell(row=r_i, column=c_i, value=_xlsx_cell(row.get(c)))
            if isinstance(cell.value, str):
                cell.data_type = "s"  # always text, never a formula (review P3-4 #4)
    for i, _ in enumerate(columns, start=1):
        ws.column_dimensions[get_column_letter(i)].width = 22
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


UNSAFE_FILENAME_CHARS = re.compile(r"[^A-Za-z0-9-]")


def _tag(values: list[str]) -> str:
    """Only plain ASCII letters, digits and '-' reach the file name (review P3-4 #9)."""
    cleaned = (UNSAFE_FILENAME_CHARS.sub("", str(v)) for v in values)
    return "-".join(c for c in cleaned if c)


def _filename(stem: str, f: Filters, ext: str) -> str:
    tags = []
    for prefix, values in (("", f.months), ("ai-", f.ai_ids), ("g-", f.groups)):
        tag = _tag(values or [])
        if tag:
            tags.append(prefix + tag)
    suffix = ("_" + "_".join(tags)) if tags else ""
    return f"{stem}{suffix}.{ext}"


def _attach(data: bytes, filename: str, media_type: str) -> FastAPIResponse:
    return FastAPIResponse(
        content=data,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# Endpoints --------------------------------------------------------------------

@router.get("/responses.csv")
def export_responses_csv(f: Filters = Depends(common_filters), session: Session = Depends(db)) -> FastAPIResponse:
    data = to_csv(RESPONSE_COLUMNS, _response_rows(session, f))
    return _attach(data, _filename("responses", f, "csv"), "text/csv; charset=utf-8")


@router.get("/responses.xlsx")
def export_responses_xlsx(f: Filters = Depends(common_filters), session: Session = Depends(db)) -> FastAPIResponse:
    data = to_xlsx("responses", RESPONSE_COLUMNS, _response_rows(session, f))
    return _attach(data, _filename("responses", f, "xlsx"),
                   "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@router.get("/citations.csv")
def export_citations_csv(f: Filters = Depends(common_filters), session: Session = Depends(db)) -> FastAPIResponse:
    data = to_csv(CITATION_COLUMNS, _citation_rows(session, f))
    return _attach(data, _filename("citations", f, "csv"), "text/csv; charset=utf-8")


@router.get("/citations.xlsx")
def export_citations_xlsx(f: Filters = Depends(common_filters), session: Session = Depends(db)) -> FastAPIResponse:
    data = to_xlsx("citations", CITATION_COLUMNS, _citation_rows(session, f))
    return _attach(data, _filename("citations", f, "xlsx"),
                   "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@router.get("/sites.csv")
def export_sites_csv(f: Filters = Depends(common_filters), session: Session = Depends(db)) -> FastAPIResponse:
    data = to_csv(SITE_COLUMNS, _site_rows(session, f))
    return _attach(data, _filename("sites", f, "csv"), "text/csv; charset=utf-8")


@router.get("/sites.xlsx")
def export_sites_xlsx(f: Filters = Depends(common_filters), session: Session = Depends(db)) -> FastAPIResponse:
    data = to_xlsx("sites", SITE_COLUMNS, _site_rows(session, f))
    return _attach(data, _filename("sites", f, "xlsx"),
                   "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@router.get("/monthly/{run_id}.zip")
def monthly_bundle(run_id: int, session: Session = Depends(db)) -> FastAPIResponse:
    run = session.get(Run, run_id)
    if run is None:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="run not found")
    ar = session.scalar(
        select(AnalysisRun).where(AnalysisRun.run_id == run_id, AnalysisRun.source == "analyser")
        .order_by(AnalysisRun.id.desc())
    )
    f = Filters(months=[run.month])
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("responses.csv", to_csv(RESPONSE_COLUMNS, _response_rows(session, f)))
        z.writestr("citations.csv", to_csv(CITATION_COLUMNS, _citation_rows(session, f)))
        z.writestr("sites.csv", to_csv(SITE_COLUMNS, _site_rows(session, f)))
        readme = _readme(run, ar)
        z.writestr("README.txt", readme.encode("utf-8"))
    return _attach(buf.getvalue(), f"ai-rec-monitor_{run.month}.zip", "application/zip")


def _readme(run: Run, ar: AnalysisRun | None) -> str:
    now = datetime.now(timezone.utc).isoformat()
    modes = ", ".join(f"{k}={v}" for k, v in (run.collector_modes or {}).items()) or "(none)"
    if ar is not None:
        analyser = (
            f"rules {ar.rules_version}, dictionary {ar.dictionary_version}, "
            f"model {ar.model}, prompt {ar.prompt_version}"
        )
    else:
        analyser = "(no analyser run recorded)"
    return (
        f"AI Recommendation Monitor — monthly export\n"
        f"Run: {run.id} ({run.month})\n"
        f"Collector modes: {modes}\n"
        f"Analyser: {analyser}\n"
        f"Exported at: {now}\n"
        f"\n"
        f"Files:\n"
        f"- responses.csv — one row per answer with the latest labels\n"
        f"- citations.csv — one row per cited URL (canonical form)\n"
        f"- sites.csv — site survey observations for this run\n"
    )
