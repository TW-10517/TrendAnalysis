"""Analysis pipeline: label every collected answer of a run into a new, versioned AnalysisRun.

    python -m analysis.pipeline RUN_ID [--no-llm]
"""
from __future__ import annotations

import argparse
import hashlib
import json
from typing import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.models import AnalysisRun, Brand, BrandMention, Citation, Response, ResponseLabel

from .brands import load_matcher
from .labels import label_answer

RULES_VERSION = "r1"


def dictionary_version(session: Session) -> str:
    rows = [(b.name, sorted(b.aliases), b.group, b.context_rule, b.approved)
            for b in session.scalars(select(Brand).order_by(Brand.name))]
    return hashlib.sha1(json.dumps(rows, ensure_ascii=False).encode()).hexdigest()[:10]


def analyse_run(session: Session, run_id: int, llm=None, progress: Callable[[int, int], None] | None = None) -> AnalysisRun:
    from .llm import PROMPT_VERSION

    ar = AnalysisRun(run_id=run_id, rules_version=RULES_VERSION, dictionary_version=dictionary_version(session),
                     model=getattr(llm, "model", "") if llm else "",
                     prompt_version=PROMPT_VERSION if llm else "", source="analyser")
    session.add(ar)
    session.flush()
    matcher = load_matcher(session)
    responses = session.scalars(select(Response).where(Response.run_id == run_id).order_by(Response.id)).all()
    unknown: set[str] = set()
    for i, resp in enumerate(responses, start=1):
        if resp.status != "ok":
            continue
        domains = [c.domain for c in session.scalars(select(Citation).where(Citation.response_id == resp.id)) if c.domain]
        lab = label_answer(resp.text, domains, matcher, llm)
        unknown.update(lab.unknown_brands)
        session.add(ResponseLabel(
            response_id=resp.id, analysis_run_id=ar.id, interpretation=lab.interpretation,
            galleria_score=lab.galleria_score, own_group_score=lab.own_group_score, galleria_rank=lab.galleria_rank,
            reasons=lab.reasons, specs=lab.specs, own_domain_cited=lab.own_domain_cited, sentiment=lab.sentiment,
            misinformation=lab.misinformation, needs_review=lab.needs_review,
            raw={"llm_used": lab.llm_used, "unknown_brands": lab.unknown_brands,
                 "judge": "llm" if lab.llm_used else "rules"}))
        for m in lab.mentions:
            session.add(BrandMention(response_id=resp.id, analysis_run_id=ar.id, brand=m.brand, rank=m.rank,
                                     recommended=m.recommended, score=m.score, products=m.products,
                                     sentiment="negative" if m.negative else "neutral"))
        if progress:
            progress(i, len(responses))
    for name in unknown:  # approval queue: not counted until a person approves (T-008)
        if session.get(Brand, name) is None:
            session.add(Brand(name=name, aliases=[name], group="other", approved=False))
    session.flush()
    return ar


def main() -> None:
    from backend.app import create_app

    from .llm import OllamaClient

    parser = argparse.ArgumentParser()
    parser.add_argument("run_id", type=int)
    parser.add_argument("--no-llm", action="store_true")
    args = parser.parse_args()
    app = create_app()
    llm = None
    if not args.no_llm:
        llm = OllamaClient()
        llm.resolve_model()
    with app.state.sessions() as session:
        ar = analyse_run(session, args.run_id, llm, progress=lambda i, n: print(f"\r{i}/{n}", end=""))
        session.commit()
        print(f"\nanalysis run {ar.id} done")


if __name__ == "__main__":
    main()
