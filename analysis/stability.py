"""揺れ確認 (stability) view — kit feature from shared/schemas.md.

Groups responses by (run_id, ai_id, question_id) and reports whether the GALLERIA
score and mention status agree across attempts. Attempt 2+ never enters the main
KPIs (D-008); this view is where the extra attempts earn their keep.
"""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.models import (
    AnalysisRun,
    Question,
    QuestionVersion,
    Response,
    ResponseLabel,
)


@dataclass
class StabilityRow:
    run_id: int
    month: str
    ai_id: str
    question_id: str
    attempts: int
    galleria_scores: list[int]
    mentions: list[bool]
    agree: bool  # True when every attempt returns the same (mention, score)

    def asdict(self) -> dict:
        return {
            "run_id": self.run_id,
            "month": self.month,
            "ai_id": self.ai_id,
            "question_id": self.question_id,
            "attempts": self.attempts,
            "galleria_scores": self.galleria_scores,
            "mentions": self.mentions,
            "agree": self.agree,
            "result": "一致" if self.agree else "不一致",
        }


def _latest_analysis_run(session: Session, run_id: int) -> int | None:
    return session.scalar(
        select(AnalysisRun.id)
        .where(AnalysisRun.run_id == run_id)
        .order_by(AnalysisRun.id.desc())
        .limit(1)
    )


def stability_rows(session: Session, run_id: int) -> list[StabilityRow]:
    """Per-(ai, question) stability for one run. Groups with only 1 attempt are omitted."""
    ar = _latest_analysis_run(session, run_id)
    if ar is None:
        return []
    rows = session.execute(
        select(Response, ResponseLabel, Question.id, QuestionVersion.text, Response.ai_id)
        .join(QuestionVersion, Response.question_version_id == QuestionVersion.id)
        .join(Question, QuestionVersion.question_id == Question.id)
        .outerjoin(
            ResponseLabel,
            (ResponseLabel.response_id == Response.id)
            & (ResponseLabel.analysis_run_id == ar),
        )
        .where(Response.run_id == run_id, Response.status == "ok")
        .order_by(Response.ai_id, Question.id, Response.attempt)
    ).all()
    buckets: dict[tuple[str, str], list[tuple[int, int, bool]]] = {}
    for resp, label, qid, _qtext, _ai in rows:
        if label is None:
            continue
        mention = label.galleria_score != 0 or (label.galleria_rank is not None)
        buckets.setdefault((resp.ai_id, qid), []).append(
            (resp.attempt, label.galleria_score, mention)
        )
    run_month = session.scalar(select(Response.run_id).where(Response.run_id == run_id).limit(1))
    # Prefer the run's own month label — a single query is enough.
    from backend.models import Run  # local import to avoid a cycle

    month = session.get(Run, run_id).month if run_month is not None else ""
    out: list[StabilityRow] = []
    for (ai_id, qid), items in buckets.items():
        if len(items) < 2:
            continue
        items.sort()
        scores = [s for _, s, _ in items]
        mentions = [m for _, _, m in items]
        agree = len(set(scores)) == 1 and len(set(mentions)) == 1
        out.append(StabilityRow(
            run_id=run_id, month=month, ai_id=ai_id, question_id=qid,
            attempts=len(items), galleria_scores=scores, mentions=mentions, agree=agree,
        ))
    out.sort(key=lambda r: (r.ai_id, r.question_id))
    return out


def stability_summary(rows: list[StabilityRow]) -> dict:
    """Aggregate 揺れ確認 across rows: how many groups, how many disagreed."""
    total = len(rows)
    disagreed = sum(1 for r in rows if not r.agree)
    return {
        "total_groups": total,
        "disagree_groups": disagreed,
        "agree_rate": {"k": total - disagreed, "n": total,
                       "value": None if total == 0 else round((total - disagreed) / total, 4)},
    }
