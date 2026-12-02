"""T-033: on-demand /api/ask endpoint, driven by a fake collector."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.app import create_app
from backend.api.ask import get_collector
from collector.extract import ExtractedCitation, Extraction


class FakeCollector:
    """Deterministic stand-in for the Playwright-backed collector.

    `scripts` is a dict ai_id -> Extraction (or callable(question) -> Extraction).
    """

    def __init__(self, scripts):
        self.scripts = scripts
        self.calls: list[tuple[str, str]] = []

    def collect(self, adapter, question: str):
        self.calls.append((adapter.ai_id, question))
        value = self.scripts.get(adapter.ai_id)
        if callable(value):
            value = value(question)
        if isinstance(value, Exception):
            raise value
        if value is None:
            return Extraction(status="error", status_reason="no script"), ""
        return value, ""


@pytest.fixture()
def client(tmp_path):
    app = create_app(tmp_path / "ask.sqlite3")
    collector = FakeCollector({})
    app.dependency_overrides[get_collector] = lambda: collector
    client = TestClient(app)
    client.collector = collector  # type: ignore[attr-defined]
    return client


def _ex(text, cites=()):
    citations = [ExtractedCitation(position=i + 1, url=u, site_name="", title="", placement="body")
                 for i, u in enumerate(cites)]
    return Extraction(text=text, model_name="", web_search="yes", citations=list(citations))


def test_ask_runs_one_ai_and_returns_labelled_answer(client):
    client.collector.scripts["A1"] = _ex(
        "GALLERIA XA7C-R47 is a strong gaming PC with an RTX 4070.\n"
        "FRONTIER also offers similar performance.",
        cites=["https://www.dospara.co.jp/x", "https://example.com/y"],
    )
    r = client.post("/api/ask", json={"question": "best gaming PC", "ais": ["A1"]})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["question"] == "best gaming PC"
    [res] = data["results"]
    assert res["ai_id"] == "A1"
    assert res["ai_name"] == "ChatGPT"
    assert res["status"] == "ok"
    assert "GALLERIA" in res["text"]
    brands = {b["brand"] for b in res["brands"]}
    assert "GALLERIA" in brands
    assert res["galleria_score"] >= 1
    assert res["own_domain_cited"] is True
    assert len(res["citations"]) == 2
    assert client.collector.calls == [("A1", "best gaming PC")]


def test_ask_fans_out_to_every_requested_ai(client):
    client.collector.scripts.update({
        "A1": _ex("GALLERIA XA7C"),
        "A3": _ex("No sources available."),
        "A4": _ex("FRONTIER machine recommended."),
    })
    r = client.post("/api/ask", json={"question": "q", "ais": ["A1", "A3", "A4"]})
    assert r.status_code == 200
    ai_ids = [res["ai_id"] for res in r.json()["results"]]
    assert ai_ids == ["A1", "A3", "A4"]


def test_ask_reports_blocked_status_without_retry(client):
    client.collector.scripts["A4"] = Extraction(status="blocked_captcha", status_reason="bot check detected")
    r = client.post("/api/ask", json={"question": "q", "ais": ["A4"]})
    [res] = r.json()["results"]
    assert res["status"] == "blocked_captcha"
    assert res["text"] == ""


def test_ask_surfaces_adapter_exceptions_as_error_status(client):
    client.collector.scripts["A1"] = RuntimeError("playwright crashed")
    r = client.post("/api/ask", json={"question": "q", "ais": ["A1"]})
    [res] = r.json()["results"]
    assert res["status"] == "error"
    assert "playwright crashed" in res["status_reason"]


def test_ask_rejects_unknown_ai(client):
    r = client.post("/api/ask", json={"question": "q", "ais": ["A1", "ZZZ"]})
    assert r.status_code == 400
    assert "ZZZ" in r.json()["detail"]


def test_ask_rejects_empty_payload(client):
    r = client.post("/api/ask", json={"question": "", "ais": ["A1"]})
    assert r.status_code == 422
    r2 = client.post("/api/ask", json={"question": "q", "ais": []})
    assert r2.status_code == 422
