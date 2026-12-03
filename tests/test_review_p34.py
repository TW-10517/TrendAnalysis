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


def _ok_ids(client, month):
    return [r["id"] for r in client.get("/api/responses", params={"months": month}).json()["items"] if r["status"] == "ok"]


def test_review4_no_formulas_in_exports(app_with_runs, tmp_path):
    import io
    from openpyxl import load_workbook
    from backend.api.exports import to_csv, to_xlsx
    rows = [{"text": '=HYPERLINK("http://evil","x")', "n": -1}, {"text": "@SUM(A1)", "n": 2}]
    csv_text = to_csv(["text", "n"], rows).decode("utf-8-sig")
    assert "\"'=HYPERLINK" in csv_text and "\"'@SUM" in csv_text and '"-1"' in csv_text
    ws = load_workbook(io.BytesIO(to_xlsx("t", ["text", "n"], rows))).active
    assert ws["A2"].data_type == "s" and ws["A2"].value == '=HYPERLINK("http://evil","x")'  # text, not a formula
    assert ws["B2"].value == -1


def test_review6_exports_apply_corrections(app_with_runs):
    client, ids = app_with_runs
    rid = next(i for i in _ok_ids(client, "2026-11"))
    assert client.post("/api/overrides", json={"target": "response_label", "natural_key": f"response:{rid}",
                                               "field": "galleria_score", "value": 3}).status_code == 201
    csv_text = client.get("/api/export/responses.csv", params={"months": "2026-11"}).content.decode("utf-8-sig")
    import csv, io
    row = next(r for r in csv.DictReader(io.StringIO(csv_text)) if r["response_id"] == str(rid))
    assert row["galleria_score"] == "3"


@pytest.mark.parametrize("field,value", [("galleria_score", "3"), ("galleria_score", 7), ("interpretation", "foo"),
                                         ("galleria_score", True), ("text", "x")])
def test_review6_override_values_validated(app_with_runs, field, value):
    client, ids = app_with_runs
    rid = _ok_ids(client, "2026-11")[0]
    r = client.post("/api/overrides", json={"target": "response_label", "natural_key": f"response:{rid}",
                                            "field": field, "value": value})
    assert r.status_code == 400
    assert client.get("/api/kpis", params={"months": "2026-11"}).status_code == 200


def test_review6_own_group_correction_counts(app_with_runs):
    client, ids = app_with_runs
    before = client.get("/api/kpis", params={"months": "2026-11"}).json()["kpis"]["own_group_mention_rate"]["k"]
    from sqlalchemy import select
    from backend.models import Response, ResponseLabel
    with client.app.state.sessions() as s:
        rid = s.scalar(select(ResponseLabel.response_id).join(Response, Response.id == ResponseLabel.response_id)
                       .where(Response.run_id == ids["2026-11"], ResponseLabel.own_group_score != 0))
    assert before >= 1 and rid is not None
    client.post("/api/overrides", json={"target": "response_label", "natural_key": f"response:{rid}",
                                        "field": "own_group_score", "value": 0})
    after = client.get("/api/kpis", params={"months": "2026-11"}).json()["kpis"]["own_group_mention_rate"]["k"]
    assert after == before - 1


def test_review9_export_filename_is_safe(app_with_runs):
    client, ids = app_with_runs
    r = client.get("/api/export/responses.csv", params={"months": 'x"; filename=evil.bat; a="'})
    assert r.status_code == 200
    cd = r.headers["content-disposition"]
    assert cd.count("filename=") == 1 and ";" not in cd.split("filename=")[1]
    r = client.get("/api/export/responses.csv", params={"months": "２０２６-11"})
    assert r.status_code == 200


from analysis.brands import BrandDef, BrandMatcher  # noqa: E402
from backend.seed import BRANDS  # noqa: E402

M = BrandMatcher([BrandDef(n, a, g, r) for n, a, g, r, _ in BRANDS])


def _scores(text):
    return {m.brand: m.score for m in M.analyse(text)}


def test_review7_top_pick_in_prose_scores_3():
    assert _scores("GALLERIAが最もおすすめです。")["GALLERIA"] == 3
    s = _scores("最もおすすめはGALLERIAで、次点はDAIVです。")
    assert s["GALLERIA"] == 3 and s["マウスコンピューター"] == 1


@pytest.mark.parametrize("text,brand", [
    ("詳しくは各メーカーの公式HPで確認してください", "HP"),
    ("マウスとキーボードが付属するゲーミングPC", "マウスコンピューター"),
    ("- マウスとキーボードが付属", "マウスコンピューター"),
])
def test_review7_everyday_words_are_not_brands(text, brand):
    assert brand not in _scores(text)


@pytest.mark.parametrize("text,brand", [
    ("HPのOMENシリーズ", "HP"), ("日本HPのワークステーション", "HP"),
    ("マウスコンピューターのDAIV", "マウスコンピューター"), ("マウスのPCがおすすめ", "マウスコンピューター"),
])
def test_review7_real_brand_mentions_still_found(text, brand):
    assert brand in _scores(text)


def test_review13_official_categories_only_from_domains():
    from analysis.site_survey import categorise
    own_only = categorise("review-blog.example", "<h2>GALLERIA XA7C</h2>", {"GALLERIA": 1}, [], {}, {"GALLERIA"}, {"DAIV"})
    comp_only = categorise("review-blog.example", "<h2>DAIV</h2>", {"マウスコンピューター": 1}, [], {},
                           {"GALLERIA"}, {"マウスコンピューター"})
    assert own_only[0] == comp_only[0] == "needs_checking"
    assert categorise("dospara.co.jp", "", {}, [], {"dospara.co.jp": ("own", "own_official")}, set(), set())[0] == "own_official"


def test_review8_kpi_filters_and_comparable_only(app_with_runs):
    client, ids = app_with_runs
    base = client.get("/api/kpis", params={"months": "2026-11"}).json()["n_rows"]
    assert client.get("/api/kpis", params={"months": "2026-11", "tag": "image_generation"}).json()["n_rows"] == 1
    assert client.get("/api/kpis", params={"months": "2026-11", "collector_mode": "assisted"}).json()["n_rows"] == 0
    assert client.get("/api/kpis", params={"months": "2026-11", "collector_mode": "agent"}).json()["n_rows"] == base
    # change Q08's wording between the months: comparable_only drops Q08 from the comparison
    from backend.models import QuestionVersion
    with client.app.state.sessions() as s:
        s.add(QuestionVersion(question_id="Q08", version=2, text="画像生成AIに向くPCは？", change_reason="test"))
        s.commit()
    # December responses still point at v1 in this fixture, so re-point by importing again under v2
    from backend.importer import import_run
    from backend.november import convert
    from pathlib import Path
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "jan"
        convert(Path(__file__).parent / "fixtures/nov/results.csv", Path(__file__).parent / "fixtures/nov/citations.csv", out, "2027-01")
        with client.app.state.sessions() as s:
            import_run(out, s, runs_dir=Path(d) / "runs")
            s.commit()
    all_q = client.get("/api/kpis/compare", params={"months": "2027-01", "compare_month": "2026-11"}).json()
    comp = client.get("/api/kpis/compare", params={"months": "2027-01", "compare_month": "2026-11",
                                                   "comparable_only": "true"}).json()
    assert comp["base"]["n"] < all_q["base"]["n"] or comp["compare"]["n"] < all_q["compare"]["n"]
