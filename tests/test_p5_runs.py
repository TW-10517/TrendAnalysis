"""T-020: Run survey endpoints — create, start/stop, assisted, finish, agent import."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from backend.app import create_app
from backend.api.runs import get_controller
from backend.models import Question, QuestionVersion, Response, Run


@dataclass
class _FakeItem:
    key: str
    ai_id: str
    question_id: str
    question_text: str
    attempt: int = 1


class FakeController:
    """Stand-in for the Playwright-backed RunController."""

    def __init__(self):
        self.created: list[dict] = []
        self.started: list[tuple[int, list | None]] = []
        self.stopped: list[int] = []
        self.opened: list[tuple[int, str]] = []
        self.captured: list[tuple[int, str, str | None, str]] = []
        self.finished: list[int] = []
        self._next_item = _FakeItem("A1-A001-1", "A1", "A001", "Q1")
        self._progress: dict = {"per_ai": {}, "running": False, "current": None}

    def create_run(self, month, label, question_ids, modes, attempts):
        self.created.append({"month": month, "label": label,
                             "question_ids": question_ids, "modes": modes, "attempts": attempts})
        if any(q.startswith("BAD") for q in question_ids):
            raise ValueError(f"unknown questions: {question_ids}")
        return 42

    def start_automatic(self, run_id, ai_ids=None):
        if any(r == run_id for r, _ in self.started):
            raise RuntimeError("run is already collecting")
        self.started.append((run_id, ai_ids))
        self._progress = {"per_ai": {"A1": {"total": 21, "done": 5, "failed": 0}},
                          "running": True, "current": {"ai_id": "A1", "key": "A1-A005-1"}}

    def stop(self, run_id):
        self.stopped.append(run_id)
        self._progress["running"] = False

    def assisted_open(self, run_id, ai_id):
        self.opened.append((run_id, ai_id))
        return self._next_item

    def assisted_capture(self, run_id, ai_id, status=None, reason=""):
        if ai_id == "EMPTY":
            raise ValueError("no pending items for this AI")
        self.captured.append((run_id, ai_id, status, reason))
        return self._next_item

    def finish(self, run_id):
        self.finished.append(run_id)
        return {"run_id": run_id, "per_ai": {"A1": {"total": 21, "done": 21}}, "running": False}

    def progress(self, run_id):
        return {**self._progress, "run_id": run_id}


@pytest.fixture()
def client(tmp_path):
    app = create_app(tmp_path / "runs.sqlite3")
    controller = FakeController()
    app.dependency_overrides[get_controller] = lambda: controller
    client = TestClient(app)
    client.controller = controller  # type: ignore[attr-defined]
    client.app = app  # type: ignore[attr-defined]
    return client


def _seed_run(client, status="collecting") -> int:
    with client.app.state.sessions() as s:
        run = Run(month="2026-12", label="live", status=status, collector_modes={"A1": "automatic"},
                  started_at=datetime.now(timezone.utc))
        s.add(run); s.commit()
        return run.id


# ---- create ----------------------------------------------------------------


def test_create_run_201(client):
    body = {"month": "2026-12", "label": "december", "question_ids": ["A001", "A002"],
            "modes": {"A1": "assisted", "A4": "automatic"}}
    r = client.post("/api/runs", json=body)
    assert r.status_code == 201, r.text
    assert r.json() == {"id": 42}
    assert client.controller.created[0]["month"] == "2026-12"
    assert client.controller.created[0]["modes"] == {"A1": "assisted", "A4": "automatic"}


def test_create_run_rejects_unknown_mode(client):
    body = {"month": "2026-12", "question_ids": ["A001"], "modes": {"A1": "magic"}}
    r = client.post("/api/runs", json=body)
    assert r.status_code == 422
    assert "magic" in r.json()["detail"]


def test_create_run_bubbles_controller_value_error_as_400(client):
    body = {"month": "2026-12", "question_ids": ["BAD001"], "modes": {"A1": "assisted"}}
    r = client.post("/api/runs", json=body)
    assert r.status_code == 400
    assert "unknown questions" in r.json()["detail"]


def test_create_run_rejects_bad_month(client):
    body = {"month": "12-2026", "question_ids": ["A001"], "modes": {"A1": "assisted"}}
    assert client.post("/api/runs", json=body).status_code == 422


# ---- start / stop ----------------------------------------------------------


def test_start_run_returns_ok(client):
    r = client.post("/api/runs/7/start")
    assert r.status_code == 200
    assert client.controller.started == [(7, None)]


def test_start_run_409_when_already_running(client):
    client.post("/api/runs/7/start")
    r = client.post("/api/runs/7/start")
    assert r.status_code == 409


def test_stop_run(client):
    assert client.post("/api/runs/7/stop").status_code == 200
    assert client.controller.stopped == [7]


# ---- assisted --------------------------------------------------------------


def test_assisted_open_returns_next_item(client):
    r = client.post("/api/runs/7/assisted/open?ai_id=A1")
    assert r.status_code == 200
    item = r.json()["item"]
    assert item["ai_id"] == "A1"
    assert item["question_id"] == "A001"
    assert client.controller.opened == [(7, "A1")]


def test_assisted_capture_posts_status_override(client):
    r = client.post("/api/runs/7/assisted/capture",
                    json={"ai_id": "A1", "status": "blocked_captcha", "status_reason": "hit captcha"})
    assert r.status_code == 200
    assert client.controller.captured == [(7, "A1", "blocked_captcha", "hit captcha")]


def test_assisted_capture_no_pending_is_400(client):
    r = client.post("/api/runs/7/assisted/capture", json={"ai_id": "EMPTY"})
    assert r.status_code == 400


# ---- finish ----------------------------------------------------------------


def test_finish_run_returns_progress(client):
    r = client.post("/api/runs/7/finish")
    assert r.status_code == 200
    assert r.json()["per_ai"]["A1"]["done"] == 21
    assert client.controller.finished == [7]


# ---- progress (db + live merge) -------------------------------------------


def test_progress_merges_db_counts_and_live_state(client):
    run_id = _seed_run(client)
    with client.app.state.sessions() as s:
        q = s.get(Question, "Q01")
        qv_id = sorted(q.versions, key=lambda v: v.version)[-1].id
        s.add(Response(run_id=run_id, ai_id="A1", question_version_id=qv_id, attempt=1,
                       status="ok", collector_mode="automatic"))
        s.add(Response(run_id=run_id, ai_id="A1", question_version_id=qv_id, attempt=2,
                       status="blocked_captcha", collector_mode="automatic"))
        s.commit()
    client.post(f"/api/runs/{run_id}/start")
    r = client.get(f"/api/runs/{run_id}/progress")
    assert r.status_code == 200
    data = r.json()
    assert data["responses_by_ai"] == {"A1": 2}
    assert data["ok_by_ai"] == {"A1": 1}
    assert data["running"] is True
    assert data["current"]["key"] == "A1-A005-1"


def test_progress_404_on_unknown_run(client):
    assert client.get("/api/runs/999/progress").status_code == 404


# ---- agent import ----------------------------------------------------------


def test_import_agent_404_on_unknown_run(client, tmp_path):
    r = client.post("/api/runs/999/import-agent", json={"folder": str(tmp_path)})
    assert r.status_code == 404


def test_import_agent_400_on_missing_folder(client):
    run_id = _seed_run(client)
    r = client.post(f"/api/runs/{run_id}/import-agent",
                    json={"folder": "/does/not/exist/zzz"})
    assert r.status_code == 400
    assert "not a directory" in r.json()["detail"]


def test_import_agent_400_on_invalid_bundle(client, tmp_path):
    run_id = _seed_run(client)
    (tmp_path / "manifest.json").write_text("{not json")
    r = client.post(f"/api/runs/{run_id}/import-agent", json={"folder": str(tmp_path)})
    assert r.status_code == 400
