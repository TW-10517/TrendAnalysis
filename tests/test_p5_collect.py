"""T-020: run survey API over the run controller (assisted capture, retry, finish, import)."""
import pytest
from fastapi.testclient import TestClient

from backend.app import create_app
from backend.november import convert
from collector.runner import RunController
from tests.test_p2_collection import FakeWorker, page


@pytest.fixture()
def client(tmp_path, fixtures):
    app = create_app(tmp_path / "c.sqlite3")
    app.state.runs_dir = tmp_path / "runs"
    app.state.controller = RunController(app.state.sessions, tmp_path / "runs",
                                         worker=FakeWorker(page(fixtures, "chatgpt.html")))
    return TestClient(app)


def _new(client, **kw):
    body = {"month": "2026-12", "label": "Dec", "question_ids": ["Q01", "Q08"], "modes": {"A1": "assisted"},
            "attempts": {"A": 1, "B": 1}} | kw
    return client.post("/api/collect/runs", json=body)


def test_create_run_shows_next_question_per_ai(client):
    r = _new(client)
    assert r.status_code == 200
    s = r.json()
    assert s["per_ai"]["A1"]["total"] == 2 and s["next"]["A1"]["question_id"] == "Q01"
    assert s["next"]["A1"]["question_text"] == "AI PCのおすすめを教えて" and s["failed"] == []


def test_mode_not_allowed_is_a_clear_400(client):
    r = _new(client, modes={"A1": "automatic"})
    assert r.status_code == 400 and "not allowed" in r.json()["detail"]


def test_capture_override_retry_and_finish(client):
    run_id = _new(client).json()["run_id"]
    assert client.post(f"/api/collect/runs/{run_id}/assisted/open", json={"ai_id": "A1"}).json()["opened"]
    s = client.post(f"/api/collect/runs/{run_id}/assisted/capture",
                    json={"ai_id": "A1", "status": "login_wall", "reason": "login prompt"}).json()
    assert s["captured"] == "A1-Q01-1" and s["failed"][0]["status"] == "login_wall"
    assert s["next"]["A1"]["question_id"] == "Q08"
    s = client.post(f"/api/collect/runs/{run_id}/retry", json={}).json()
    assert s["queued"] == ["A1-Q01-1"] and s["next"]["A1"]["key"] == "A1-Q01-1"
    s = client.post(f"/api/collect/runs/{run_id}/assisted/capture", json={"ai_id": "A1"}).json()
    assert s["failed"] == [] and s["per_ai"]["A1"]["done"] == 1  # retried record replaces the failed one
    client.post(f"/api/collect/runs/{run_id}/assisted/capture", json={"ai_id": "A1"})
    s = client.post(f"/api/collect/runs/{run_id}/finish").json()
    assert s["per_ai"]["A1"]["done"] == 2 and s["next"]["A1"] is None
    resp = client.get("/api/responses", params={"months": "2026-12"}).json()
    items = resp["items"] if isinstance(resp, dict) else resp
    assert sorted(r["status"] for r in items) == ["ok", "ok"]  # the login wall was replaced


def test_capture_rejects_unknown_status(client):
    run_id = _new(client).json()["run_id"]
    r = client.post(f"/api/collect/runs/{run_id}/assisted/capture", json={"ai_id": "A1", "status": "nope"})
    assert r.status_code == 400


def test_import_agent_folder(client, tmp_path, fixtures):
    out = tmp_path / "agent"
    convert(fixtures / "nov/results.csv", fixtures / "nov/citations.csv", out, "2026-11")
    r = client.post("/api/collect/import", json={"path": str(out)})
    assert r.status_code == 200 and r.json()["month"] == "2026-11"
    assert client.post("/api/collect/import", json={"path": str(tmp_path)}).status_code == 400


def test_analyse_rules_only_in_background(client, tmp_path, fixtures):
    import time
    out = tmp_path / "agent"
    convert(fixtures / "nov/results.csv", fixtures / "nov/citations.csv", out, "2026-11")
    run_id = client.post("/api/collect/import", json={"path": str(out)}).json()["run_id"]
    assert client.post(f"/api/collect/runs/{run_id}/analyse", json={"use_llm": False}).json()["state"] == "running"
    for _ in range(50):
        st = client.get(f"/api/collect/runs/{run_id}/analyse").json()
        if st["state"] != "running":
            break
        time.sleep(0.05)
    assert st["state"] == "done" and st["analysis_run_id"] and st["done"] == st["total"] > 0
    k = client.get("/api/kpis", params={"months": "2026-11"}).json()
    assert k["n_collected"] > 0


def test_analyse_refuses_a_collecting_run(client):
    run_id = _new(client).json()["run_id"]
    assert client.post(f"/api/collect/runs/{run_id}/analyse", json={"use_llm": False}).status_code == 400


def test_problem_is_recorded_even_without_a_browser(tmp_path, fixtures):
    class Broken:
        def call(self, fn, timeout=300):
            raise RuntimeError("browser unavailable")

    app = create_app(tmp_path / "b.sqlite3")
    app.state.controller = RunController(app.state.sessions, tmp_path / "runs", worker=Broken())
    client = TestClient(app)
    run_id = _new(client).json()["run_id"]
    s = client.post(f"/api/collect/runs/{run_id}/assisted/capture",
                    json={"ai_id": "A1", "status": "login_wall", "reason": "login prompt"}).json()
    assert s["failed"][0]["status"] == "login_wall" and s["failed"][0]["status_reason"] == "login prompt"
    r = client.post(f"/api/collect/runs/{run_id}/assisted/capture", json={"ai_id": "A1"})
    assert r.status_code == 409 and "browser" in r.json()["detail"]  # a real capture still needs the browser
