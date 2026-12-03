"""T-022: Response explorer — status/needs_review filters + screenshot endpoint."""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend import config
from backend.app import create_app
from backend.models import (
    AnalysisRun,
    QuestionVersion,
    Response,
    ResponseLabel,
    Run,
)


@pytest.fixture()
def client(tmp_path, monkeypatch):
    runs_dir = tmp_path / "runs"
    runs_dir.mkdir()
    monkeypatch.setattr(config, "RUNS_DIR", runs_dir)
    app = create_app(tmp_path / "exp.sqlite3")
    client = TestClient(app)
    with app.state.sessions() as s:
        run = Run(month="2026-12", status="done", collector_modes={"A1": "assisted"})
        s.add(run); s.flush()
        ar = AnalysisRun(run_id=run.id, rules_version="v1", dictionary_version="v1",
                         model="rules", prompt_version="v1", source="analyser")
        s.add(ar); s.flush()
        qv = s.scalar(select(QuestionVersion.id).where(QuestionVersion.question_id == "Q01"))

        shot_dir = runs_dir / str(run.id) / "screenshots"
        shot_dir.mkdir(parents=True)
        shot = shot_dir / "review.png"
        shot.write_bytes(b"\x89PNG\r\n\x1a\nFAKE")

        r_review = Response(run_id=run.id, ai_id="A1", question_version_id=qv, attempt=1,
                            status="ok", text="needs review", collector_mode="assisted",
                            screenshot_path=str(shot.resolve()))
        r_clean = Response(run_id=run.id, ai_id="A1", question_version_id=qv, attempt=2,
                          status="ok", text="clean", collector_mode="assisted")
        r_blocked = Response(run_id=run.id, ai_id="A3", question_version_id=qv, attempt=1,
                             status="not_shown", text="", collector_mode="assisted")
        s.add_all([r_review, r_clean, r_blocked]); s.flush()
        s.add(ResponseLabel(response_id=r_review.id, analysis_run_id=ar.id,
                            interpretation="unclear", needs_review=True))
        s.add(ResponseLabel(response_id=r_clean.id, analysis_run_id=ar.id,
                            interpretation="gpu", needs_review=False))
        s.commit()
        # Stash ids for assertions
        client.ids = {"review": r_review.id, "clean": r_clean.id, "blocked": r_blocked.id}  # type: ignore[attr-defined]
    return client


def test_filter_by_status_not_shown(client):
    r = client.get("/api/responses", params={"status": "not_shown"})
    assert r.status_code == 200
    items = r.json()["items"]
    assert [i["id"] for i in items] == [client.ids["blocked"]]


def test_filter_by_needs_review(client):
    r = client.get("/api/responses", params={"needs_review": "true"})
    data = r.json()
    assert data["total"] == 1
    assert data["items"][0]["id"] == client.ids["review"]


def test_filters_combine_with_shared_ai_filter(client):
    r = client.get("/api/responses", params={"ai": "A3", "status": "not_shown"})
    assert r.json()["total"] == 1


def test_no_filter_returns_all_three(client):
    assert client.get("/api/responses").json()["total"] == 3


def test_screenshot_served_from_runs_dir(client):
    rid = client.ids["review"]
    r = client.get(f"/api/responses/{rid}/screenshot")
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/png"
    assert r.content.startswith(b"\x89PNG")


def test_screenshot_404_when_none_captured(client):
    rid = client.ids["clean"]
    assert client.get(f"/api/responses/{rid}/screenshot").status_code == 404


def test_screenshot_404_on_unknown_response(client):
    assert client.get("/api/responses/99999/screenshot").status_code == 404


def test_screenshot_404_when_path_escapes_runs_dir(client, tmp_path):
    # Responses are append-only, so simulate an older import by inserting a new
    # row whose stored path points outside RUNS_DIR.
    outside = tmp_path / "elsewhere.png"
    outside.write_bytes(b"\x89PNG")
    with client.app.state.sessions() as s:  # type: ignore[attr-defined]
        qv = s.scalar(select(QuestionVersion.id).where(QuestionVersion.question_id == "Q01"))
        run_id = s.scalar(select(Run.id))
        bad = Response(run_id=run_id, ai_id="A4", question_version_id=qv, attempt=1,
                       status="ok", text="", collector_mode="assisted",
                       screenshot_path=str(outside.resolve()))
        s.add(bad); s.commit()
        rid = bad.id
    assert client.get(f"/api/responses/{rid}/screenshot").status_code == 404


def test_create_override_round_trip(client):
    rid = client.ids["review"]
    body = {"target": "response_label", "natural_key": f"response:{rid}",
            "field": "interpretation", "value": "gpu", "author": "qa"}
    r = client.post("/api/overrides", json=body)
    assert r.status_code == 201
    # Repeating replaces in place (overrides are decisions, not history)
    body["value"] = "npu"
    r2 = client.post("/api/overrides", json=body)
    assert r2.status_code == 201
    listing = client.get("/api/overrides").json()
    row = [o for o in listing if o["natural_key"] == f"response:{rid}"
           and o["field"] == "interpretation"]
    assert len(row) == 1
    assert row[0]["value"] == "npu"
