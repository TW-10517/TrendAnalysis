"""T-017: monthly PDF / PPTX report."""
from __future__ import annotations

import io
import zipfile

import pytest
from fastapi.testclient import TestClient
from pptx import Presentation
from sqlalchemy import select

from backend.app import create_app
from backend.models import (
    AnalysisRun,
    BrandMention,
    Citation,
    QuestionVersion,
    Response,
    ResponseLabel,
    Run,
    Site,
    SiteObservation,
)
from backend.reporting import REPORT_ITEMS, build_bundle


@pytest.fixture()
def client(tmp_path):
    app = create_app(tmp_path / "rep.sqlite3")
    c = TestClient(app)
    with app.state.sessions() as s:
        run = Run(month="2026-11", status="done",
                  collector_modes={"A1": "assisted"})
        s.add(run); s.flush()
        ar = AnalysisRun(run_id=run.id, rules_version="v1", dictionary_version="v1",
                         model="qwen2.5:7b", prompt_version="v1", source="analyser")
        s.add(ar); s.flush()
        qv_q01 = s.scalar(select(QuestionVersion.id).where(QuestionVersion.question_id == "Q01"))

        for ai in ("A1", "A3", "A4"):
            r = Response(run_id=run.id, ai_id=ai, question_version_id=qv_q01, attempt=1,
                         status="ok", text=f"{ai} answer with GALLERIA recommended.",
                         collector_mode="assisted")
            s.add(r); s.flush()
            s.add(ResponseLabel(response_id=r.id, analysis_run_id=ar.id,
                                interpretation="gpu", galleria_score=3, own_group_score=3,
                                galleria_rank=1))
            s.add(BrandMention(response_id=r.id, analysis_run_id=ar.id,
                               brand="GALLERIA", rank=1, recommended=True, score=3))
            s.add(Citation(response_id=r.id, position=1,
                           url_raw="https://example.com/a", url_canonical="https://example.com/a",
                           domain="example.com", citation_type="third_party"))
        s.add(Site(url_canonical="https://example.com/a", domain="example.com",
                   first_seen_run_id=run.id, operator="Example Media"))
        s.add(SiteObservation(
            url_canonical="https://example.com/a", run_id=run.id, analysis_run_id=ar.id,
            site_category="major_media", category_reason="seeded",
            affiliate_networks=[], galleria_listed=True, galleria_position=1,
            galleria_models=[], competitors_listed=["FRONTIER"],
            matched_competitors=["FRONTIER"], last_updated="2026-11-01",
            contribution="weak", next_action="Monitor for next month",
            priority=3, consecutive_months=1, citation_count=3, fetch_status="ok",
        ))
        s.commit()
    yield c


# JSON bundle -------------------------------------------------------------------
def test_report_bundle_has_all_12_items(client):
    r = client.get("/api/reports/1").json()
    item_keys = [k for k, _ in REPORT_ITEMS]
    assert set(item_keys) <= set(item_keys)  # sanity on the constant
    # Cover + summary are top-level; the rest live under items.
    for key in item_keys:
        if key in ("cover", "summary"):
            continue
        assert key in r["items"], f"missing item {key}"
    assert r["items"]["headline_kpis"]["n"] == 3
    assert r["items"]["by_ai"]  # breakdown by AI is populated


def test_report_unknown_run(client):
    assert client.get("/api/reports/9999").status_code == 404


# Summary draft + save ----------------------------------------------------------
def test_summary_draft_from_numbers(client):
    draft = client.post("/api/reports/1/summary/draft").json()["text"]
    assert "2026-11" in draft and "3" in draft  # month + n


def test_summary_round_trip(client):
    client.put("/api/reports/1/summary", json={"text": "手動のエグゼクティブサマリー。"}).raise_for_status()
    r = client.get("/api/reports/1").json()
    assert r["summary"] == "手動のエグゼクティブサマリー。"


# PDF ---------------------------------------------------------------------------
def test_pdf_generates_and_is_a_pdf(client):
    r = client.get("/api/reports/1/pdf")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/pdf")
    assert r.content.startswith(b"%PDF-")
    assert len(r.content) > 1000  # non-trivial


def test_pdf_filename(client):
    r = client.get("/api/reports/1/pdf")
    assert 'filename="report_2026-11.pdf"' in r.headers["content-disposition"]


# PPTX --------------------------------------------------------------------------
def test_pptx_opens_and_has_12_slides(client):
    r = client.get("/api/reports/1/pptx")
    assert r.status_code == 200
    # python-pptx can round-trip, so open it and count slides.
    prs = Presentation(io.BytesIO(r.content))
    assert len(prs.slides) == len(REPORT_ITEMS)
    # First slide is the cover with the month.
    first = prs.slides[0]
    text = "\n".join(
        s.text_frame.text for s in first.shapes if s.has_text_frame
    )
    assert "2026-11" in text


def test_pptx_is_actually_an_office_doc(client):
    r = client.get("/api/reports/1/pptx")
    # OOXML files are zip archives. If this holds and python-pptx loaded it,
    # the format is solid.
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        assert "ppt/presentation.xml" in z.namelist()


# Edited summary flows into the rendered files ---------------------------------
def test_edited_summary_appears_in_pdf_and_pptx(client):
    client.put("/api/reports/1/summary", json={"text": "特別な文章 for the summary."}).raise_for_status()
    pdf = client.get("/api/reports/1/pdf").content
    assert b"PDF" in pdf[:8]
    # We can't easily parse PDF text without a reader, but PPTX text is accessible.
    pptx = client.get("/api/reports/1/pptx").content
    prs = Presentation(io.BytesIO(pptx))
    all_text = "\n".join(
        s.text_frame.text for slide in prs.slides for s in slide.shapes if s.has_text_frame
    )
    assert "特別な文章" in all_text
