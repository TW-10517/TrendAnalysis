"""BUG-029 (report follows the spec's 12 items) and BUG-030 (site total/dedupe, export columns)."""
import csv
import io

from pypdf import PdfReader

from backend.models import SiteObservation
from backend.reporting import REPORT_ITEMS
from tests.test_review_p34 import app_with_runs  # noqa: F401  (fixture)


def _report(client, run_id):
    return client.get(f"/api/reports/{run_id}", params={"draft": "true"}).json()


def test_report_has_every_spec_item(app_with_runs):
    client, ids = app_with_runs
    items = _report(client, ids["2026-12"])["items"]
    assert len(REPORT_ITEMS) == 13  # cover + the spec's 12 items
    for key, _ in REPORT_ITEMS:
        if key not in ("cover", "summary"):
            assert key in items, key


def test_heatmap_is_ai_by_question_with_both_scores(app_with_runs):
    client, ids = app_with_runs
    hm = _report(client, ids["2026-12"])["items"]["heatmap"]
    assert hm, "heatmap empty"
    q, ais = next(iter(hm.items()))
    cell = next(iter(ais.values()))
    assert set(cell) == {"galleria", "own_group", "n"} and cell["n"] >= 1


def test_second_month_compares_and_lists_url_changes(app_with_runs):
    client, ids = app_with_runs
    items = _report(client, ids["2026-12"])["items"]
    assert not items["headline_kpis"]["vs_previous"].get("baseline")
    assert items["citations"]["new_urls"] == [] and items["citations"]["dropped_urls"] == []  # same data both months
    assert len(items["citations"]["top_urls"]) <= 20


def test_run_log_counts_statuses_per_ai(app_with_runs):
    client, ids = app_with_runs
    rl = _report(client, ids["2026-11"])["items"]["run_log"]
    assert rl["ais"] and sum(sum(v.values()) for v in rl["status_by_ai"].values()) > 0
    assert "Wilson" in rl["method"]


def test_spec_match_explains_empty_products_table(app_with_runs):
    client, ids = app_with_runs
    sm = _report(client, ids["2026-11"])["items"]["headline_kpis"]["spec_match"]
    assert sm["value"] is None and "products" in sm["note"]


def test_recommendations_at_most_three_with_evidence(app_with_runs):
    client, ids = app_with_runs
    recs = _report(client, ids["2026-11"])["items"]["recommendations"]
    assert len(recs) <= 3 and all(r["action"] and r["evidence"] for r in recs)


def test_pdf_renders_tables_and_japanese(app_with_runs):
    client, ids = app_with_runs
    pdf = client.get(f"/api/reports/{ids['2026-11']}/pdf", params={"draft": "true"}).content
    text = "".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf)).pages)
    assert "ヒートマップ" in text and "実施記録" in text and "Question" in text


def test_sites_total_is_full_count_and_dedupes_resurvey(app_with_runs):
    client, ids = app_with_runs
    all_items = client.get("/api/sites").json()
    page = client.get("/api/sites", params={"limit": 1}).json()
    assert page["total"] == all_items["total"] and len(page["items"]) <= 1
    if all_items["items"]:
        first = all_items["items"][0]
        with client.app.state.sessions() as s:
            o = s.query(SiteObservation).filter_by(id=first["id"]).one() if "id" in first else \
                s.query(SiteObservation).first()
            s.add(SiteObservation(**{c.name: getattr(o, c.name) for c in o.__table__.columns if c.name != "id"}))
            s.commit()
        assert client.get("/api/sites").json()["total"] == all_items["total"]


def test_responses_export_has_spec_columns(app_with_runs):
    client, _ = app_with_runs
    body = client.get("/api/export/responses.csv").content.decode("utf-8-sig")
    header = next(csv.reader(io.StringIO(body)))
    for col in ("brands_all", "products", "reasons", "specs", "cited_urls", "misinformation"):
        assert col in header, col


def test_report_published_in_old_format_still_downloads(app_with_runs):
    """Code review: frozen reports keep their stored shape; rendering must not fail on it."""
    from backend.reporting import ReportBundle, render_pdf, render_pptx
    old = ReportBundle(run_id=1, month="2026-11", generated_at="2026-12-01", analyser="v1", summary="old",
                       items={"headline_kpis": {"n": 2, "mention_rate": {"k": 1, "n": 2, "value": 0.5}},
                              "site_actions": [{"url": "https://x"}], "risks": ["Small sample"]})
    assert render_pdf(old)[:4] == b"%PDF"
    assert render_pptx(old)[:2] == b"PK"


def test_risk_quote_falls_back_to_dospara():
    from backend.reporting import _quote
    text = "x" * 200 + "ドスパラは避けた方がいい" + "y" * 200
    assert "ドスパラ" in _quote(text, ("GALLERIA", "ドスパラ"))
    assert _quote("abc", ("GALLERIA",)) == "abc"
