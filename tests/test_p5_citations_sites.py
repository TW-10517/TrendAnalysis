"""T-024: citations/diff + site-observation review via overrides."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app import create_app
from backend.models import (
    AnalysisRun,
    Citation,
    QuestionVersion,
    Response,
    Run,
    Site,
    SiteObservation,
)


def _add_citation(s, response, url, domain, type_="third_party"):
    s.add(Citation(response_id=response.id, position=1,
                   url_raw=url, url_canonical=url, domain=domain, citation_type=type_))


@pytest.fixture()
def client(tmp_path):
    app = create_app(tmp_path / "cs.sqlite3")
    client = TestClient(app)
    with app.state.sessions() as s:
        qv = s.scalar(select(QuestionVersion.id).where(QuestionVersion.question_id == "Q01"))

        # Two runs in two months. One URL in both, one only-nov, one only-dec.
        nov = Run(month="2026-11", status="done", collector_modes={"A1": "assisted"})
        dec = Run(month="2026-12", status="done", collector_modes={"A1": "assisted"})
        s.add_all([nov, dec]); s.flush()

        def resp(run, ai="A1"):
            r = Response(run_id=run.id, ai_id=ai, question_version_id=qv, attempt=1,
                         status="ok", text="t", collector_mode="assisted")
            s.add(r); s.flush(); return r

        r_nov = resp(nov)
        r_dec = resp(dec)
        _add_citation(s, r_nov, "https://a.example/common", "a.example")
        _add_citation(s, r_dec, "https://a.example/common", "a.example")
        _add_citation(s, r_nov, "https://b.example/only-nov", "b.example")
        _add_citation(s, r_dec, "https://c.example/only-dec", "c.example")
        _add_citation(s, r_dec, "https://c.example/only-dec", "c.example")  # weight 2

        # SiteObservations for the sites page
        for url, domain in [
            ("https://a.example/common", "a.example"),
            ("https://c.example/only-dec", "c.example"),
        ]:
            s.add(Site(url_canonical=url, domain=domain, operator=""))
        s.add(SiteObservation(url_canonical="https://a.example/common", run_id=dec.id,
                              site_category="third_party", citation_count=2,
                              contribution="medium", next_action="monitor",
                              priority=2, fetch_status="ok", reviewed=False))
        s.add(SiteObservation(url_canonical="https://c.example/only-dec", run_id=dec.id,
                              site_category="affiliate", citation_count=5,
                              contribution="strong", next_action="outreach",
                              priority=1, fetch_status="ok", reviewed=False))
        s.commit()
    return client


def test_diff_lists_new_and_dropped_urls(client):
    r = client.get("/api/citations/diff",
                   params={"month": "2026-12", "compare_month": "2026-11"})
    assert r.status_code == 200
    data = r.json()
    new_urls = [x["url_canonical"] for x in data["new"]]
    dropped = [x["url_canonical"] for x in data["dropped"]]
    assert new_urls == ["https://c.example/only-dec"]
    assert data["new"][0]["count"] == 2
    assert dropped == ["https://b.example/only-nov"]


def test_diff_is_empty_when_both_months_identical(client):
    r = client.get("/api/citations/diff",
                   params={"month": "2026-12", "compare_month": "2026-12"})
    data = r.json()
    assert data["new"] == []
    assert data["dropped"] == []


def test_diff_with_unknown_month_returns_only_the_other_side(client):
    r = client.get("/api/citations/diff",
                   params={"month": "2027-01", "compare_month": "2026-12"})
    data = r.json()
    assert data["new"] == []
    assert len(data["dropped"]) == 2  # everything in dec is "dropped" when future month is empty


def test_sites_list_sorted_by_priority(client):
    r = client.get("/api/sites").json()
    urls = [i["url_canonical"] for i in r["items"]]
    assert urls[0] == "https://c.example/only-dec"  # priority 1 first


def test_sites_driving_returns_strong_and_medium(client):
    r = client.get("/api/sites/driving").json()
    assert len(r) == 2


def test_mark_site_reviewed_through_overrides(client):
    body = {"target": "site_observation",
            "natural_key": "url:https://c.example/only-dec",
            "field": "reviewed", "value": True, "author": "qa"}
    r = client.post("/api/overrides", json=body)
    assert r.status_code == 201
    listing = client.get("/api/overrides").json()
    row = [o for o in listing if o["target"] == "site_observation"]
    assert len(row) == 1
    assert row[0]["value"] is True
