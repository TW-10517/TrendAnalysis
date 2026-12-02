"""T-011: KPI engine — denominators, Wilson ranges, Fisher test, overrides applied."""
import pytest
from sqlalchemy import select

from analysis.kpis import breakdown, compare, dataset, fisher_p, kpis, top_domains, top_urls, wilson
from analysis.pipeline import analyse_run
from backend.importer import import_run
from backend.models import Override, Response
from backend.november import convert


def test_wilson_known_values():
    lo, hi = wilson(11, 50)  # November: 22% mention rate
    assert round(lo, 3) == 0.128 and round(hi, 3) == 0.352
    assert wilson(0, 0) == (0.0, 0.0)
    lo, hi = wilson(0, 17)
    assert lo == 0.0 and 0.18 < hi < 0.19


def test_fisher_matches_reference():
    # reference: scipy.stats.fisher_exact([[3, 14], [9, 8]]).pvalue = 0.070729 (checked 2026-12-02)
    assert fisher_p(3, 17, 9, 17) == pytest.approx(0.070729, abs=1e-5)
    assert fisher_p(5, 10, 5, 10) == pytest.approx(1.0)
    assert fisher_p(0, 0, 1, 2) == 1.0


def row(group="B", status="ok", score=0, own=0, interp="gpu", ai="A1", brands=None, own_dom=False, cites=None):
    return {"response_id": 1, "ai_id": ai, "question_id": "Q08", "group": group, "status": status,
            "galleria_score": score, "own_group_score": own, "interpretation": interp, "own_domain_cited": own_dom,
            "brands": brands or {}, "citations": cites or [], "galleria_rank": None}


def test_denominators_exclude_group_c_and_not_collected():
    rows = [row(score=3, brands={"GALLERIA": {}}), row(score=0), row(group="C", score=3),
            row(status="not_shown", ai="A3"), row(status="blocked_captcha")]
    k = kpis(rows)
    assert k["mention_rate"]["n"] == 2 and k["mention_rate"]["k"] == 1
    assert k["first_place_rate"]["k"] == 1
    assert k["ai_overview_display_rate"] == {**k["ai_overview_display_rate"], "k": 0, "n": 1}


def test_gpu_reading_and_cited_not_named():
    cite = [{"url": "https://dospara.co.jp/a", "domain": "dospara.co.jp", "type": "own", "special": "", "galleria_nearby": False}]
    rows = [row(group="A", interp="gpu", score=1), row(group="A", interp="npu"), row(group="A", interp="both"),
            row(own_dom=True, cites=cite), row(own_dom=True, cites=cite, score=2)]
    k = kpis(rows)
    assert (k["gpu_reading_rate"]["k"], k["gpu_reading_rate"]["n"]) == (2, 3)
    assert (k["mention_rate_when_gpu"]["k"], k["mention_rate_when_gpu"]["n"]) == (1, 2)
    assert k["cited_not_named"] == 1
    assert (k["own_domain_citation_rate"]["k"], k["own_domain_citation_rate"]["n"]) == (2, 2)
    assert top_domains(rows)[0] == {"domain": "dospara.co.jp", "type": "own", "count": 2}
    assert top_urls(rows)[0]["count"] == 2


def test_share_of_voice_and_breakdown():
    rows = [row(brands={"GALLERIA": {}, "マウスコンピューター": {}}), row(ai="A4", brands={"マウスコンピューター": {}})]
    k = kpis(rows)
    assert k["share_of_voice"][0] == {"brand": "マウスコンピューター", "answers": 2, "share": 2 / 3}
    assert set(breakdown(rows, "ai_id")) == {"A1", "A4"}


def test_compare_marks_notable_only_when_significant():
    base = kpis([row(score=0)] * 15 + [row(score=2)] * 2)
    other = kpis([row(score=2)] * 14 + [row(score=0)] * 3)
    c = compare(base, other)["mention_rate"]
    assert c["notable"] and c["change"] > 0.6
    small = compare(kpis([row(score=0)] * 14 + [row(score=2)] * 3), kpis([row(score=0)] * 11 + [row(score=2)] * 6))
    assert not small["mention_rate"]["notable"]  # 3/17 -> 6/17 is within noise


def test_dataset_applies_overrides(session, fixtures, tmp_path):
    out = tmp_path / "imp"
    convert(fixtures / "nov/results.csv", fixtures / "nov/citations.csv", out, "2026-11")
    run = import_run(out, session, runs_dir=tmp_path / "runs")
    analyse_run(session, run.id)
    session.commit()
    rows = dataset(session, run.id)
    assert len(rows) == 4 and sum(r["status"] == "ok" for r in rows) == 2
    target = next(r for r in rows if r["galleria_score"] == 2)
    session.add(Override(target="response_label", natural_key=f"response:{target['response_id']}", field="galleria_score", value={"v": 3}))
    session.commit()
    analyse_run(session, run.id)  # re-label: the correction must survive
    session.commit()
    again = {r["response_id"]: r for r in dataset(session, run.id)}
    assert again[target["response_id"]]["galleria_score"] == 3
    assert again[target["response_id"]]["overridden"] == ["galleria_score"]
    assert kpis(list(again.values()))["first_place_rate"]["k"] == 1
