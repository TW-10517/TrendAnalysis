"""Monthly report (T-017).

Assembles the 12 report items the survey spec requires, renders them as a
JSON bundle, a PDF, or a PPTX. The executive summary is drafted from the
KPI numbers (no free text from the answers) and can be edited before
publishing.
"""
from __future__ import annotations

import io
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from pptx import Presentation
from pptx.util import Inches, Pt
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib import colors
from sqlalchemy import select
from sqlalchemy.orm import Session

from analysis import kpis as kpi_engine
from backend.models import AnalysisRun, Run, Setting, SiteObservation


# The 12 report items (REQ-F14). Keys are stable identifiers; titles are display names.
REPORT_ITEMS = [
    ("cover",               "表紙 / Cover"),
    ("summary",             "エグゼクティブサマリー / Executive summary"),
    ("headline_kpis",       "ヘッドライン KPI / Headline KPIs"),
    ("month_over_month",    "前月比 / Month-over-month compare"),
    ("by_ai",               "AI 別 / By AI"),
    ("brand_share",         "ブランドシェア / Brand share of voice"),
    ("use_case_heatmap",    "ユースケース / Use-case heatmap"),
    ("top_urls",            "引用 URL 上位 / Top cited URLs"),
    ("citation_types",      "引用種別 / Citation types"),
    ("site_actions",        "サイト施策 / Site actions"),
    ("risks",               "リスクと注意 / Risk flags"),
    ("methodology",         "手法 / Methodology"),
]


@dataclass
class ReportBundle:
    run_id: int
    month: str
    generated_at: str
    analyser: str
    items: dict[str, Any] = field(default_factory=dict)
    summary: str = ""


def build_bundle(session: Session, run_id: int, compare_run_id: int | None = None) -> ReportBundle:
    run = session.get(Run, run_id)
    if run is None:
        raise ValueError(f"run {run_id} not found")
    ar = kpi_engine.latest_analysis(session, run_id)
    analyser = (
        f"rules {ar.rules_version} · dictionary {ar.dictionary_version} · "
        f"model {ar.model} · prompt {ar.prompt_version}" if ar else "(no analyser run)"
    )
    rows = kpi_engine.collected(kpi_engine.dataset(session, run_id, ar.id if ar else None))
    kpis = kpi_engine.kpis(rows)
    items: dict[str, Any] = {
        "cover": {"month": run.month, "run_id": run_id, "collector_modes": run.collector_modes or {}},
        "headline_kpis": {
            "n": len(rows),
            "galleria_mention_rate": kpis.get("galleria_mention_rate"),
            "galleria_first_place_rate": kpis.get("galleria_first_place_rate"),
            "own_group_mention_rate": kpis.get("own_group_mention_rate"),
            "own_group_first_place_rate": kpis.get("own_group_first_place_rate"),
        },
        "by_ai": kpi_engine.breakdown(rows, "ai_id"),
        "brand_share": _brand_share(rows),
        "use_case_heatmap": _use_case_heatmap(rows),
        "top_urls": kpi_engine.top_urls(rows, limit=10),
        "citation_types": _citation_types(rows),
        "site_actions": _site_actions(session, run_id),
        "risks": _risks(rows, kpis),
        "methodology": {
            "analyser": analyser,
            "notes": "Rates are proportion of collected answers; 95% range is Wilson. "
                     "Not collected / not shown are excluded from denominators.",
        },
    }
    items["month_over_month"] = _compare(session, run_id, compare_run_id) if compare_run_id else {}
    summary = _get_summary(session, run_id)
    return ReportBundle(
        run_id=run_id, month=run.month,
        generated_at=datetime.now(timezone.utc).isoformat(),
        analyser=analyser,
        items=items,
        summary=summary,
    )


def _brand_share(rows: list[dict]) -> list[dict]:
    """Rate at which each brand appears across collected answers."""
    from collections import Counter
    counts = Counter()
    for r in rows:
        for brand in r["brands"]:
            counts[brand] += 1
    n = max(1, len(rows))
    return [{"brand": b, "n": c, "rate": c / n}
            for b, c in counts.most_common()]


def _use_case_heatmap(rows: list[dict]) -> dict:
    """Interpretation × question group — a quick reading guide for the
    AI-use mix in the collected answers."""
    grid: dict[str, dict[str, int]] = {}
    for r in rows:
        interp = r["interpretation"] or "unclear"
        grid.setdefault(interp, {}).setdefault(r["group"], 0)
        grid[interp][r["group"]] += 1
    return grid


def _citation_types(rows: list[dict]) -> dict[str, int]:
    from collections import Counter
    c = Counter()
    for r in rows:
        for cit in r["citations"]:
            c[cit["type"] or "unknown"] += 1
    return dict(c)


def _site_actions(session: Session, run_id: int) -> list[dict]:
    rows = session.scalars(
        select(SiteObservation)
        .where(SiteObservation.run_id == run_id)
        .order_by(SiteObservation.priority, SiteObservation.citation_count.desc())
    ).all()
    return [
        {
            "url": o.url_canonical,
            "category": o.site_category,
            "contribution": o.contribution,
            "next_action": o.next_action,
            "priority": o.priority,
            "galleria_listed": o.galleria_listed,
        }
        for o in rows
    ]


def _risks(rows: list[dict], kpis: dict) -> list[str]:
    out: list[str] = []
    if kpis.get("galleria_mention_rate", {}).get("n", 0) < 10:
        out.append("Small sample: fewer than 10 collected answers")
    needs_review = sum(1 for r in rows if r.get("needs_review"))
    if needs_review:
        out.append(f"{needs_review} answers flagged for review")
    misinformation = sum(len(r.get("misinformation") or []) for r in rows)
    if misinformation:
        out.append(f"{misinformation} potential misinformation items")
    return out


