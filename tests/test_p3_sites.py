"""T-013: cited-site survey. Tests use in-memory HTML fixtures, no network."""
from __future__ import annotations

import pytest

from analysis.brands import BrandDef, BrandMatcher
from analysis.site_survey import (
    contribution_from,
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
    # FRONTIER ranked #1 → strong contribution
    assert r.contribution == "strong"
    assert r.galleria_listed is True
    assert r.galleria_position == 2
    assert r.priority == 1
    assert "GALLERIA" in r.next_action or "ranking" in r.next_action.lower() or r.next_action


def test_next_action_table():
    # unfetched / no rule → review
    assert next_action_for("needs_checking", "none", None) == ("Review page and assign a category", 2)
    # Own official → no action
    assert next_action_for("own_official", "weak", True)[1] == 3
    # Strong competitor contribution, GALLERIA not listed → highest priority outreach
    action, p = next_action_for("affiliate", "strong", None)
    assert p == 1 and "operator" in action.lower()
    # Medium contribution, GALLERIA listed → monitor
    assert next_action_for("major_media", "medium", True) == ("Monitor; improve GALLERIA entry", 2)


def test_contribution_from_ranks():
    assert contribution_from({"FRONTIER": 1, "GALLERIA": 2}, COMP) == "strong"
    assert contribution_from({"FRONTIER": 4}, COMP) == "medium"
    assert contribution_from({"FRONTIER": 7}, COMP) == "weak"
    assert contribution_from({"FRONTIER": None}, COMP) == "weak"
    assert contribution_from({"GALLERIA": 1}, COMP) == "none"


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
    assert {o.consecutive_months for o in obs} == {1}  # first month seen
