"""D-014 follow-up: 判定者 provenance, 揺れ確認 (stability), pre-finish validator."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from backend.api.runs import get_controller
from backend.app import create_app
from backend.models import (
    AnalysisRun,
    Override,
    Question,
    Response,
    ResponseLabel,
    Run,
)
from backend.validator import validate_run


# ---- shared setup -----------------------------------------------------------


def _qv(session, qid: str) -> int:
    q = session.get(Question, qid)
    return sorted(q.versions, key=lambda v: v.version)[-1].id


def _seed_run_with_labels(session, rows: list[dict]) -> tuple[int, int]:
    """Create one Run, one AnalysisRun, and one Response+Label per row.

    row shape: {ai, qid, attempt, score, rank, mention?}
    """
    run = Run(month="2026-12", label="t", status="collecting",
              collector_modes={"A1": "automatic"}, started_at=datetime.now(timezone.utc))
    session.add(run); session.flush()
    ar = AnalysisRun(run_id=run.id, rules_version="r1", dictionary_version="d" * 10,
                     model="qwen2.5:7b", prompt_version="p2", source="analyser")
    session.add(ar); session.flush()
    for row in rows:
        r = Response(run_id=run.id, ai_id=row["ai"], question_version_id=_qv(session, row["qid"]),
                     attempt=row["attempt"], status="ok", collector_mode="automatic",
                     collected_at=datetime.now(timezone.utc))
        session.add(r); session.flush()
        session.add(ResponseLabel(
            response_id=r.id, analysis_run_id=ar.id, interpretation="gpu",
            galleria_score=row["score"], own_group_score=row["score"],
            galleria_rank=row.get("rank"),
            raw={"judge": row.get("judge", "rules"), "llm_used": row.get("judge") == "llm"},
        ))
    session.commit()
    return run.id, ar.id


@pytest.fixture()
def client(tmp_path):
    app = create_app(tmp_path / "t.sqlite3")
    client = TestClient(app)
    client.app = app  # type: ignore[attr-defined]
    return client


# ---- 判定者 provenance -----------------------------------------------------


def test_response_detail_exposes_judge_rules(client):
    with client.app.state.sessions() as s:
        _seed_run_with_labels(s, [{"ai": "A1", "qid": "Q01", "attempt": 1, "score": 2, "rank": 2}])
        resp_id = s.scalar(Response.__table__.select().with_only_columns(Response.id))
    r = client.get(f"/api/responses/{resp_id}")
    assert r.status_code == 200
    assert r.json()["label"]["judge"] == "rules"


def test_response_detail_judge_llm_plus_human_after_override(client):
    with client.app.state.sessions() as s:
        _seed_run_with_labels(s, [{"ai": "A1", "qid": "Q01", "attempt": 1,
                                   "score": 3, "rank": 1, "judge": "llm"}])
        resp_id = s.scalar(Response.__table__.select().with_only_columns(Response.id))
        s.add(Override(target="response_label", natural_key=f"response:{resp_id}",
                       field="sentiment", value={"v": "neutral"}, author="qa"))
        s.commit()
    r = client.get(f"/api/responses/{resp_id}")
    assert r.json()["label"]["judge"] == "llm→人"


# ---- 揺れ確認 (stability) --------------------------------------------------


def test_stability_detects_disagreement(client):
    with client.app.state.sessions() as s:
        _seed_run_with_labels(s, [
            {"ai": "A1", "qid": "Q01", "attempt": 1, "score": 3, "rank": 1},
            {"ai": "A1", "qid": "Q01", "attempt": 2, "score": 0, "rank": None},
        ])
    r = client.get("/api/kpis/stability?months=2026-12")
    body = r.json()
    assert r.status_code == 200
    assert body["summary"]["total_groups"] == 1
    assert body["summary"]["disagree_groups"] == 1
    assert body["rows"][0]["result"] == "不一致"
    assert body["rows"][0]["galleria_scores"] == [3, 0]


def test_stability_agree_when_scores_match(client):
    with client.app.state.sessions() as s:
        _seed_run_with_labels(s, [
            {"ai": "A1", "qid": "Q02", "attempt": 1, "score": 2, "rank": 2},
            {"ai": "A1", "qid": "Q02", "attempt": 2, "score": 2, "rank": 2},
        ])
    body = client.get("/api/kpis/stability?months=2026-12").json()
    assert body["summary"]["disagree_groups"] == 0
    assert body["rows"][0]["result"] == "一致"


def test_stability_skips_groups_with_only_one_attempt(client):
    with client.app.state.sessions() as s:
        _seed_run_with_labels(s, [{"ai": "A1", "qid": "Q03", "attempt": 1, "score": 1, "rank": 5}])
    body = client.get("/api/kpis/stability?months=2026-12").json()
    assert body["summary"]["total_groups"] == 0


# ---- validator -------------------------------------------------------------


def test_validator_flags_score_without_rank(client):
    with client.app.state.sessions() as s:
        run_id, _ = _seed_run_with_labels(s,
            [{"ai": "A1", "qid": "Q01", "attempt": 1, "score": 3, "rank": None}])
        problems = validate_run(s, run_id)
    assert any(p.kind == "score_without_mention" for p in problems)


def test_validator_flags_c_group_with_score(client):
    with client.app.state.sessions() as s:
        run_id, _ = _seed_run_with_labels(s,
            [{"ai": "A1", "qid": "N01", "attempt": 1, "score": 3, "rank": 1}])
        problems = validate_run(s, run_id)
    assert any(p.kind == "c_group_has_score" for p in problems)


def test_validator_flags_mention_without_score(client):
    with client.app.state.sessions() as s:
        run_id, _ = _seed_run_with_labels(s,
            [{"ai": "A1", "qid": "Q01", "attempt": 1, "score": 0, "rank": 4}])
        problems = validate_run(s, run_id)
    assert any(p.kind == "mention_without_score" for p in problems)


def test_validate_endpoint_reports_ok_true_when_clean(client):
    with client.app.state.sessions() as s:
        run_id, _ = _seed_run_with_labels(s,
            [{"ai": "A1", "qid": "Q01", "attempt": 1, "score": 2, "rank": 2}])
    r = client.post(f"/api/runs/{run_id}/validate")
    assert r.status_code == 200 and r.json() == {"ok": True, "problems": []}


# ---- finish hook -----------------------------------------------------------


class _AcceptingController:
    def finish(self, run_id):
        return {"run_id": run_id, "per_ai": {}, "running": False}


def test_finish_blocks_with_409_when_problems_without_force(tmp_path):
    app = create_app(tmp_path / "f.sqlite3")
    app.dependency_overrides[get_controller] = lambda: _AcceptingController()
    client = TestClient(app)
    with app.state.sessions() as s:
        run_id, _ = _seed_run_with_labels(s,
            [{"ai": "A1", "qid": "N01", "attempt": 1, "score": 3, "rank": 1}])
    r = client.post(f"/api/runs/{run_id}/finish")
    assert r.status_code == 409
    assert any(p["kind"] == "c_group_has_score" for p in r.json()["detail"]["problems"])


def test_finish_passes_with_force_true(tmp_path):
    app = create_app(tmp_path / "f2.sqlite3")
    app.dependency_overrides[get_controller] = lambda: _AcceptingController()
    client = TestClient(app)
    with app.state.sessions() as s:
        run_id, _ = _seed_run_with_labels(s,
            [{"ai": "A1", "qid": "N01", "attempt": 1, "score": 3, "rank": 1}])
    r = client.post(f"/api/runs/{run_id}/finish?force=true")
    assert r.status_code == 200
    assert r.json()["run_id"] == run_id
    assert any(p["kind"] == "c_group_has_score" for p in r.json()["problems"])
