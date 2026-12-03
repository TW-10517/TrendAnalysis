"""T-022: response explorer API — labels in the list, review queues, corrections, screenshots."""
from tests.test_review_p34 import app_with_runs  # noqa: F401  (fixture)


def test_list_has_labels_and_corrections_win(app_with_runs):
    client, ids = app_with_runs
    items = client.get("/api/responses", params={"months": "2026-11", "limit": 500}).json()["items"]
    ok = next(i for i in items if i["status"] == "ok")
    assert "galleria_score" in ok and "interpretation" in ok
    client.post("/api/overrides", json={"target": "response_label", "natural_key": f"response:{ok['id']}",
                                        "field": "galleria_score", "value": 3})
    again = next(i for i in client.get("/api/responses", params={"months": "2026-11"}).json()["items"] if i["id"] == ok["id"])
    assert again["galleria_score"] == 3 and again["overridden"] == ["galleria_score"]
    d = client.get(f"/api/responses/{ok['id']}").json()
    assert d["overrides"] == {"galleria_score": 3}


def test_queues_and_total(app_with_runs):
    client, _ = app_with_runs
    all_ = client.get("/api/responses", params={"months": "2026-11"}).json()
    ns = client.get("/api/responses", params={"months": "2026-11", "queue": "not_shown"}).json()
    assert ns["total"] == sum(1 for i in all_["items"] if i["status"] == "not_shown") >= 1
    assert all(i["status"] == "not_shown" for i in ns["items"])
    assert client.get("/api/responses", params={"queue": "nope"}).status_code == 400
    page = client.get("/api/responses", params={"months": "2026-11", "limit": 1}).json()
    assert page["total"] == all_["total"] and len(page["items"]) == 1


def test_detail_highlights_aliases_and_no_screenshot_outside_runs(app_with_runs):
    client, _ = app_with_runs
    items = client.get("/api/responses", params={"months": "2026-11"}).json()["items"]
    d = next(d for d in (client.get(f"/api/responses/{i['id']}").json() for i in items) if d["brands"])
    assert d["highlights"] and all(len(h) > 1 for h in d["highlights"])
    assert d["highlights"] == sorted(d["highlights"], key=len, reverse=True)  # longest first for matching
    assert client.get(f"/api/responses/{d['id']}/screenshot").status_code == 404
