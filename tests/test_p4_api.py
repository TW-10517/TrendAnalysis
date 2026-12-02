"""T-014: API endpoints and shared filters."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app import create_app
from backend.models import (
    AnalysisRun,
    BrandMention,
    Citation,
    Question,
    QuestionVersion,
    Response,
    ResponseLabel,
    Run,
)


@pytest.fixture()
def seeded_client(tmp_path):
    """FastAPI client with one run, two AIs, a few responses and labels.

    Layout (deterministic for assertions):

    Run 1 (month=2026-11), status=done
      A1 Q01 ok  → label interpretation=gpu, GALLERIA mention
      A1 Q02 ok  → label interpretation=npu, FRONTIER mention
      A3 Q01 ok  → label interpretation=gpu, GALLERIA mention
      A4 Q10 ok  → label interpretation=both, no brand mention
    Citations: 2 of them cite example.com; 1 cites dospara.co.jp.
    """
    app = create_app(tmp_path / "api.sqlite3")
    client = TestClient(app)
    with app.state.sessions() as s:
        run = Run(month="2026-11", status="done", collector_modes={"A1": "assisted"})
        s.add(run)
        s.flush()

        ar = AnalysisRun(run_id=run.id, rules_version="v1", dictionary_version="v1",
                         model="qwen2.5:7b", prompt_version="v1", source="analyser")
        s.add(ar)
        s.flush()

        def qv_id(qid: str) -> int:
            return s.scalar(select(QuestionVersion.id).where(QuestionVersion.question_id == qid))

        def add_response(ai: str, qid: str, interp: str, brand: str | None) -> Response:
            r = Response(run_id=run.id, ai_id=ai, question_version_id=qv_id(qid),
                         attempt=1, status="ok", text=f"{ai} {qid} answer",
                         collector_mode="assisted")
            s.add(r)
            s.flush()
            s.add(ResponseLabel(response_id=r.id, analysis_run_id=ar.id,
                                interpretation=interp, galleria_score=3 if brand == "GALLERIA" else 0,
                                own_group_score=3 if brand == "GALLERIA" else 0,
                                galleria_rank=1 if brand == "GALLERIA" else None))
            if brand:
                s.add(BrandMention(response_id=r.id, analysis_run_id=ar.id,
                                   brand=brand, rank=1, recommended=True, score=3))
            return r

        r_a1_q01 = add_response("A1", "Q01", "gpu", "GALLERIA")
        r_a1_q02 = add_response("A1", "Q02", "npu", "FRONTIER")
        r_a3_q01 = add_response("A3", "Q01", "gpu", "GALLERIA")
        r_a4_q10 = add_response("A4", "Q10", "both", None)

        s.add(Citation(response_id=r_a1_q01.id, position=1,
                       url_raw="https://example.com/a", url_canonical="https://example.com/a",
                       domain="example.com", citation_type="third_party"))
        s.add(Citation(response_id=r_a3_q01.id, position=1,
                       url_raw="https://example.com/a", url_canonical="https://example.com/a",
                       domain="example.com", citation_type="third_party"))
        s.add(Citation(response_id=r_a1_q01.id, position=2,
                       url_raw="https://www.dospara.co.jp/", url_canonical="https://dospara.co.jp/",
                       domain="dospara.co.jp", citation_type="own"))
        s.commit()
    yield client


# health + binding --------------------------------------------------------------
def test_health(seeded_client):
    assert seeded_client.get("/health").json() == {"status": "ok"}


# runs --------------------------------------------------------------------------
def test_runs_list_and_detail(seeded_client):
    runs = seeded_client.get("/api/runs").json()
    assert len(runs) == 1 and runs[0]["month"] == "2026-11"
    assert runs[0]["responses"] == 4 and runs[0]["ok"] == 4
    detail = seeded_client.get(f"/api/runs/{runs[0]['id']}").json()
    assert detail["status"] == "done"
    prog = seeded_client.get(f"/api/runs/{runs[0]['id']}/progress").json()
    assert prog["responses_by_ai"] == {"A1": 2, "A3": 1, "A4": 1}
    assert prog["ok_by_ai"] == {"A1": 2, "A3": 1, "A4": 1}


def test_runs_not_found(seeded_client):
    assert seeded_client.get("/api/runs/9999").status_code == 404


# questions ---------------------------------------------------------------------
def test_questions_list_and_filter(seeded_client):
    qs = seeded_client.get("/api/questions").json()
    assert len(qs) == 21
    a = seeded_client.get("/api/questions", params=[("group", "A")]).json()
    assert len(a) == 7 and all(q["group"] == "A" for q in a)
    q01 = seeded_client.get("/api/questions/Q01").json()
    assert q01["id"] == "Q01" and q01["versions"][0]["version"] == 1


# responses + shared filters ----------------------------------------------------
def test_responses_no_filter(seeded_client):
    r = seeded_client.get("/api/responses").json()
    assert r["total"] == 4


def test_responses_filter_by_ai(seeded_client):
    r = seeded_client.get("/api/responses", params=[("ai", "A1")]).json()
    assert r["total"] == 2 and all(x["ai_id"] == "A1" for x in r["items"])


def test_responses_filter_by_group(seeded_client):
    # Q01, Q02 are group A; Q10 is group B.
    r = seeded_client.get("/api/responses", params=[("group", "A")]).json()
    assert r["total"] == 3


def test_responses_filter_by_question(seeded_client):
    r = seeded_client.get("/api/responses", params=[("question", "Q01")]).json()
    assert r["total"] == 2


def test_responses_filter_by_brand(seeded_client):
    r = seeded_client.get("/api/responses", params=[("brand", "GALLERIA")]).json()
    assert r["total"] == 2


def test_responses_filter_by_interpretation(seeded_client):
    r = seeded_client.get("/api/responses", params=[("interpretation", "gpu")]).json()
    assert r["total"] == 2


def test_responses_filter_by_month(seeded_client):
    r = seeded_client.get("/api/responses", params=[("months", "2026-11")]).json()
    assert r["total"] == 4
    empty = seeded_client.get("/api/responses", params=[("months", "2025-01")]).json()
    assert empty["total"] == 0


def test_responses_detail(seeded_client):
    first = seeded_client.get("/api/responses").json()["items"][0]
    d = seeded_client.get(f"/api/responses/{first['id']}").json()
    assert "text" in d and "label" in d and isinstance(d["citations"], list)


# citations ---------------------------------------------------------------------
def test_citations_top(seeded_client):
    top = seeded_client.get("/api/citations/top").json()
    assert top[0]["url_canonical"] == "https://example.com/a"
    assert top[0]["count"] == 2


def test_citations_types(seeded_client):
    types = seeded_client.get("/api/citations/types").json()
    assert types.get("third_party") == 2 and types.get("own") == 1


def test_citations_filter_by_month(seeded_client):
    top = seeded_client.get("/api/citations/top",
                            params=[("months", "2025-01")]).json()
    assert top == []


# kpis --------------------------------------------------------------------------
def test_kpis_no_month_returns_empty(seeded_client):
    r = seeded_client.get("/api/kpis").json()
    assert r["n_rows"] == 0


def test_kpis_for_month(seeded_client):
    r = seeded_client.get("/api/kpis", params=[("months", "2026-11")]).json()
    assert r["n_rows"] == 4 and r["n_collected"] == 4
    assert "kpis" in r and isinstance(r["kpis"], dict)


def test_kpis_compare_requires_both(seeded_client):
    assert seeded_client.get("/api/kpis/compare").status_code == 400


# sites -------------------------------------------------------------------------
def test_sites_empty(seeded_client):
    r = seeded_client.get("/api/sites").json()
    assert r["total"] == 0 and r["items"] == []


def test_sites_driving_empty(seeded_client):
    assert seeded_client.get("/api/sites/driving").json() == []


# settings ----------------------------------------------------------------------
def test_settings_brands(seeded_client):
    brands = seeded_client.get("/api/settings/brands").json()
    names = {b["name"] for b in brands}
    assert {"GALLERIA", "Dell", "FRONTIER"} <= names


def test_settings_domains(seeded_client):
    domains = seeded_client.get("/api/settings/domains").json()
    assert any(d["domain"] == "dospara.co.jp" for d in domains)


def test_settings_ai_targets(seeded_client):
    ais = seeded_client.get("/api/settings/ai-targets").json()
    assert {a["id"] for a in ais} == {"A1", "A3", "A3b", "A4"}


# local binding ------------------------------------------------------------------
def test_host_is_localhost():
    from backend import config
    assert config.HOST == "127.0.0.1"