def _compare(session: Session, run_id: int, compare_run_id: int) -> dict:
    ar_a = kpi_engine.latest_analysis(session, run_id)
    ar_b = kpi_engine.latest_analysis(session, compare_run_id)
    a = kpi_engine.collected(kpi_engine.dataset(session, run_id, ar_a.id if ar_a else None))
    b = kpi_engine.collected(kpi_engine.dataset(session, compare_run_id, ar_b.id if ar_b else None))
    return {"base": kpi_engine.kpis(a), "compare": kpi_engine.kpis(b),
            "diff": kpi_engine.compare(kpi_engine.kpis(a), kpi_engine.kpis(b))}


# Executive summary -------------------------------------------------------------

_SUMMARY_KEY = "report:{run_id}:summary"


def _get_summary(session: Session, run_id: int) -> str:
    row = session.get(Setting, _SUMMARY_KEY.format(run_id=run_id))
    if row is None:
        return ""
    v = row.value
    return v.get("text", "") if isinstance(v, dict) else ""


def save_summary(session: Session, run_id: int, text: str) -> None:
    key = _SUMMARY_KEY.format(run_id=run_id)
    row = session.get(Setting, key)
    if row is None:
        session.add(Setting(key=key, value={"text": text}))
    else:
        row.value = {"text": text}
    session.flush()


def draft_summary_from_numbers(bundle: ReportBundle) -> str:
    """Draft a plain-language summary from the KPI numbers only.

    This is the fallback when the local LLM is not called: it reads the
    bundle's own fields and never touches the answer text, which keeps
    model output from leaking into the report (BR: answer text is data).
    """
    k = bundle.items["headline_kpis"]
    n = k["n"]
    gmr = (k.get("galleria_mention_rate") or {}).get("value")
    gfpr = (k.get("galleria_first_place_rate") or {}).get("value")
    omr = (k.get("own_group_mention_rate") or {}).get("value")
    lines = [
        f"{bundle.month} の調査では {n} 件の回答を取得しました。",
    ]
    if gmr is not None:
        lines.append(f"GALLERIA は {gmr * 100:.1f}% の回答で言及されました。")
    if gfpr is not None:
        lines.append(f"同 1 位獲得率は {gfpr * 100:.1f}% です。")
    if omr is not None:
        lines.append(f"自社グループ全体の言及率は {omr * 100:.1f}% です。")
    risks = bundle.items.get("risks") or []
    if risks:
        lines.append("注意: " + "; ".join(risks))
    return "\n".join(lines)


# Renderers --------------------------------------------------------------------

def render_pdf(bundle: ReportBundle) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4,
                            leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=18 * mm, bottomMargin=18 * mm)
    styles = getSampleStyleSheet()
    story: list = []
    for key, title in REPORT_ITEMS:
        story.append(Paragraph(title, styles["Heading2"]))
        story.append(Spacer(1, 6))
        if key == "cover":
            story.append(Paragraph(
                f"月: {bundle.month} · Run: {bundle.run_id} · 生成: {bundle.generated_at}",
                styles["BodyText"],
            ))
        elif key == "summary":
            text = bundle.summary or draft_summary_from_numbers(bundle)
            for line in text.splitlines() or [""]:
                story.append(Paragraph(line, styles["BodyText"]))
        else:
            data = bundle.items.get(key, {})
            story.append(Paragraph(_format_item(data), styles["BodyText"]))
        story.append(Spacer(1, 12))
    doc.build(story)
    return buf.getvalue()


def render_pptx(bundle: ReportBundle) -> bytes:
    prs = Presentation()
    for key, title in REPORT_ITEMS:
        slide = prs.slides.add_slide(prs.slide_layouts[5])  # Title Only layout
        slide.shapes.title.text = title
        box = slide.shapes.add_textbox(Inches(0.5), Inches(1.5), Inches(9), Inches(5))
        tf = box.text_frame
        tf.word_wrap = True
        if key == "cover":
            tf.text = f"月: {bundle.month} · Run: {bundle.run_id} · 生成: {bundle.generated_at}"
        elif key == "summary":
            text = bundle.summary or draft_summary_from_numbers(bundle)
            tf.text = text or "(no summary)"
        else:
            tf.text = _format_item(bundle.items.get(key, {}))
        for para in tf.paragraphs:
            for r in para.runs:
                r.font.size = Pt(12)
    out = io.BytesIO()
    prs.save(out)
    return out.getvalue()


def _format_item(data: Any) -> str:
    """Flatten any item's data to a short plain-text block for a slide or paragraph."""
    if data in (None, "", {}, []):
        return "(no data)"
    if isinstance(data, list):
        return " · ".join(_format_item(x) for x in data[:10])
    if isinstance(data, dict):
        parts = []
        for k, v in data.items():
            parts.append(f"{k}: {_short(v)}")
        return "\n".join(parts)
    return _short(data)


def _short(v: Any) -> str:
    if isinstance(v, float):
        return f"{v:.3f}"
    if isinstance(v, dict):
        return "{" + ", ".join(f"{k}={_short(vv)}" for k, vv in v.items()) + "}"
    if isinstance(v, list):
        return "[" + ", ".join(_short(x) for x in v[:5]) + ("…]" if len(v) > 5 else "]")
    return str(v)
