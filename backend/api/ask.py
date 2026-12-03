"""On-demand 'Ask now' endpoint (T-033).

Runs one adapter per selected AI through the shared BrowserWorker, extracts
the answer + citations, labels brands and interpretation, and returns the
result immediately. Not persisted — this is for ad-hoc querying alongside
the monthly survey flow (REQ-F1 is monthly; this sits beside it).

The project rule "never solve CAPTCHAs or log in" still holds: a blocked
or login-walled site is reported as `status=blocked_captcha|login_wall|...`
with no retry.
"""
from __future__ import annotations

from dataclasses import asdict
from typing import Protocol

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from analysis.brands import load_matcher
from analysis.labels import label_answer
from collector.adapters.chatgpt import ChatGPTAdapter
from collector.adapters.google_mode import GoogleModeAdapter
from collector.adapters.google_overview import GoogleOverviewAdapter
from collector.adapters.perplexity import PerplexityAdapter

from .deps import db

router = APIRouter(tags=["ask"])


ADAPTERS = {
    "A1": ChatGPTAdapter,
    "A3": GoogleOverviewAdapter,
    "A3b": GoogleModeAdapter,
    "A4": PerplexityAdapter,
}


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    ais: list[str] = Field(..., min_length=1, max_length=4)
    headless: bool = False


class Collector(Protocol):
    def collect(self, adapter, question: str) -> tuple[object, str]: ...


def get_collector(request: Request) -> Collector:
    return request.app.state.ask_collector


def _result_for(ai_id: str, question: str, matcher, collector) -> dict:
    cls = ADAPTERS.get(ai_id)
    if cls is None:
        return {"ai_id": ai_id, "status": "error", "status_reason": f"unknown AI {ai_id}"}
    adapter = cls()
    try:
        extraction, _html = collector.collect(adapter, question)
    except Exception as e:  # noqa: BLE001 — surface the failure to the caller
        return {"ai_id": ai_id, "status": "error", "status_reason": str(e)[:200]}

    citation_domains = [c.url.split("/")[2] if c.url.count("/") >= 2 else "" for c in extraction.citations]
    labels = label_answer(extraction.text, citation_domains, matcher, llm=None)

    return {
        "ai_id": ai_id,
        "ai_name": adapter.name,
        "status": extraction.status,
        "status_reason": extraction.status_reason,
        "text": extraction.text,
        "model_name": extraction.model_name,
        "web_search": extraction.web_search,
        "citations": [
            {
                "position": c.position, "url": c.url, "site_name": c.site_name,
                "title": c.title, "placement": c.placement,
            }
            for c in extraction.citations
        ],
        "brands": [
            {
                "brand": m.brand, "group": m.group, "rank": m.rank,
                "recommended": m.recommended, "top_pick": m.top_pick,
                "negative": m.negative, "score": m.score, "products": m.products,
            }
            for m in labels.mentions
        ],
        "interpretation": labels.interpretation,
        "galleria_score": labels.galleria_score,
        "galleria_rank": labels.galleria_rank,
        "own_group_score": labels.own_group_score,
        "sentiment": labels.sentiment,
        "own_domain_cited": labels.own_domain_cited,
    }


@router.post("/ask")
def ask(
    body: AskRequest,
    session: Session = Depends(db),
    collector: Collector = Depends(get_collector),
) -> dict:
    unknown = [a for a in body.ais if a not in ADAPTERS]
    if unknown:
        raise HTTPException(status_code=400, detail=f"unknown AI(s): {', '.join(unknown)}")
    matcher = load_matcher(session)
    results = [_result_for(ai, body.question, matcher, collector) for ai in body.ais]
    return {"question": body.question, "results": results}
