"""T-024: citation analysis and the site to-do list (owner, status, review queue)."""
from tests.test_review_p34 import app_with_runs  # noqa: F401  (fixture)


def test_citation_summary_compares_with_previous_month(app_with_runs):
    client, _ = app_with_runs
    s = client.get("/api/citations/summary", params={"months": "2026-12"}).json()
    assert s["month"] == "2026-12" and s["compare_month"] == "2026-11"
    assert s["new_urls"] == [] and s["dropped_urls"] == []  # same fixture both months
    assert s["top_urls"] and sum(s["by_citation_type"].values()) >= len(s["top_urls"])
    first = client.get("/api/citations/summary", params={"months": "2026-11"}).json()
    assert first["compare_month"] is None and first["new_urls"] == []


def test_citation_summary_respects_ai_filter(app_with_runs):
    client, _ = app_with_runs
    s = client.get("/api/citations/summary", params={"months": "2026-12", "ai": "ZZ"}).json()
    assert s["n_answers"] == 0 and s["top_urls"] == []


def _seed_site(client, run_id, url="https://example-media.jp/ai-pc", category="major_media", fetch="ok"):
    from backend.models import Site, SiteObservation
    with client.app.state.sessions() as s:
        if s.get(Site, url) is None:
            s.add(Site(url_canonical=url, domain="example-media.jp"))
        s.add(SiteObservation(url_canonical=url, run_id=run_id, site_category=category, galleria_listed=False,
                              contribution="strong", next_action="掲載依頼", priority=1, fetch_status=fetch))
        s.commit()


def test_site_owner_status_and_review_queue(app_with_runs):
    client, ids = app_with_runs
    _seed_site(client, ids["2026-12"])
    _seed_site(client, ids["2026-12"], "https://unknown.example/p", "needs_checking", "failed")
    items = client.get("/api/sites").json()["items"]
    assert items and items[0]["action_status"] == "todo"
    url = items[0]["url_canonical"]
    r = client.put("/api/sites/action", json={"url": url, "owner": "Sato", "status": "in_progress"})
    assert r.json() == {"owner": "Sato", "status": "in_progress"}
    row = next(i for i in client.get("/api/sites").json()["items"] if i["url_canonical"] == url)
    assert (row["owner"], row["action_status"]) == ("Sato", "in_progress")
    assert client.put("/api/sites/action", json={"url": url, "status": "maybe"}).status_code == 400
    assert client.put("/api/sites/action", json={"url": "https://nope", "owner": "x"}).status_code == 404
    review = client.get("/api/sites", params={"queue": "review"}).json()["items"]
    assert all(i["site_category"] == "needs_checking" or i["fetch_status"] != "ok" for i in review)


def test_driving_list_has_one_row_per_url(app_with_runs):
    client, ids = app_with_runs
    _seed_site(client, ids["2026-12"])
    _seed_site(client, ids["2026-12"])  # re-surveyed in the same run
    rows = client.get("/api/sites/driving").json()
    assert [r["url_canonical"] for r in rows] == ["https://example-media.jp/ai-pc"]
