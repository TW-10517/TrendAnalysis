"""T-015: corrections (overrides) and published snapshots."""
from __future__ import annotations

import copy

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app import create_app
from backend.models import (
    AnalysisRun,
    BrandMention,
    PublishedReport,
    Question,
    QuestionVersion,
    Response,
    ResponseLabel,
    Run,
)


@pytest.fixture()
def labeled(tmp_path):
    """One run with 4 collected GPU-labelled responses, each scoring GALLERIA = 1 (mention)."""
    app = create_app(tmp_path / "corr.sqlite3")
    client = TestClient(app)
    with app.state.sessions() as s:
        run = Run(month="2026-11", status="done")
        s.add(run); s.flush()
        ar = AnalysisRun(run_id=run.id, rules_version="v1", dictionary_version="v1",
                         model="qwen2.5:7b", prompt_version="v1", source="analyser")
        s.add(ar); s.flush()
        qv_q01 = s.scalar(select(QuestionVersion.id).where(QuestionVersion.question_id == "Q01"))
        ids: list[int] = []
        for ai in ("A1", "A3", "A3b", "A4"):
            r = Response(run_id=run.id, ai_id=ai, question_version_id=qv_q01,
                         attempt=1, status="ok", text=f"{ai} answer", collector_mode="assisted")
            s.add(r); s.flush()
            s.add(ResponseLabel(response_id=r.id, analysis_run_id=ar.id,
                                interpretation="gpu", galleria_score=1, own_group_score=1,
                                galleria_rank=None))
            s.add(BrandMention(response_id=r.id, analysis_run_id=ar.id,
                               brand="GALLERIA", rank=None, recommended=False, score=1))
            ids.append(r.id)
        s.commit()
    yield client, ids


# overrides ---------------------------------------------------------------------
def test_create_override_and_read_back(labeled):
    client, ids = labeled
    r = client.post("/api/overrides", json={
        "target": "response_label",
        "natural_key": f"response:{ids[0]}",
        "field": "interpretation",
        "value": "npu",
        "author": "reviewer@example.com",
    })
    assert r.status_code == 201 and r.json()["value"] == "npu"
    all_overrides = client.get("/api/overrides").json()
    assert any(o["natural_key"] == f"response:{ids[0]}" for o in all_overrides)


def test_override_rejects_unknown_field(labeled):
    client, ids = labeled
    r = client.post("/api/overrides", json={
        "target": "response_label", "natural_key": f"response:{ids[0]}",
        "field": "no_such_field", "value": "x",
    })
    assert r.status_code == 400


def test_override_rejects_unknown_response(labeled):
    client, _ = labeled
    r = client.post("/api/overrides", json={
        "target": "response_label", "natural_key": "response:99999",
        "field": "interpretation", "value": "gpu",
    })
    assert r.status_code == 400


def test_override_replaces_same_key_field(labeled):
    client, ids = labeled
    key = f"response:{ids[0]}"
    client.post("/api/overrides", json={
        "target": "response_label", "natural_key": key,
        "field": "interpretation", "value": "npu",
    })
    client.post("/api/overrides", json={
        "target": "response_label", "natural_key": key,
        "field": "interpretation", "value": "both",
    })
    current = [o for o in client.get("/api/overrides").json()
               if o["natural_key"] == key and o["field"] == "interpretation"]
    assert len(current) == 1 and current[0]["value"] == "both"


# corrections survive re-labelling -----------------------------------------------
def test_override_survives_relabel(labeled):
    """Override keyed by natural key must still apply after a new AnalysisRun labels
    the same responses. The KPI dataset reads the latest analysis run but the
    override table is unchanged."""
    client, ids = labeled
    client.post("/api/overrides", json={
        "target": "response_label", "natural_key": f"response:{ids[0]}",
        "field": "interpretation", "value": "npu",
    })
    app = client.app
    with app.state.sessions() as s:
        run = s.scalar(select(Run))
        # Re-label with a new analysis run.
        ar2 = AnalysisRun(run_id=run.id, rules_version="v2", dictionary_version="v1",
                          model="qwen2.5:7b", prompt_version="v2", source="analyser")
        s.add(ar2); s.flush()
        for rid in ids:
            s.add(ResponseLabel(response_id=rid, analysis_run_id=ar2.id,
                                interpretation="gpu", galleria_score=1, own_group_score=1,
                                galleria_rank=None))
        s.commit()

    r = client.get("/api/kpis", params=[("months", "2026-11")]).json()
    # The KPI dataset applies the override; the one labelled "gpu" should read as "npu".
    # Because kpis() derives GPU reading from interpretation, 1 of 4 rows is now NPU.
    assert r["n_rows"] == 4
    from analysis import kpis as kpi_engine
    with app.state.sessions() as s:
        rows = kpi_engine.collected(kpi_engine.dataset(s, run.id))
    npu_rows = [row for row in rows if row["interpretation"] == "npu"]
    assert len(npu_rows) == 1 and npu_rows[0]["response_id"] == ids[0]


# publish -----------------------------------------------------------------------
def test_publish_freezes_snapshot(labeled):
    client, ids = labeled
    pub = client.post("/api/runs/1/publish", json={"published_by": "pm"}).json()
    assert pub["published_by"] == "pm"
    snap1 = copy.deepcopy(pub["payload"])
    # Now add an override that would change interpretation for one response.
    client.post("/api/overrides", json={
        "target": "response_label", "natural_key": f"response:{ids[0]}",
        "field": "interpretation", "value": "npu",
    })
    # Re-read the published report.
    fetched = client.get(f"/api/published/{pub['id']}").json()
    # The frozen payload must be unchanged.
    assert fetched["payload"] == snap1
    # A later publish creates a NEW snapshot; it does not mutate the earlier one.
    pub2 = client.post("/api/runs/1/publish", json={}).json()
    assert pub2["id"] != pub["id"]
    # And the first snapshot still returns its original numbers.
    fetched_again = client.get(f"/api/published/{pub['id']}").json()
    assert fetched_again["payload"] == snap1


def test_publish_requires_analysis_run(tmp_path):
    app = create_app(tmp_path / "no_ar.sqlite3")
    client = TestClient(app)
    with app.state.sessions() as s:
        s.add(Run(month="2026-11", status="done")); s.commit()
    r = client.post("/api/runs/1/publish", json={})
    assert r.status_code == 400


def test_publish_not_found(labeled):
    client, _ = labeled
    assert client.post("/api/runs/9999/publish", json={}).status_code == 404


def test_list_and_get_published(labeled):
    client, _ = labeled
    first = client.post("/api/runs/1/publish", json={}).json()
    listed = client.get("/api/runs/1/published").json()
    assert any(r["id"] == first["id"] for r in listed)
    got = client.get(f"/api/published/{first['id']}").json()
    assert got["id"] == first["id"] and "kpis" in got["payload"]
