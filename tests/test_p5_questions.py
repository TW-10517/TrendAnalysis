"""T-021: question bank management — every wording change is a new version; nothing is deleted."""
import pytest
from fastapi.testclient import TestClient

from backend.app import create_app


@pytest.fixture()
def client(tmp_path):
    return TestClient(create_app(tmp_path / "q.sqlite3"))


def test_create_assigns_next_id_and_version_1(client):
    r = client.post("/api/questions", json={"group": "B", "text": "音楽生成AIにおすすめのPCは？", "tags": ["music"]})
    assert r.status_code == 201
    q = r.json()
    assert q["id"] == "Q18" and q["versions"][0]["version"] == 1 and q["tags"] == ["music"]
    assert client.post("/api/questions", json={"group": "C", "text": "ドスパラの保証は？"}).json()["id"] == "N05"
    assert client.post("/api/questions", json={"group": "Z", "text": "x x"}).status_code == 400
    assert client.post("/api/questions", json={"group": "B", "text": "dup", "id": "Q01"}).status_code == 409


def test_text_change_needs_reason_and_keeps_history(client):
    assert client.put("/api/questions/Q01/text", json={"text": "AI PCのおすすめは？"}).status_code == 400
    q = client.put("/api/questions/Q01/text", json={"text": "AI PCのおすすめは？", "reason": "shorter"}).json()
    v1, v2 = q["versions"]
    assert (v1["version"], v2["version"]) == (1, 2) and v1["valid_to"] and v2["valid_to"] is None
    assert v2["change_reason"] == "shorter" and v2["minor"] is False
    q = client.put("/api/questions/Q01/text", json={"text": "AI PCのおすすめは?", "minor": True}).json()
    assert q["versions"][-1]["minor"] is True  # typo fix: still comparable
    assert client.put("/api/questions/Q01/text", json={"text": "AI PCのおすすめは?", "minor": True}).status_code == 400


def test_retire_restore_tags_and_reorder(client):
    assert client.patch("/api/questions/Q02", json={"active": False}).json()["active"] is False
    assert [q["id"] for q in client.get("/api/questions").json()].count("Q02") == 1  # retired, not deleted
    assert client.patch("/api/questions/Q02", json={"tags": ["Bad Tag"]}).status_code == 400
    ids = [q["id"] for q in client.post("/api/questions/order", json={"ids": ["Q17", "Q01"]}).json()]
    assert ids[:3] == ["Q17", "Q01", "Q02"]
    assert client.post("/api/questions/order", json={"ids": ["Q01", "Q01"]}).status_code == 400


def test_csv_round_trip_adds_and_versions(client):
    body = client.get("/api/questions-export.csv").content.decode("utf-8-sig")
    assert body.splitlines()[0] == '"id","group","text","tags","active","version"'
    csv_text = ('id,group,text,tags,active\n'
                'Q01,A,AI PCを選ぶなら？,big_word,yes\n'
                ',B,3D生成AIにおすすめのPCは？,3d,yes\n')
    r = client.post("/api/questions-import", json={"csv": csv_text}).json()
    assert r == {"added": ["Q18"], "changed": ["Q01"]}
    assert client.get("/api/questions/Q01").json()["versions"][-1]["change_reason"] == "CSV import"


def test_csv_import_is_all_or_nothing(client):
    bad = 'id,group,text,tags\n,B,ok question,ok\n,B,x,bad tag!\n'
    r = client.post("/api/questions-import", json={"csv": bad})
    assert r.status_code == 400 and "line 3" in r.json()["detail"]
    assert len(client.get("/api/questions").json()) == 21
