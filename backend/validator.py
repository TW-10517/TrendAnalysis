"""Pre-finish validator — kit-grade invariants from check_aggregate.py (D-014 follow-up).

Runs against the current state of a run and returns a list of problems. The /finish
endpoint calls this first and refuses to flip the run to `collected` unless the caller
explicitly passes force=true (mirrors the kit launcher's "要確認が残ったまま確定するか" prompt).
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
class Problem:
    key: str           # "A1-Q05-1" style, matches the progress endpoint's current.key
    kind: str          # score_without_mention / mention_without_score / c_group_has_score / duplicate_top_pick
    detail: str

    def asdict(self) -> dict:
        return {"key": self.key, "kind": self.kind, "detail": self.detail}


def _latest_analysis_run(session: Session, run_id: int) -> int | None:
    return session.scalar(
        select(AnalysisRun.id)
        .where(AnalysisRun.run_id == run_id)
        .order_by(AnalysisRun.id.desc())
        .limit(1)
    )


def validate_run(session: Session, run_id: int) -> list[Problem]:
    ar = _latest_analysis_run(session, run_id)
    if ar is None:
        return []  # nothing labelled yet — the analyser hasn't run; nothing to validate here
    rows = session.execute(
        select(Response, ResponseLabel, Question.id, Question.group)
        .join(QuestionVersion, Response.question_version_id == QuestionVersion.id)
        .join(Question, QuestionVersion.question_id == Question.id)
        .outerjoin(
            ResponseLabel,
            (ResponseLabel.response_id == Response.id)
            & (ResponseLabel.analysis_run_id == ar),
        )
        .where(Response.run_id == run_id, Response.status == "ok")
    ).all()
    problems: list[Problem] = []
    # Per-response invariants (BR-2 and kit schemas.md §1):
    for resp, label, qid, group in rows:
        if label is None:
            continue
        key = f"{resp.ai_id}-{qid}-{resp.attempt}"
        is_c_group = qid.startswith("N") or group == "C"
        mentioned = label.galleria_score != 0 or label.galleria_rank is not None
        # 1. C-group questions (named brand): GALLERIA score must be 0 — the question names it.
        if is_c_group and label.galleria_score not in (0,):
            problems.append(Problem(key, "c_group_has_score",
                                    f"C群なのに GALLERIAスコア={label.galleria_score}"))
        # 2. Score without mention: score ≠ 0 but galleria_rank is None and score isn't -1
        #    (-1 is allowed without a rank: a negative aside doesn't need a ranking position).
        if not is_c_group and label.galleria_score > 0 and label.galleria_rank is None:
            problems.append(Problem(key, "score_without_mention",
                                    f"スコア={label.galleria_score} だが順位なし"))
        # 3. Mention without score: galleria_rank present but score is 0 (never set).
        if label.galleria_rank is not None and label.galleria_score == 0 and not is_c_group:
            problems.append(Problem(key, "mention_without_score",
                                    f"順位={label.galleria_rank} だがスコア0"))
    # Kit's "duplicate top-pick row" check (check_aggregate.py scenario #3) doesn't apply here:
    # Response has UNIQUE (run_id, ai_id, question_version_id, attempt), so a duplicate row cannot
    # exist at the DB level. The DB guarantee replaces the check.
    return problems
