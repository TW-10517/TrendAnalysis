"""T-013: cited-site survey. Tests use in-memory HTML fixtures, no network."""
from __future__ import annotations

import pytest

from analysis.brands import BrandDef, BrandMatcher
from analysis.site_survey import (
    contribution,
    driving_sites,
    detect_affiliate_networks,
    extract_last_updated,
    extract_operator,
    html_to_lines,
    listings,
    next_action_for,
    select_urls,
    survey,
    survey_one,
)
from backend.models import (
    AITarget,
    Brand,
    Citation,
    Domain,
    Question,
    QuestionVersion,
    Response,
    Run,
    SiteObservation,
)
from backend.seed import BRANDS


MATCHER = BrandMatcher([BrandDef(n, a, g, r) for n, a, g, r, _ in BRANDS])
OWN = {"GALLERIA", "THIRDWAVE", "ドスパラ", "raytrek"}
COMP = {"マウスコンピューター", "G-Tune", "NEXTGEAR", "DAIV", "FRONTIER",
        "パソコン工房", "TSUKUMO", "サイコム", "STORM", "ASUS", "MSI", "Apple",
        "NVIDIA DGX Spark", "HP", "Dell", "Lenovo", "自作PC",
        "Microsoft Surface", "富士通", "NEC", "Dynabook", "LG", "Acer"}

RANKING_HTML = """
<html><head><title>AI用PCランキング 2026</title></head>
<body>
<h1>AI用PCおすすめランキング</h1>
<p>更新日: 2026/11/01</p>
<ol>
<li>1位 FRONTIER のPC</li>
<li>2位 GALLERIA XA7C-R57</li>
<li>3位 マウスコンピューター DAIV FX</li>
</ol>
<a href="https://px.a8.net/abc">Buy here</a>
<footer>運営会社: Example Media株式会社</footer>
</body></html>
"""

AFFILIATE_HTML = """
<html><body>
<p>【PR】AIパソコンのおすすめはFRONTIER</p>
<a href="https://ck.jp.ap.valuecommerce.com/abc">link</a>
<a href="https://hb.afl.rakuten.co.jp/hgc/xyz">rakuten</a>
</body></html>
"""

UNFETCHABLE_HTML = ""


@pytest.mark.parametrize("html,expected", [
    (RANKING_HTML, ["A8.net"]),
    (AFFILIATE_HTML, ["ValueCommerce", "Rakuten"]),
    ("<p>plain page</p>", []),
    ("<a href='https://amzn.to/foo'>a</a>", ["Amazon"]),
    ("<a href='https://h.accesstrade.net/foo'>a</a>", ["AccessTrade"]),
    ("<a href='https://click.linksynergy.com/x'>a</a>", ["LinkShare"]),
    ("<a href='https://m.moshimo.com/x'>a</a>", ["Moshimo"]),
])
def test_detect_affiliate_networks(html, expected):
    assert sorted(detect_affiliate_networks(html)) == sorted(expected)


def test_operator_and_last_updated():
    assert extract_operator(RANKING_HTML).startswith("Example Media")
    assert extract_last_updated(RANKING_HTML) == "2026-11-01"
    assert extract_operator("<p>nothing here</p>") == ""
    assert extract_last_updated("<p>no date</p>") == ""


def test_listings_rank_galleria_and_competitors():
    lines = html_to_lines(RANKING_HTML)
    ranks, products = listings(lines, MATCHER)
    assert ranks.get("FRONTIER") == 1
    assert ranks.get("GALLERIA") == 2
    assert ranks.get("マウスコンピューター") == 3
    assert "GALLERIA XA7C-R57" in products.get("GALLERIA", [])


def test_survey_one_affiliate_page_strong_contribution():
    r = survey_one(
        "https://example-media.jp/best-ai-pcs/",
        RANKING_HTML,
        MATCHER,
        domain_table={},
        own_brands=OWN,
        competitor_brands=COMP,
        citation_count=5,
    )
    assert r.site_category == "affiliate"
    assert "A8.net" in r.affiliate_networks
    assert r.galleria_listed is True
    assert r.galleria_position == 2
    # no citing answers given: nothing to compare, so no contribution judgement (spec)
    assert r.contribution == "none"
    assert r.priority == 3 and r.next_action.startswith("アフィリエイトプログラム強化")


def test_survey_one_contribution_from_citing_answers():
    r = survey_one(
        "https://example-media.jp/best-ai-pcs/", RANKING_HTML, MATCHER, domain_table={}, own_brands=OWN,
        competitor_brands=COMP, citation_count=2, answer_competitors=[{"FRONTIER"}, {"Apple", "ASUS"}],
        n_ais=2,
    )
    assert r.contribution == "strong" and r.matched_competitors == ["FRONTIER"]


