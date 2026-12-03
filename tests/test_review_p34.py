"""Regression tests for the Phases 3-4 code review (2026-12-03)."""
import pytest
from fastapi.testclient import TestClient

from analysis.pipeline import analyse_run
from backend.app import create_app
from backend.importer import import_run
from backend.models import Run
from backend.november import convert


@pytest.fixture()
def app_with_runs(tmp_path, fixtures):
    """App with two imported months (Nov, Dec) from the November fixture, labelled."""
    app = create_app(tmp_path / "r.sqlite3")
    ids = {}
    with app.state.sessions() as s:
        for month in ("2026-11", "2026-12"):
            out = tmp_path / month
            convert(fixtures / "nov/results.csv", fixtures / "nov/citations.csv", out, month)
            run = import_run(out, s, runs_dir=tmp_path / "runs")
            analyse_run(s, run.id)
            ids[month] = run.id
        s.commit()
    return TestClient(app), ids


def test_review1_report_headline_has_kpis(app_with_runs):
    client, ids = app_with_runs
    rep = client.get(f"/api/reports/{ids['2026-11']}").json()
    h = rep["items"]["headline_kpis"]
    assert h["n"] == 2 and h["mention_rate"]["k"] == 1 and h["mention_rate"]["n"] == 2
    assert h["first_place_rate"]["value"] == 0.0
    assert rep["items"]["month_over_month"]["baseline"] is True  # first month


def test_review5_ai_overview_display_rate_counts_not_shown(app_with_runs):
    client, ids = app_with_runs
    k = client.get("/api/kpis", params={"months": "2026-11"}).json()["kpis"]
    assert (k["ai_overview_display_rate"]["k"], k["ai_overview_display_rate"]["n"]) == (0, 1)


def test_review11_compare_change_is_current_minus_previous(app_with_runs):
    client, ids = app_with_runs
    rep = client.get(f"/api/reports/{ids['2026-12']}").json()
    mom = rep["items"]["month_over_month"]
    assert mom["previous_month"] == "2026-11"  # picked automatically
    assert mom["diff"]["mention_rate"]["change"] == 0.0


def test_review2_pdf_uses_japanese_font(app_with_runs):
    client, ids = app_with_runs
    pdf = client.get(f"/api/reports/{ids['2026-11']}/pdf").content
    assert pdf.startswith(b"%PDF-") and b"HeiseiKakuGo-W5" in pdf
    import io
    from pypdf import PdfReader
    text = "".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf)).pages)
    assert "前月比" in text and "表紙" in text  # Japanese renders as text, not blank boxes


def test_review10_markup_in_summary_does_not_break_pdf(app_with_runs):
    client, ids = app_with_runs
    client.put(f"/api/reports/{ids['2026-11']}/summary", json={"text": "GALLERIA <b>強い & 好調"})
    r = client.get(f"/api/reports/{ids['2026-11']}/pdf")
    assert r.status_code == 200 and r.content.startswith(b"%PDF-")


def test_review3_published_report_is_frozen(app_with_runs):
    client, ids = app_with_runs
    rid = ids["2026-11"]
    client.put(f"/api/reports/{rid}/summary", json={"text": "公開版の要約"})
    assert client.post(f"/api/runs/{rid}/publish", json={}).status_code == 201
    resp_id = client.get("/api/responses", params={"months": "2026-11"}).json()["items"][0]["id"]
    ok = [r for r in client.get("/api/responses", params={"months": "2026-11"}).json()["items"] if r["status"] == "ok"]
    client.post("/api/overrides", json={"target": "response_label", "natural_key": f"response:{ok[0]['id']}",
                                        "field": "galleria_score", "value": 3})
    client.put(f"/api/reports/{rid}/summary", json={"text": "後から変更した要約"})
    pub = client.get(f"/api/reports/{rid}").json()
    assert pub["published"] is True and pub["summary"] == "公開版の要約"
    assert pub["items"]["headline_kpis"]["first_place_rate"]["k"] == 0  # correction not in the published report
    draft = client.get(f"/api/reports/{rid}", params={"draft": "true"}).json()
    assert draft["published"] is False and draft["summary"] == "後から変更した要約"
    assert draft["items"]["headline_kpis"]["first_place_rate"]["k"] == 1
