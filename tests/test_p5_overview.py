"""T-019: /api/overview returns what the Overview screen shows, consistent with /api/kpis."""
from backend.api.overview import OWN_FAMILY, brand_families, heatmap, own_citations
from tests.test_review_p34 import app_with_runs  # noqa: F401  (fixture)


def test_overview_defaults_to_latest_month_and_matches_kpis(app_with_runs):
    client, _ = app_with_runs
    o = client.get("/api/overview").json()
    assert o["month"] == "2026-12" and o["months"] == ["2026-12", "2026-11"] and o["diff"] is None
    k = client.get("/api/kpis", params={"months": "2026-12"}).json()["kpis"]
    assert o["kpis"]["mention_rate"] == k["mention_rate"]
    assert o["kpis"]["first_place_rate"] == k["first_place_rate"]
    assert {a["ai_id"] for a in o["by_ai"]} <= set(o["ai_names"])


def test_overview_compare_month_gives_changes(app_with_runs):
    client, _ = app_with_runs
    o = client.get("/api/overview", params={"months": "2026-12", "compare_month": "2026-11"}).json()
    d = o["diff"]["mention_rate"]
    assert d["change"] == 0 and d["notable"] is False  # same data both months


def test_overview_empty_database(tmp_path):
    from fastapi.testclient import TestClient
    from backend.app import create_app
    assert TestClient(create_app(tmp_path / "e.sqlite3")).get("/api/overview").json() == {"empty": True, "months": []}


def _row(ai, q, group="B", score=0, rank=None, brands=(), cited=False):
    return {"ai_id": ai, "question_id": q, "group": group, "galleria_score": score, "galleria_rank": rank,
            "brands": {b: {} for b in brands}, "own_domain_cited": cited}


def test_brand_families_group_makers_and_count_each_answer_once():
    groups = {"GALLERIA": "own", "ドスパラ": "own_related", "DAIV": "competitor_gpu"}
    rows = [_row("A1", "Q08", brands=("GALLERIA", "ドスパラ")), _row("A1", "Q09", brands=("DAIV", "G-Tune")),
            _row("A4", "Q10", brands=("マウスコンピューター",)), _row("A4", "Q11", brands=("ASUS",))]
    fam = {e["family"]: e for e in brand_families(rows, groups)}
    assert fam[OWN_FAMILY]["answers"] == 1 and fam[OWN_FAMILY]["own"]
    assert fam["Mouse (G-Tune, NEXTGEAR, DAIV)"]["answers"] == 2 and fam["Mouse (G-Tune, NEXTGEAR, DAIV)"]["rank"] == 1


def test_heatmap_best_rank_over_attempts_and_unranked_mention():
    rows = [_row("A1", "Q08", score=2, rank=3), _row("A1", "Q08", score=3, rank=1),
            _row("A3", "Q08", score=1), _row("A4", "Q08"), _row("A1", "Q01", group="A", score=3, rank=1)]
    (h,) = heatmap(rows)
    assert h["question_id"] == "Q08"
    assert h["cells"]["A1"] == {"rank": 1, "named": True, "answers": 2}
    assert h["cells"]["A3"]["rank"] is None and h["cells"]["A3"]["named"]
    assert h["cells"]["A4"]["named"] is False


def test_own_citations_counts_named_among_citing():
    rows = [_row("A1", "Q1", cited=True, score=2), _row("A1", "Q2", cited=True), _row("A3", "Q3", cited=False, score=3)]
    assert own_citations(rows) == [{"ai_id": "A1", "citing": 2, "named": 1}]


def test_heatmap_grid_has_both_scores_and_answer_ids(app_with_runs):
    client, _ = app_with_runs
    h = client.get("/api/heatmap", params={"months": "2026-11"}).json()
    assert h["month"] == "2026-11" and h["rows"] and h["ais"]
    cell = next(c for row in h["rows"] for c in row["cells"].values())
    assert {"galleria", "own_group", "rank", "collected", "answers", "response_ids", "statuses"} <= set(cell)
    assert cell["answers"] == len(cell["response_ids"]) >= cell["collected"]
    assert [r["group"] for r in h["rows"]] == sorted(r["group"] for r in h["rows"])
    a = client.get("/api/heatmap", params={"months": "2026-11", "ai": "A1"}).json()
    assert a["ais"] in ([], ["A1"])
