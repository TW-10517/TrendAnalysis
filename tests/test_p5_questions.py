"""T-021: POST/PATCH endpoints for the Questions screen.

The seed loads 21 questions (T-002), so the list endpoint starts non-empty.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app import create_app
from backend.models import Question, QuestionVersion


@pytest.fixture()
def client(tmp_path):
    return TestClient(create_app(tmp_path / "q.sqlite3"))


def test_list_returns_the_21_seeded_questions(client):
    rows = client.get("/api/questions").json()
    assert len(rows) == 21
    assert {r["group"] for r in rows} == {"A", "B", "C"}


def test_group_filter_applies(client):
    rows = client.get("/api/questions?group=A").json()
    assert rows and all(r["group"] == "A" for r in rows)


def test_create_question_adds_version_1_and_bumps_display_order(client):
    body = {"id": "Q99", "group": "A", "text": "新しい質問", "tags": ["custom"]}
    r = client.post("/api/questions", json=body)
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["id"] == "Q99"
    assert data["text"] == "新しい質問"
    assert data["version"] == 1
    assert data["tags"] == ["custom"]

    # Duplicate id → 409
    assert client.post("/api/questions", json=body).status_code == 409


def test_create_rejects_bad_id_and_group(client):
    assert client.post("/api/questions", json={"id": "bad", "group": "A", "text": "x"}).status_code == 422
    assert client.post("/api/questions", json={"id": "Q99", "group": "Z", "text": "x"}).status_code == 422


def test_patch_text_without_minor_requires_reason_and_bumps_version(client):
    # Change Q01's text
    r = client.patch("/api/questions/Q01", json={"text": "書き直し"})
    assert r.status_code == 422  # change_reason required

    r = client.patch("/api/questions/Q01", json={"text": "書き直し", "change_reason": "clarity"})
    assert r.status_code == 200
    data = r.json()
    assert data["version"] == 2
    assert data["text"] == "書き直し"

    # Previous version closed, new one open
    with client.app.state.sessions() as s:
        versions = s.scalars(
            select(QuestionVersion).where(QuestionVersion.question_id == "Q01")
            .order_by(QuestionVersion.version)
        ).all()
        assert [v.version for v in versions] == [1, 2]
        assert versions[0].valid_to is not None
        assert versions[1].valid_to is None


def test_patch_minor_fix_updates_in_place_without_new_version(client):
    r = client.patch("/api/questions/Q01", json={"text": "typo-fix", "minor": True, "change_reason": "typo"})
    assert r.status_code == 200
    assert r.json()["version"] == 1
    assert r.json()["text"] == "typo-fix"
    with client.app.state.sessions() as s:
        count = len(s.get(Question, "Q01").versions)
        assert count == 1


def test_patch_retire_and_tags(client):
    r = client.patch("/api/questions/Q01", json={"active": False, "tags": ["gpu", "review"]})
    assert r.status_code == 200
    data = r.json()
    assert data["active"] is False
    assert data["tags"] == ["gpu", "review"]


def test_patch_unknown_question_404(client):
    assert client.patch("/api/questions/ZZZ", json={"active": False}).status_code == 404
