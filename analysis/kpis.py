"""KPI engine (T-011): spec KPIs on groups A and B, excluding not_shown and not-collected answers,
each rate with n and a Wilson 95% range; Fisher exact test for 'notable' changes."""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.models import (
    AnalysisRun, BrandMention, Citation, Override, Question, QuestionVersion, Response, ResponseLabel,
)

from .labels import OWN_GROUP


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, (c - r) / d), min(1.0, (c + r) / d))


def fisher_p(a: int, n1: int, b: int, n2: int) -> float:
    """Two-sided Fisher exact test for k1/n1 vs k2/n2."""
    if n1 == 0 or n2 == 0:
        return 1.0
    total, k = n1 + n2, a + b

    def prob(x: int) -> float:
        return math.comb(k, x) * math.comb(total - k, n1 - x) / math.comb(total, n1)

    p_observed = prob(a)
    probs = (prob(x) for x in range(max(0, k - n2), min(k, n1) + 1))
    return min(1.0, sum(p for p in probs if p <= p_observed + 1e-12))


@dataclass
class Rate:
    k: int
    n: int

    def to_dict(self) -> dict:
        lo, hi = wilson(self.k, self.n)
        return {"k": self.k, "n": self.n, "value": (self.k / self.n) if self.n else None, "low": lo, "high": hi}


def latest_analysis(session: Session, run_id: int) -> AnalysisRun | None:
    return session.scalar(select(AnalysisRun).where(AnalysisRun.run_id == run_id, AnalysisRun.source == "analyser")
                          .order_by(AnalysisRun.id.desc()))


# Fields a person may correct on an answer, with the values allowed (review P3-4 #6).
OVERRIDE_FIELDS = {
    "interpretation": ("gpu", "npu", "both", "unclear"),
    "galleria_score": (-1, 0, 1, 2, 3),
    "own_group_score": (-1, 0, 1, 2, 3),
    "sentiment": ("positive", "neutral", "negative"),
}


def validate_override(field: str, value) -> None:
    allowed = OVERRIDE_FIELDS.get(field)
    if allowed is None:
        raise ValueError(f"field must be one of {sorted(OVERRIDE_FIELDS)}")
    if isinstance(value, bool) or value not in allowed:
        raise ValueError(f"{field} must be one of {list(allowed)}")


def _overrides(session: Session) -> dict[tuple, object]:
    """Corrections to answer labels, keyed (natural_key, field). Only target response_label."""
    return {(o.natural_key, o.field): o.value.get("v")
            for o in session.scalars(select(Override).where(Override.target == "response_label"))}


def apply_overrides(row: dict, response_id: int, ov: dict) -> dict:
    """Apply corrections to one answer row in place; the one function every view uses."""
    key = f"response:{response_id}"
    for fld in OVERRIDE_FIELDS:
        if (key, fld) in ov:
            row[fld] = ov[(key, fld)]
            row.setdefault("overridden", []).append(fld)
    return row


def dataset(session: Session, run_id: int, analysis_run_id: int | None = None, ai_ids=None, groups=None,
            question_ids=None) -> list[dict]:
    """One row per answer with labels (corrections applied) for filtering and KPIs."""
    ar = session.get(AnalysisRun, analysis_run_id) if analysis_run_id else latest_analysis(session, run_id)
    q = (select(Response, QuestionVersion, Question)
         .join(QuestionVersion, Response.question_version_id == QuestionVersion.id)
         .join(Question, QuestionVersion.question_id == Question.id)
         .where(Response.run_id == run_id))
    rows = session.execute(q).all()
    labels = {}
    mentions: dict[int, list] = defaultdict(list)
    if ar:
        labels = {l.response_id: l for l in session.scalars(select(ResponseLabel).where(ResponseLabel.analysis_run_id == ar.id))}
        for m in session.scalars(select(BrandMention).where(BrandMention.analysis_run_id == ar.id)):
            mentions[m.response_id].append(m)
    cites: dict[int, list] = defaultdict(list)
    ids = [r.id for r, _, _ in rows]
    if ids:
        for c in session.scalars(select(Citation).where(Citation.response_id.in_(ids))):
            cites[c.response_id].append(c)
    ov = _overrides(session)
    # wording identity for 'comparable only': minor fixes keep the previous wording's number
    major: dict[int, int] = {}
    for q_id in {ques.id for _, _, ques in rows}:
        n = 0
        for v in session.scalars(select(QuestionVersion).where(QuestionVersion.question_id == q_id)
                                 .order_by(QuestionVersion.version)):
            if not (v.minor and n):
                n += 1
            major[v.id] = n
    out = []
    for resp, qv, ques in rows:
        if ai_ids and resp.ai_id not in ai_ids:
            continue
        if groups and ques.group not in groups:
            continue
        if question_ids and ques.id not in question_ids:
            continue
        lab = labels.get(resp.id)
        row = {
            "response_id": resp.id, "ai_id": resp.ai_id, "question_id": ques.id, "group": ques.group,
            "question_version": qv.version, "minor": qv.minor, "wording": major.get(qv.id, qv.version),
            "tags": ques.tags or [], "collector_mode": resp.collector_mode,
            "attempt": resp.attempt, "status": resp.status,
            "interpretation": lab.interpretation if lab else None,
            "galleria_score": lab.galleria_score if lab else 0,
            "own_group_score": lab.own_group_score if lab else 0,
            "galleria_rank": lab.galleria_rank if lab else None,
            "own_domain_cited": lab.own_domain_cited if lab else False,
            "sentiment": lab.sentiment if lab else None,
            "misinformation": lab.misinformation if lab else [],
            "reasons": lab.reasons if lab else {},
            "specs": lab.specs if lab else {},
            "needs_review": lab.needs_review if lab else False,
            "brands": {m.brand: {"rank": m.rank, "score": m.score, "recommended": m.recommended} for m in mentions[resp.id]},
            "citations": [{"url": c.url_canonical, "domain": c.domain, "type": c.citation_type, "special": c.special,
                           "galleria_nearby": c.galleria_nearby} for c in cites[resp.id]],
        }
        out.append(apply_overrides(row, resp.id, ov))
    return out


