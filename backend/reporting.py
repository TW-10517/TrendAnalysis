"""Monthly report (T-017).

Assembles the 12 report items the survey spec requires, renders them as a
JSON bundle, a PDF, or a PPTX. The executive summary is drafted from the
KPI numbers (no free text from the answers) and can be edited before
publishing.
"""
from __future__ import annotations

import io
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from xml.sax.saxutils import escape

from pptx import Presentation
from pptx.util import Inches, Pt
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib import colors
from sqlalchemy import select
from sqlalchemy.orm import Session

from analysis import kpis as kpi_engine
from backend.models import AnalysisRun, Product, PublishedReport, Response, Run, Setting, SiteObservation

# Japanese text needs a CJK font in the PDF; HeiseiKakuGo-W5 ships with reportlab (review P3-4 #2).
JP_FONT = "HeiseiKakuGo-W5"
pdfmetrics.registerFont(UnicodeCIDFont(JP_FONT))


# The 12 report items (REQ-F14). Keys are stable identifiers; titles are display names.
REPORT_ITEMS = [
    ("cover",            "表紙 / Cover"),
    ("summary",          "1. エグゼクティブサマリー / Executive summary"),
    ("headline_kpis",    "2. KPI一覧（全体・AI別・質問群別、前月比） / KPIs"),
    ("interpretation",   "3. ビッグワードの解釈 / How the AIs read 'AI PC'"),
    ("heatmap",          "4. ヒートマップ（AI×質問の推薦スコア） / Heatmap"),
    ("brand_share",      "5. 競合比較（推薦シェア） / Share of voice"),
    ("reasons",          "6. 推薦理由・非推薦理由 / Reasons"),
    ("citations",        "7. 引用元分析 / Citations"),
    ("site_actions",     "8. 競合推薦の原因になっているサイトとNext Action / Sites and next actions"),
    ("risks",            "9. リスクアラート / Risk alerts"),
    ("recommendations",  "10. 示唆とネクストアクション候補 / Recommended actions"),
    ("run_log",          "11. 実施記録 / Run log"),
    ("design_proposals", "12. 調査設計の改善提案 / Survey design proposals"),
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
    # kpis() filters to collected group A/B answers itself; it needs not_shown rows for the
    # AI Overview display rate (review P3-4 #5).
    all_rows = kpi_engine.dataset(session, run_id, ar.id if ar else None)
    rows = kpi_engine.collected(all_rows)
    kpis = kpi_engine.kpis(all_rows)
    if compare_run_id is None:
        prev = previous_run(session, run)
        compare_run_id = prev.id if prev else None
    mom = (_compare(session, run_id, compare_run_id) if compare_run_id
           else {"baseline": True, "note": "初回: ベースライン（比較なし） / First month: baseline"})
    observations = latest_observations(session, run_id)
    items: dict[str, Any] = {
        "cover": {"month": run.month, "run_id": run_id, "collector_modes": run.collector_modes or {}},
        "headline_kpis": {
            "n": kpis["n_collected"],  # collected group A/B answers, the KPI base
            "mention_rate": kpis["mention_rate"],
            "first_place_rate": kpis["first_place_rate"],
            "own_group_mention_rate": kpis["own_group_mention_rate"],
            "average_score": kpis["average_score"],
            "gpu_reading_rate": kpis["gpu_reading_rate"],
            "mention_rate_when_gpu": kpis["mention_rate_when_gpu"],
            "own_domain_citation_rate": kpis["own_domain_citation_rate"],
            "ai_overview_display_rate": kpis["ai_overview_display_rate"],
            "spec_match": spec_match(session, all_rows),
            "by_group": {g: _rates(v) for g, v in kpi_engine.breakdown(
                [r for r in all_rows if r["group"] in ("A", "B")], "group").items()},
            "vs_previous": mom,
        },
        "by_ai": {a: _rates(v) for a, v in kpi_engine.breakdown(all_rows, "ai_id").items()},
        "interpretation": _interpretation(rows),
        "heatmap": _heatmap(rows),
        "brand_share": kpis["share_of_voice"][:10],
        "reasons": _reasons(rows),
        "citations": _citations(session, run_id, rows, compare_run_id, observations),
        "site_actions": _site_actions(observations),
        "risks": risks(session, rows, kpis),
        "run_log": _run_log(session, run, all_rows, analyser),
        "design_proposals": _design_proposals(all_rows, kpis),
    }
    items["recommendations"] = _recommendations(items, kpis)
    items["month_over_month"] = mom  # kept for API callers of the earlier bundle shape
    summary = _get_summary(session, run_id)
    return ReportBundle(
        run_id=run_id, month=run.month,
        generated_at=datetime.now(timezone.utc).isoformat(),
        analyser=analyser,
        items=items,
        summary=summary,
    )


def _rates(k: dict) -> dict:
    return {"n": k["n_collected"], "mention_rate": k["mention_rate"], "first_place_rate": k["first_place_rate"],
            "average_score": k["average_score"]}


def _interpretation(rows: list[dict]) -> dict:
    """Group A (big words): how each AI read 'AI PC', and GALLERIA mentions when read as GPU."""
    out: dict[str, dict] = {}
    for r in rows:
        if r["group"] != "A":
            continue
        d = out.setdefault(r["ai_id"], {"gpu": 0, "npu": 0, "both": 0, "unclear": 0, "n": 0, "gpu_read_named": 0})
        d[r["interpretation"] or "unclear"] += 1
        d["n"] += 1
        if r["interpretation"] in ("gpu", "both") and r["galleria_score"] != 0:
            d["gpu_read_named"] += 1
    return out


def _heatmap(rows: list[dict]) -> dict:
    """AI × question: mean GALLERIA score and mean own-group score over attempts (spec item 4)."""
    cells: dict[str, dict[str, list]] = {}
    for r in rows:
        if r["group"] not in ("A", "B"):
            continue
        c = cells.setdefault(r["question_id"], {}).setdefault(r["ai_id"], [[], []])
        c[0].append(r["galleria_score"])
        c[1].append(r["own_group_score"])
    return {q: {ai: {"galleria": _mean(v[0]), "own_group": _mean(v[1]), "n": len(v[0])} for ai, v in sorted(ais.items())}
            for q, ais in sorted(cells.items())}


def _mean(xs: list) -> float | None:
    return round(sum(xs) / len(xs), 2) if xs else None


def _reasons(rows: list[dict], top: int = 3) -> dict:
    """Most frequent reasons the AIs gave, for GALLERIA and the most-named competitors (spec item 6)."""
    by_brand: dict[str, Counter] = {}
    for r in rows:
        for brand, reason in (r.get("reasons") or {}).items():
            if brand.startswith("_") or not reason:
                continue
            by_brand.setdefault(brand, Counter())[reason] += 1
    order = ["GALLERIA"] + [b for b, _ in sorted(by_brand.items(), key=lambda kv: -sum(kv[1].values())) if b != "GALLERIA"]
    return {b: [{"reason": t, "answers": n} for t, n in by_brand[b].most_common(top)]
            for b in order[:6] if b in by_brand}


def _citations(session: Session, run_id: int, rows: list[dict], compare_run_id: int | None,
               observations: list[SiteObservation]) -> dict:
    """Spec item 7: top 20 URLs, counts by category, third-party pages without GALLERIA,
    own domain cited but GALLERIA not named (per AI), new and dropped URLs."""
    urls = {c["url"] for r in rows for c in r["citations"] if c["url"]}
    prev_urls: set[str] = set()
    if compare_run_id:
        ar = kpi_engine.latest_analysis(session, compare_run_id)
        prev_urls = {c["url"] for r in kpi_engine.collected(kpi_engine.dataset(session, compare_run_id, ar.id if ar else None))
                     for c in r["citations"] if c["url"]}
    cited_not_named = Counter(r["ai_id"] for r in rows if r["own_domain_cited"] and r["galleria_score"] == 0)
    return {
        "top_urls": kpi_engine.top_urls(rows, limit=20),
        "by_citation_type": dict(Counter(c["type"] or "unknown" for r in rows for c in r["citations"] if c["url"])),
        "by_site_category": dict(Counter(o.site_category for o in observations)),
        "third_party_without_galleria": [o.url_canonical for o in observations
                                         if o.site_category in ("major_media", "affiliate") and o.galleria_listed is False],
        "cited_not_named_by_ai": dict(cited_not_named),
        "new_urls": sorted(urls - prev_urls) if compare_run_id else [],
        "dropped_urls": sorted(prev_urls - urls),
    }


def latest_per_url(observations: Iterable[SiteObservation]) -> list[SiteObservation]:
    """One observation per (run, URL): a URL re-surveyed in the same run keeps only its latest
    observation (BUG-030). Sorted most important first."""
    latest: dict[tuple[int, str], SiteObservation] = {}
    for o in observations:
        key = (o.run_id, o.url_canonical)
        if key not in latest or o.id > latest[key].id:
            latest[key] = o
    return sorted(latest.values(), key=lambda o: (o.priority, -o.citation_count))


def latest_observations(session: Session, run_id: int) -> list[SiteObservation]:
    """One observation per URL for this run: the latest survey wins (BUG-030)."""
    return latest_per_url(session.scalars(select(SiteObservation).where(SiteObservation.run_id == run_id)
                                          .order_by(SiteObservation.id)))


def _site_actions(observations: list[SiteObservation]) -> dict:
    """Spec item 8: sites likely driving competitor recommendations, and the top 10 next actions."""
    def row(o: SiteObservation) -> dict:
        return {"url": o.url_canonical, "category": o.site_category, "contribution": o.contribution,
                "matched_competitors": o.matched_competitors, "consecutive_months": o.consecutive_months,
                "galleria_listed": o.galleria_listed, "next_action": o.next_action, "priority": o.priority}
    driving = [o for o in observations if o.galleria_listed is False and o.contribution in ("strong", "medium")]
    driving.sort(key=lambda o: (o.priority, -o.consecutive_months, -o.citation_count))
    return {"driving_competitors": [row(o) for o in driving], "next_actions": [row(o) for o in observations[:10]]}


def _quote(text: str, needles: tuple[str, ...], width: int = 80) -> str:
    """The passage around the first needle found; the start of the answer if none is."""
    for needle in needles:
        i = text.find(needle)
        if i >= 0:
            return text[max(0, i - width // 2): i + width // 2]
    return text[:width]


def risks(session: Session, rows: list[dict], kpis: dict) -> dict:
    """Spec item 9: misinformation, outdated information and negative mentions with AI, question
    and the quoted words."""
    alerts = []
    for r in rows:
        negative = r["galleria_score"] == -1 or r["own_group_score"] == -1
        if not r["misinformation"] and not negative:
            continue
        text = session.get(Response, r["response_id"]).text or ""
        for m in r["misinformation"]:
            alerts.append({"ai": r["ai_id"], "question": r["question_id"], "kind": m.get("kind", ""),
                           "quote": m.get("text", "")[:120]})
        if negative:
            alerts.append({"ai": r["ai_id"], "question": r["question_id"], "kind": "negative_mention",
                           "quote": _quote(text, ("GALLERIA", "ガレリア", "ドスパラ"))})
    notes = []
    if kpis.get("n_collected", 0) < 10:
        notes.append("Small sample: fewer than 10 collected answers")
    review = sum(1 for r in rows if r.get("needs_review"))
    if review:
        notes.append(f"{review} answers flagged for review")
    return {"alerts": alerts, "notes": notes}


def spec_match(session: Session, rows: list[dict]) -> dict:
    """Share of answers whose recommended VRAM a GALLERIA main configuration meets (spec KPI).
    Needs the products table (Settings)."""
    vram = [p.vram_gb for p in session.scalars(select(Product).where(Product.brand == "GALLERIA")) if p.vram_gb]
    asked = [max(r["specs"]["vram_gb"]) for r in rows
             if r["status"] == "ok" and r["group"] in ("A", "B") and (r.get("specs") or {}).get("vram_gb")]
    if not vram:
        return {"value": None, "n": len(asked), "note": "products table is empty: add GALLERIA configurations in Settings"}
    k = sum(1 for v in asked if max(vram) >= v)
    return {"k": k, "n": len(asked), "value": (k / len(asked)) if asked else None}


def _run_log(session: Session, run: Run, all_rows: list[dict], analyser: str) -> dict:
    """Spec item 10/11: AIs, collector modes, collected / not collected with reasons, time per AI."""
    per_ai: dict[str, Counter] = defaultdict(Counter)
    reasons: dict[str, Counter] = defaultdict(Counter)
    for r in all_rows:
        per_ai[r["ai_id"]][r["status"]] += 1
        if r["status"] not in ("ok", "not_shown"):
            reasons[r["ai_id"]][session.get(Response, r["response_id"]).status_reason or r["status"]] += 1
    return {
        "ais": sorted(per_ai), "collector_modes": run.collector_modes or {}, "status_by_ai": {a: dict(c) for a, c in per_ai.items()},
        "not_collected_reasons": {a: dict(c) for a, c in reasons.items()}, "timings": run.ai_timings or {},
        "analyser": analyser,
        "method": "Rates on collected group A/B answers; not shown / not collected excluded; 95% Wilson ranges; "
                  "changes marked notable only when a Fisher test gives p < 0.05.",
    }


def _design_proposals(all_rows: list[dict], kpis: dict) -> list[str]:
    """Spec: changes to the survey design are proposed here, never applied by the tool."""
    out = []
    by_q: dict[str, list] = {}
    for r in all_rows:
        by_q.setdefault(r["question_id"], []).append(r["status"])
    for q, st in sorted(by_q.items()):
        if st and all(s != "ok" for s in st):
            out.append(f"{q}: no answer was collected this month ({', '.join(sorted(set(st)))}); check the question or the collector")
    d = kpis.get("ai_overview_display_rate") or {}
    if d.get("n") and d.get("value") is not None and d["value"] < 0.3:
        out.append(f"AI Overview appeared for only {d['k']}/{d['n']} questions; consider adding wording that triggers it")
    if kpis.get("n_collected", 0) < 20:
        out.append("Fewer than 20 collected answers in groups A/B: consider two attempts per question")
    return out


def _recommendations(items: dict, kpis: dict) -> list[dict]:
    """Spec item 9/10: up to 3 next-action candidates, each with the data behind it."""
    recs = []
    driving = items["site_actions"]["driving_competitors"]
    if driving:
        d = driving[0]
        recs.append({"action": f"{d['url']} への掲載・記事施策（{d['next_action']}）",
                     "evidence": f"GALLERIA not listed; contribution {d['contribution']}; "
                                 f"competitors {', '.join(d['matched_competitors']) or '-'}; {d['consecutive_months']} month(s) in a row"})
    if kpis.get("cited_not_named"):
        recs.append({"action": "引用された自社ページに用途別のGALLERIA推奨機種とVRAM別の目安を明記",
                     "evidence": f"{kpis['cited_not_named']} answers cited dospara.co.jp / galleria.net without naming GALLERIA"})
    g = kpis.get("gpu_reading_rate") or {}
    if g.get("n") and g.get("value") is not None and g["value"] < 0.6:
        recs.append({"action": "「AI PC」をGPU用途で訴求するページ・比較記事への掲載",
                     "evidence": f"big-word questions read as GPU PCs in {g['k']}/{g['n']} answers"})
    m = kpis.get("mention_rate_when_gpu") or {}
    if len(recs) < 3 and m.get("n") and m.get("value") is not None and m["value"] < 0.5:
        recs.append({"action": "GPU型として答えられた質問でGALLERIAが出るよう、AI用途の推奨構成ページを強化",
                     "evidence": f"GALLERIA named in {m['k']}/{m['n']} answers that read 'AI PC' as GPU PCs"})
    return recs[:3]


def previous_run(session: Session, run: Run) -> Run | None:
    """The latest earlier month that has been collected or imported."""
    return session.scalar(select(Run).where(Run.month < run.month, Run.status != "collecting")
                          .order_by(Run.month.desc(), Run.id.desc()))


def _compare(session: Session, run_id: int, compare_run_id: int) -> dict:
    """Current month vs an earlier month; change = current − previous (review P3-4 #11)."""
    ar_cur = kpi_engine.latest_analysis(session, run_id)
    ar_prev = kpi_engine.latest_analysis(session, compare_run_id)
    cur = kpi_engine.kpis(kpi_engine.dataset(session, run_id, ar_cur.id if ar_cur else None))
    prev = kpi_engine.kpis(kpi_engine.dataset(session, compare_run_id, ar_prev.id if ar_prev else None))
    prev_run = session.get(Run, compare_run_id)
    return {"previous_run_id": compare_run_id, "previous_month": prev_run.month if prev_run else "",
            "current": cur, "previous": prev, "diff": kpi_engine.compare(prev, cur)}


def bundle_to_dict(b: ReportBundle) -> dict:
    return {"run_id": b.run_id, "month": b.month, "generated_at": b.generated_at, "analyser": b.analyser,
            "summary": b.summary, "items": b.items}


def bundle_from_dict(d: dict) -> ReportBundle:
    return ReportBundle(run_id=d["run_id"], month=d["month"], generated_at=d["generated_at"],
                        analyser=d["analyser"], items=d["items"], summary=d.get("summary", ""))


def latest_published(session: Session, run_id: int) -> PublishedReport | None:
    return session.scalar(select(PublishedReport).where(PublishedReport.run_id == run_id)
                          .order_by(PublishedReport.id.desc()))


def load_report(session: Session, run_id: int, draft: bool = False) -> tuple[ReportBundle, bool]:
    """The published (frozen) report if there is one, else a live draft (review P3-4 #3).
    Returns (bundle, is_published)."""
    if not draft:
        pub = latest_published(session, run_id)
        if pub is not None and "report" in (pub.payload or {}):
            return bundle_from_dict(pub.payload["report"]), True
    return build_bundle(session, run_id), False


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
    gmr = (k.get("mention_rate") or {}).get("value")
    gfpr = (k.get("first_place_rate") or {}).get("value")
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
    risks = bundle.items.get("risks") or {}
    notes = risks.get("notes", []) if isinstance(risks, dict) else list(risks)
    if notes:
        lines.append("注意: " + "; ".join(notes))
    return "\n".join(lines)


# Renderers --------------------------------------------------------------------

def _pct(rate: Any) -> str:
    if not isinstance(rate, dict) or rate.get("value") is None:
        return "-"
    lo, hi = rate.get("low"), rate.get("high")
    rng = f" [{lo * 100:.0f}–{hi * 100:.0f}%]" if lo is not None and hi is not None else ""
    k = f" ({rate['k']}/{rate['n']})" if "k" in rate else ""
    return f"{rate['value'] * 100:.1f}%{k}{rng}"


def _spec_match_text(spec: dict) -> str:
    if spec.get("value") is not None:
        return _pct(spec)
    return spec.get("note", "-")


def section(bundle: ReportBundle, key: str) -> tuple[list[str], tuple[list[str], list[list]] | None]:
    """(text lines, optional table) for one report item; shared by the PDF and PPTX renderers.
    A report published before an item existed or changed shape still renders: that item shows
    its stored values instead of failing the whole download (frozen reports are never rebuilt)."""
    try:
        return _section(bundle, key)
    except (KeyError, TypeError, AttributeError, IndexError):
        stored = bundle.items.get(key)
        if stored is None:
            return ["(not part of this report when it was published)"], None
        return ["(stored in an earlier report format)", str(stored)[:2000]], None


def _section(bundle: ReportBundle, key: str) -> tuple[list[str], tuple[list[str], list[list]] | None]:
    it = bundle.items
    if key == "cover":
        return [f"調査月 / Month: {bundle.month}", f"Run: {bundle.run_id}", f"生成 / Generated: {bundle.generated_at}",
                f"Analyser: {bundle.analyser}"], None
    if key == "summary":
        return (bundle.summary or draft_summary_from_numbers(bundle)).splitlines() or ["(no summary)"], None
    if key == "headline_kpis":
        h = it["headline_kpis"]
        lines = [f"n = {h['n']} collected answers (groups A/B)",
                 f"GALLERIA言及率 / mention rate: {_pct(h['mention_rate'])}",
                 f"首位推薦率 / first-place rate: {_pct(h['first_place_rate'])}",
                 f"自社関連を含む言及率 / own-group rate: {_pct(h['own_group_mention_rate'])}",
                 f"平均推薦スコア / average score: {h['average_score'] if h['average_score'] is not None else '-'}",
                 f"GPU型解釈率 / big words read as GPU: {_pct(h['gpu_reading_rate'])}",
                 f"GPU型での言及率 / mention when read as GPU: {_pct(h['mention_rate_when_gpu'])}",
                 f"自社ドメイン引用率 / own-domain citation rate: {_pct(h['own_domain_citation_rate'])}",
                 f"AI概要の表示率 / AI Overview display rate: {_pct(h['ai_overview_display_rate'])}",
                 f"推奨スペックとの合致度 / spec match: {_spec_match_text(h['spec_match'])}"]
        mom = h["vs_previous"]
        if mom.get("baseline"):
            lines.append("前月比: ベースライン / baseline (first month)")
        else:
            for name, d in (mom.get("diff") or {}).items():
                if d.get("change") is not None:
                    flag = " ★notable" if d.get("notable") else ""
                    lines.append(f"前月比 {name}: {d['change'] * 100:+.1f} pt (p={d['p']:.2f}){flag} vs {mom['previous_month']}")
        table = (["AI / group", "n", "mention", "first place", "avg score"],
                 [[k, v["n"], _pct(v["mention_rate"]), _pct(v["first_place_rate"]),
                   v["average_score"] if v["average_score"] is not None else "-"]
                  for k, v in list(it["by_ai"].items()) + [(f"group {g}", v) for g, v in h["by_group"].items()]])
        return lines, table
    if key == "interpretation":
        rows = [[ai, d["n"], d["gpu"], d["npu"], d["both"], d["unclear"], d["gpu_read_named"]] for ai, d in it["interpretation"].items()]
        return ["Group A (big words): how each AI read 'AI PC'"], (["AI", "n", "GPU", "NPU", "both", "unclear", "GALLERIA when GPU"], rows)
    if key == "heatmap":
        ais = sorted({a for q in it["heatmap"].values() for a in q})
        rows = [[q] + [f"{v[a]['galleria']} / {v[a]['own_group']}" if a in v else "-" for a in ais] for q, v in it["heatmap"].items()]
        return ["Cell = GALLERIA score / own-group score (mean over attempts; −1 to 3)"], (["Question"] + ais, rows)
    if key == "brand_share":
        return [], (["Brand", "answers", "share"], [[b["brand"], b["answers"], f"{b['share'] * 100:.1f}%"] for b in it["brand_share"]])
    if key == "reasons":
        rows = [[b, r["reason"], r["answers"]] for b, rs in it["reasons"].items() for r in rs]
        if not rows:
            return ["(no reasons recorded: run the analysis with the local model)"], None
        return [], (["Brand", "reason", "answers"], rows)
    if key == "citations":
        c = it["citations"]
        lines = [f"By citation type: {c['by_citation_type']}", f"By site category: {c['by_site_category']}",
                 f"Own domain cited, GALLERIA not named (by AI): {c['cited_not_named_by_ai'] or '-'}",
                 f"Third-party pages without GALLERIA: {len(c['third_party_without_galleria'])}",
                 f"New URLs: {len(c['new_urls'])} · dropped URLs: {len(c['dropped_urls'])}"]
        return lines, (["URL", "type", "count", "AIs", "questions"],
                       [[u["url"], u["type"], u["count"], ",".join(u["ais"]), ",".join(u["questions"])] for u in c["top_urls"]])
    if key == "site_actions":
        sa = it["site_actions"]
        lines = [f"Sites likely driving competitor recommendations (GALLERIA not listed, strong/medium): {len(sa['driving_competitors'])}"]
        lines += [f"• {d['url']} — {d['contribution']}, {', '.join(d['matched_competitors']) or '-'}, {d['consecutive_months']} month(s)"
                  for d in sa["driving_competitors"][:10]]
        return lines, (["Priority", "URL", "category", "next action"],
                       [[o["priority"], o["url"], o["category"], o["next_action"]] for o in sa["next_actions"]])
    if key == "risks":
        r = it["risks"]
        if not r["alerts"]:
            return r["notes"] or ["No risk alerts"], None
        return r["notes"], (["AI", "question", "kind", "quote"],
                            [[a["ai"], a["question"], a["kind"], a["quote"]] for a in r["alerts"]])
    if key == "recommendations":
        recs = it["recommendations"]
        return [f"{i}. {x['action']} — 根拠 / evidence: {x['evidence']}" for i, x in enumerate(recs, 1)] or ["No candidates this month"], None
    if key == "run_log":
        rl = it["run_log"]
        lines = [f"AIs: {', '.join(rl['ais'])}", f"Collector modes: {rl['collector_modes']}", f"Analyser: {rl['analyser']}", rl["method"]]
        rows = [[a, st.get("ok", 0), st.get("not_shown", 0), sum(v for k, v in st.items() if k not in ("ok", "not_shown")),
                 "; ".join(f"{k} ({v})" for k, v in rl["not_collected_reasons"].get(a, {}).items()) or "-",
                 f"{rl['timings'].get(a, {}).get('start', '-')} → {rl['timings'].get(a, {}).get('end', '-')}"]
                for a, st in rl["status_by_ai"].items()]
        return lines, (["AI", "collected", "not shown", "not collected", "reasons", "time"], rows)
    if key == "design_proposals":
        return it["design_proposals"] or ["No proposals this month"], None
    return [str(it.get(key, ""))], None


def render_pdf(bundle: ReportBundle) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=15 * mm, bottomMargin=15 * mm)
    styles = getSampleStyleSheet()
    for name in ("Heading2", "BodyText"):
        styles[name].fontName = JP_FONT
        styles[name].wordWrap = "CJK"
    cell = styles["BodyText"].clone("cell", fontSize=7.5, leading=9)
    story: list = []
    for key, title in REPORT_ITEMS:
        story.append(Paragraph(escape(title), styles["Heading2"]))
        lines, table = section(bundle, key)
        for line in lines:
            story.append(Paragraph(escape(str(line)), styles["BodyText"]))  # text is data, never markup
        if table:
            cols, rows = table
            data = [[Paragraph(escape(str(c)), cell) for c in cols]] + \
                   [[Paragraph(escape(str(v)), cell) for v in r] for r in rows[:40]]
            t = Table(data, repeatRows=1)
            t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#D0D5DD")),
                                   ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E6F4F2")),
                                   ("VALIGN", (0, 0), (-1, -1), "TOP")]))
            story += [Spacer(1, 4), t]
        story.append(Spacer(1, 10))
    doc.build(story)
    return buf.getvalue()


