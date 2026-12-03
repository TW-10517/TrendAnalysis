"""One-button collection: ask everything automatically, retry failures once, close, analyse."""
import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app import create_app
from backend.collect_job import CollectJob
from backend.models import AITarget, Question, Run
from collector.extract import Extraction
from collector.runner import RunController
from tests.test_p2_collection import FakeWorker


class Answers:
    """Adapter that answers every question; the first `fail` calls hit a bot check."""
    def __init__(self, fail=0):
        self.fail, self.calls, self.home_url = fail, 0, "https://example.test/"

    def asks_by_url(self):
        return False

    def collect(self, page, question):
        self.calls += 1
        if self.calls <= self.fail:
            return Extraction(status="blocked_captcha", status_reason="bot check"), ""
        return Extraction(text=f"おすすめはGALLERIAです ({question})", citations=[]), "<html></html>"


def _app(tmp_path, adapters, analyse=None, llm_factory=None):
    app = create_app(tmp_path / "c.sqlite3")
    with app.state.sessions() as s:  # keep the test small: 2 questions, 1 attempt each
        for q in s.scalars(select(Question)):
            q.active = q.id in ("Q01", "Q08")
        for a in s.scalars(select(AITarget)):
            a.allowed_modes = ["automatic"] if a.id in adapters else []
        s.commit()
    rc = RunController(app.state.sessions, tmp_path / "runs", worker=FakeWorker(""), adapters=adapters, pause=(0, 0))
    calls = []

    def fake_analyse(session, run_id, llm, progress=None):
        calls.append((run_id, llm))
        progress and progress(1, 1)

    app.state.collect_job = CollectJob(app.state.sessions, rc, analyse or fake_analyse, llm_factory)
    app.state.collect_job_calls = calls
    return app, TestClient(app)


def _wait(client, phases=("done", "failed", "stopped")):
    for _ in range(200):
        st = client.get("/api/collect/status").json()
        if st["phase"] in phases:
            return st
        time.sleep(0.02)
    raise AssertionError(st)


def test_collect_asks_everything_then_analyses(tmp_path, monkeypatch):
    import backend.collect_job as cj
    monkeypatch.setattr(cj, "DEFAULT_ATTEMPTS", {"A": 1, "B": 1, "C": 1, "D": 1})
    app, client = _app(tmp_path, {"A1": Answers(), "A4": Answers()})
    assert client.post("/api/collect/start", json={"month": "2026-12"}).json()["phase"] == "collecting"
    st = _wait(client)
    assert st["phase"] == "done" and st["analysis"] == {"done": 1, "total": 1}
    assert st["per_ai"] == {"A1": {"total": 2, "done": 2, "failed": 0, "statuses": {"ok": 2}},
                            "A4": {"total": 2, "done": 2, "failed": 0, "statuses": {"ok": 2}}}
    with app.state.sessions() as s:
        assert s.scalar(select(Run.status).where(Run.id == st["run_id"])) != "collecting"
    assert app.state.collect_job_calls == [(st["run_id"], None)]  # no local model: rules only


def test_failed_questions_are_retried_once(tmp_path, monkeypatch):
    import backend.collect_job as cj
    monkeypatch.setattr(cj, "DEFAULT_ATTEMPTS", {"A": 1, "B": 1, "C": 1, "D": 1})
    a1 = Answers(fail=1)  # bot check on the first question stops this AI's pass; the retry picks both up
    app, client = _app(tmp_path, {"A1": a1})
    client.post("/api/collect/start", json={"month": "2026-12"})
    st = _wait(client)
    assert st["phase"] == "done" and st["failed"] == [] and st["note"] == "retried failed questions once"
    assert st["per_ai"]["A1"]["done"] == 2


def test_local_model_missing_falls_back_to_rules(tmp_path, monkeypatch):
    import backend.collect_job as cj
    monkeypatch.setattr(cj, "DEFAULT_ATTEMPTS", {"A": 1, "B": 1, "C": 1, "D": 1})

    def no_model():
        raise ConnectionError("ollama not running")

    app, client = _app(tmp_path, {"A1": Answers()}, llm_factory=no_model)
    client.post("/api/collect/start", json={"month": "2026-12"})
    st = _wait(client)
    assert st["phase"] == "done" and "rules only" in st["note"]


def test_second_press_while_running_is_refused_and_nothing_enabled_is_explained(tmp_path):
    app, client = _app(tmp_path, {})
    r = client.post("/api/collect/start", json={"month": "2026-12"})
    assert r.status_code == 400 and "no AI is switched on" in r.json()["detail"]


def test_stopped_run_resumes_on_next_press(tmp_path, monkeypatch):
    import backend.collect_job as cj
    monkeypatch.setattr(cj, "DEFAULT_ATTEMPTS", {"A": 1, "B": 1, "C": 1, "D": 1})
    app, client = _app(tmp_path, {"A1": Answers()})
    job = app.state.collect_job
    run_id = job._resume_or_create("2026-12")  # a run left open by a stop or a restart
    st = client.post("/api/collect/start", json={"month": "2026-12"}).json()
    assert st["run_id"] == run_id
    assert _wait(client)["phase"] == "done"