def comparable_only(rows: list[dict]) -> list[dict]:
    """Drop questions whose wording changed between the rows' months (minor fixes still count
    as the same wording). REQ-F3."""
    seen: dict[str, set] = defaultdict(set)
    for r in rows:
        seen[r["question_id"]].add(r["wording"])
    return [r for r in rows if len(seen[r["question_id"]]) == 1]


def collected(rows):
    return [r for r in rows if r["status"] == "ok"]


def _galleria_named(row: dict) -> bool:
    return row["galleria_score"] != 0


def _own_group_named(row: dict) -> bool:
    if "own_group_score" in row.get("overridden", ()):  # a correction decides (review P3-4 #6)
        return row["own_group_score"] != 0
    return row["own_group_score"] != 0 or any(b in OWN_GROUP for b in row["brands"])


def _gpu_reading(row: dict) -> bool:
    return row["interpretation"] in ("gpu", "both")


def kpis(rows: list[dict]) -> dict:
    """Spec KPIs on groups A and B (C is qualitative)."""
    ab = collected([r for r in rows if r["group"] in ("A", "B")])

    def rate(pred, base: list[dict] = ab) -> dict:
        return Rate(sum(1 for r in base if pred(r)), len(base)).to_dict()

    a_rows = [r for r in ab if r["group"] == "A"]
    gpu_rows = [r for r in a_rows if _gpu_reading(r)]
    cited = [r for r in ab if any(c["url"] for c in r["citations"])]
    brand_counts = Counter(b for r in ab for b in r["brands"])
    total_mentions = sum(brand_counts.values())
    share = [{"brand": b, "answers": n, "share": n / total_mentions if total_mentions else 0}
             for b, n in brand_counts.most_common()]
    scores = [r["galleria_score"] for r in ab]
    # AI Overview (A3) display rate: not_shown counts in the denominator here only
    a3 = [r for r in rows if r["ai_id"] == "A3" and r["group"] in ("A", "B") and r["status"] in ("ok", "not_shown")]
    return {
        "n_collected": len(ab),
        "mention_rate": rate(_galleria_named),
        "own_group_mention_rate": rate(_own_group_named),
        "first_place_rate": rate(lambda r: r["galleria_score"] == 3),
        "average_score": (sum(scores) / len(scores)) if scores else None,
        "gpu_reading_rate": rate(_gpu_reading, a_rows),
        "mention_rate_when_gpu": rate(_galleria_named, gpu_rows),
        "own_domain_citation_rate": rate(lambda r: r["own_domain_cited"], cited),
        "cited_not_named": sum(1 for r in ab if r["own_domain_cited"] and not _galleria_named(r)),
        "ai_overview_display_rate": rate(lambda r: r["status"] == "ok", a3),
        "share_of_voice": share,
    }


def breakdown(rows: list[dict], by: str) -> dict:
    groups: dict = defaultdict(list)
    for r in rows:
        groups[r[by]].append(r)
    return {key: kpis(group_rows) for key, group_rows in sorted(groups.items())}


def top_domains(rows: list[dict], limit: int = 10) -> list[dict]:
    counts = Counter((c["domain"], c["type"]) for r in collected(rows) for c in r["citations"] if c["domain"])
    return [{"domain": d, "type": t, "count": n} for (d, t), n in counts.most_common(limit)]


def top_urls(rows: list[dict], limit: int = 20) -> list[dict]:
    agg: dict[str, dict] = {}
    for r in collected(rows):
        for c in r["citations"]:
            if not c["url"]:
                continue
            entry = agg.setdefault(c["url"], {"url": c["url"], "domain": c["domain"], "type": c["type"], "count": 0,
                                              "ais": set(), "questions": set()})
            entry["count"] += 1
            entry["ais"].add(r["ai_id"])
            entry["questions"].add(r["question_id"])
    top = sorted(agg.values(), key=lambda e: -e["count"])[:limit]
    return [{**e, "ais": sorted(e["ais"]), "questions": sorted(e["questions"])} for e in top]


def compare(base: dict, other: dict) -> dict:
    """Change per rate KPI with a Fisher p-value; 'notable' when p < 0.05."""
    out = {}
    for name, b in base.items():
        o = other.get(name)
        if not (isinstance(b, dict) and "k" in b and isinstance(o, dict)):
            continue
        p = fisher_p(b["k"], b["n"], o["k"], o["n"])
        change = None
        if b["value"] is not None and o["value"] is not None:
            change = o["value"] - b["value"]
        out[name] = {"base": b, "compare": o, "change": change, "p": p, "notable": p < 0.05}
    return out