def test_next_action_table():
    """Survey spec table 区分ごとのNext Action; priority 1 = highest."""
    assert next_action_for("needs_checking", "none", None) == ("区分の確認（運営者・アフィリエイトリンクを確認）", 2)
    action, p = next_action_for("affiliate", "strong", False)
    assert p == 1 and action.startswith("アフィリエイトプログラム強化")  # 最優先: not listed + strong
    assert next_action_for("major_media", "weak", True)[1] == 3
    assert next_action_for("major_media", "weak", True, n_ais=2)[1] == 2  # cited by several AIs
    assert next_action_for("affiliate", "none", False)[1] == 2  # GALLERIA not listed
    action, p = next_action_for("own_official", "none", True, cited_not_named=True)
    assert p == 2 and action.startswith("自社SEO強化")
    assert next_action_for("own_official", "none", True)[1] == 3
    assert next_action_for("competitor_official", "strong", False)[0].startswith("競合の訴求内容の分析")


def test_contribution_compares_answers_with_page():
    page = {"マウスコンピューター", "FRONTIER"}
    assert contribution([{"マウスコンピューター", "FRONTIER", "ASUS"}], page)[0] == "strong"  # majority on page
    assert contribution([{"マウスコンピューター", "ASUS", "Apple"}], page)[0] == "medium"
    assert contribution([{"Apple"}], page) == ("weak", [])
    assert contribution([set()], page) == ("none", [])
    assert contribution([{"Apple", "ASUS", "HP"}], page, {"FRONTIER"})[0] == "strong"  # cited sentence names it
    assert contribution([set()], set(), set(), {"competitor"})[0] == "strong"  # competitor's own site


def test_driving_sites_needs_galleria_missing():
    from analysis.site_survey import SurveyResult
    a = SurveyResult("a", "a", citation_count=4, galleria_listed=False, contribution="strong", priority=1, consecutive_months=2)
    b = SurveyResult("b", "b", citation_count=9, galleria_listed=True, contribution="strong", priority=3)
    c = SurveyResult("c", "c", citation_count=1, galleria_listed=False, contribution="weak", priority=2)
    assert driving_sites([b, c, a]) == ["a"]


def test_survey_select_urls_and_persistence(session):
    # Minimal fixture: one run with 3 cited URLs at different frequencies.
    run = Run(month="2026-11", status="done")
    session.add(run)
    session.flush()
    qv = session.get(QuestionVersion, session.scalar(
        __import__("sqlalchemy").select(QuestionVersion.id).limit(1)
    ))
    resp = Response(run_id=run.id, ai_id="A1", question_version_id=qv.id,
                    attempt=1, status="ok", text="t")
    session.add(resp)
    session.flush()
    for i, (url, n) in enumerate([
        ("https://a.example/", 3),
        ("https://b.example/", 2),
        ("https://c.example/", 1),
    ]):
        for k in range(n):
            session.add(Citation(response_id=resp.id, position=i * 10 + k,
                                 url_raw=url, url_canonical=url, domain=url.split("/")[2]))
    session.flush()

    selected = select_urls(session, run.id)
    assert [u for u, _ in selected] == [
        "https://a.example/", "https://b.example/", "https://c.example/",
    ]

    fixtures = {
        "https://a.example/": RANKING_HTML,
        "https://b.example/": AFFILIATE_HTML,
        "https://c.example/": UNFETCHABLE_HTML,  # fetch failure
    }

    def fetcher(url: str) -> tuple[int, str]:
        html = fixtures[url]
        return (200, html) if html else (0, "")

    results = survey(session, run.id, analysis_run_id=None, fetcher=fetcher)
    by_url = {r.url_canonical: r for r in results}
    assert by_url["https://a.example/"].site_category == "affiliate"
    assert by_url["https://b.example/"].site_category == "affiliate"
    assert by_url["https://c.example/"].fetch_status == "failed"
    assert by_url["https://c.example/"].priority == 2  # needs_checking → review

    # Observation rows written, each append-only, one per URL.
    obs = session.scalars(
        __import__("sqlalchemy").select(SiteObservation).where(SiteObservation.run_id == run.id)
    ).all()
    assert len(obs) == 3
    # no analysis run here, so no answer competitors: no contribution, no streak (spec)
    assert {o.consecutive_months for o in obs} == {0}


def test_streak_counts_consecutive_strong_months(session, fixtures, tmp_path):
    """End to end: November fixture imported twice (Nov, Dec). The competitor's own page is cited,
    so it is 'strong' both months and the streak reaches 2; the unreadable own page stays 0."""
    from analysis.pipeline import analyse_run
    from backend.importer import import_run
    from backend.november import convert

    def fetcher(url):
        return (200, "<h2>1位 マウスコンピューター DAIV</h2>") if "mouse-jp" in url else (0, "")

    streaks = {}
    for month in ("2026-11", "2026-12"):
        out = tmp_path / month
        convert(fixtures / "nov/results.csv", fixtures / "nov/citations.csv", out, month)
        run = import_run(out, session, runs_dir=tmp_path / "runs")
        ar = analyse_run(session, run.id)
        streaks[month] = {r.url_canonical: r for r in survey(session, run.id, ar.id, fetcher=fetcher)}
        session.commit()
    mouse = "https://mouse-jp.co.jp/creator"
    assert streaks["2026-11"][mouse].contribution == "strong" and streaks["2026-11"][mouse].consecutive_months == 1
    assert streaks["2026-12"][mouse].consecutive_months == 2
    own = "https://dospara.co.jp/ai-pc/tfc-ai-stable-diffusion-basic.html"
    assert streaks["2026-12"][own].consecutive_months == 0