def render_pptx(bundle: ReportBundle) -> bytes:
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    for key, title in REPORT_ITEMS:
        slide = prs.slides.add_slide(prs.slide_layouts[5])  # Title Only
        slide.shapes.title.text = title
        lines, table = section(bundle, key)
        top = Inches(1.3)
        if lines:
            box = slide.shapes.add_textbox(Inches(0.5), top, Inches(12.3), Inches(2.2 if table else 5.8))
            tf = box.text_frame
            tf.word_wrap = True
            tf.text = "\n".join(str(x) for x in lines[:14])
            for para in tf.paragraphs:
                for r in para.runs:
                    r.font.size = Pt(12)
            top = Inches(3.6) if table else top
        if table:
            cols, rows = table
            rows = rows[:12]
            shape = slide.shapes.add_table(len(rows) + 1, len(cols), Inches(0.5), top, Inches(12.3),
                                           Inches(0.3) * (len(rows) + 1))
            for j, c in enumerate(cols):
                shape.table.cell(0, j).text = str(c)
            for i, r in enumerate(rows, start=1):
                for j, v in enumerate(r):
                    shape.table.cell(i, j).text = str(v)[:120]
            for row in shape.table.rows:
                for c in row.cells:
                    for p in c.text_frame.paragraphs:
                        for run in p.runs:
                            run.font.size = Pt(10)
    out = io.BytesIO()
    prs.save(out)
    return out.getvalue()
