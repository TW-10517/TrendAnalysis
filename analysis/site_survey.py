"""Cited-site survey (T-013).

For each page the AIs cited, record who runs it, whether GALLERIA is listed,
which competitors are listed, affiliate networks in use, a site category, how
much the page may be driving competitor recommendations, and the recommended
next action and its priority (survey spec table 11).

Fetching is injected so tests use fixtures. In production a fetcher that
calls the web with a timeout is passed in.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Iterable

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.models import (
    AnalysisRun,
    Brand,
    Citation,
    Domain,
    Response,
    Site,
    SiteObservation,
)

from .brands import BrandDef, BrandMatcher, ITEM, norm
from .urls import canonicalize, domain_of, registrable_matches

# Pages to fully re-survey per run beyond first-seen URLs (REQ-F7).
TOP_N = 20
# Request timeout for the default fetcher.
FETCH_TIMEOUT = 15

# Affiliate network detection. Each entry is a list of substring / regex
# markers found in the HTML source (links, tracking pixels, URL params).
AFFILIATE_PATTERNS = {
    "A8.net": [r"px\.a8\.net", r"//a8\.net/"],
    "ValueCommerce": [r"ck\.jp\.ap\.valuecommerce\.com", r"dalr\.valuecommerce\.ne\.jp"],
    "Moshimo": [r"//(?:af|m)\.moshimo\.com", r"af-moshimo"],
    "Amazon": [r"amazon\.co\.jp/[^\"']*tag=[^&\"']+", r"amzn\.to/"],
    "Rakuten": [r"hb\.afl\.rakuten\.co\.jp", r"//grp01\.ias\.rakuten\.co\.jp"],
    "LinkShare": [r"click\.linksynergy\.com", r"linkshare"],
    "AccessTrade": [r"h\.accesstrade\.net", r"ac\.accesstrade\.net"],
}

# "PR" / sponsored labels in Japanese affiliate-media pages.
PR_LABEL = re.compile(r"(^|[\s>【\[(（])(?:PR|AD|広告|提供|スポンサード|アフィリエイト)([\s<】\])）]|$)")

# Light HTML tag strip for text extraction. Full HTML parsing is not needed:
# brand and ranking matching work line-by-line.
_SCRIPT_STYLE = re.compile(r"<(script|style)\b[^>]*>.*?</\1>", re.I | re.S)
_TAG = re.compile(r"<[^>]+>")
_BR = re.compile(r"<br\s*/?>|</(p|li|h[1-6]|div|tr|section|article)>", re.I)

LAST_UPDATED = re.compile(
    r"(?:更新|最終更新|公開|投稿|公開日|更新日|Last\s*updated|Updated)[^0-9]{0,8}"
    r"(20\d{2}[./-]\s*\d{1,2}[./-]\s*\d{1,2})",
    re.I,
)
OPERATOR_PATTERNS = (
    re.compile(r"(?:運営(?:会社|元)?|発行元|提供元|About\s*us)\s*[:：]\s*([^\n<]{2,80})", re.I),
    re.compile(r"©\s*(?:20\d{2}[-–\s]*(?:20\d{2})?\s*)?([^\n<]{2,80})"),
)


@dataclass
class SurveyResult:
    """One site's survey outcome for a run. Fields map to SiteObservation."""

    url_canonical: str
    domain: str
    citation_count: int = 0
    site_category: str = "needs_checking"
    category_reason: str = ""
    affiliate_networks: list[str] = field(default_factory=list)
    own_products_linked: bool = False
    galleria_listed: bool | None = None
    galleria_position: int | None = None
    galleria_models: list[str] = field(default_factory=list)
    competitors_listed: list[str] = field(default_factory=list)
    matched_competitors: list[str] = field(default_factory=list)
    operator: str = ""
    last_updated: str = ""
    contribution: str = "none"
    next_action: str = ""
    priority: int = 0
    consecutive_months: int = 0
    fetch_status: str = "not_fetched"


def html_to_lines(html: str) -> list[str]:
    """Light-touch strip of tags → text lines, keeping line breaks for ranking."""
    s = _SCRIPT_STYLE.sub(" ", html or "")
    s = _BR.sub("\n", s)
    s = _TAG.sub(" ", s)
    s = re.sub(r"[ \t]+", " ", s)
    return [line.strip() for line in s.splitlines() if line.strip()]


def detect_affiliate_networks(html: str) -> list[str]:
    found = []
    for network, patterns in AFFILIATE_PATTERNS.items():
        for p in patterns:
            if re.search(p, html, re.I):
                found.append(network)
                break
    return found


def has_pr_label(html: str) -> bool:
    text = _TAG.sub(" ", html or "")
    return bool(PR_LABEL.search(text))


def extract_operator(html: str) -> str:
    text = _TAG.sub(" ", html or "")
    for pat in OPERATOR_PATTERNS:
        m = pat.search(text)
        if m:
            return re.sub(r"\s+", " ", m.group(1)).strip(" .・。")
    return ""


def extract_last_updated(html: str) -> str:
    m = LAST_UPDATED.search(_TAG.sub(" ", html or ""))
    if not m:
        return ""
    raw = re.sub(r"\s+", "", m.group(1))
    # Normalise to YYYY-MM-DD for stable comparisons.
    for sep in (".", "/", "-"):
        if sep in raw:
            try:
                y, mo, d = (int(x) for x in raw.split(sep))
                return f"{y:04d}-{mo:02d}-{d:02d}"
            except ValueError:
                return raw
    return raw


def listings(lines: list[str], matcher: BrandMatcher) -> tuple[dict[str, int | None], dict[str, list[str]]]:
    """For each brand found anywhere in the page, its first ranked position (if any)
    and the model names seen right after its alias. GALLERIA and competitors share the
    same pass so a ranked list that puts GALLERIA at 3 and FRONTIER at 1 is read correctly.
    """
    rank_by_brand: dict[str, int | None] = {}
    products_by_brand: dict[str, list[str]] = {}
    rank = 0
    from .brands import products_in  # local import avoids cycle at module load
    for raw in lines:
        is_item = bool(ITEM.match(raw))
        found = matcher.brands_in(raw, in_ranked_item=is_item)
        if not found:
            continue
        if is_item:
            rank += 1
        for brand in found:
            key = brand.parent
            if key not in rank_by_brand:
                rank_by_brand[key] = rank if is_item else None
            elif is_item and rank_by_brand[key] is None:
                rank_by_brand[key] = rank
            for prod in products_in(raw, brand):
                products_by_brand.setdefault(key, [])
                if prod not in products_by_brand[key]:
                    products_by_brand[key].append(prod)
    return rank_by_brand, products_by_brand


def categorise(
    domain: str,
    html: str,
    ranks: dict[str, int | None],
    affiliate_networks: list[str],
    domain_table: dict[str, tuple[str, str]],
    own_brands: set[str],
    competitor_brands: set[str],
) -> tuple[str, str]:
    """Return (site_category, reason). site_category values:
    major_media / affiliate / own_official / competitor_official / other / needs_checking.
    """
    # Seeded domain overrides keep category stable across runs.
    for known, (_ctype, category) in domain_table.items():
        if registrable_matches(domain, known):
            return category, f"Domain {known} is seeded as {category}"
    if affiliate_networks or has_pr_label(html):
        nets = ", ".join(affiliate_networks) or "PR label"
        return "affiliate", f"Affiliate markers found: {nets}"
    named_own = [b for b in ranks if b in own_brands]
    named_comp = [b for b in ranks if b in competitor_brands]
    if named_own and not named_comp:
        return "own_official", "Page only names own-group brands"
    if named_comp and not named_own:
        return "competitor_official", "Page only names a competitor brand"
    # Fallbacks for uncategorised pages.
    return "needs_checking", "No rule matched; needs human review"


def contribution_from(ranks: dict[str, int | None], competitor_brands: set[str]) -> str:
    """How much the page may be driving competitor recommendations.

    strong: competitor is ranked #1 or #2
    medium: competitor is ranked #3-#5
    weak:   competitor named but not ranked, or ranked below #5
    none:   no competitor named
    Treated as a possible cause, never a proven one (survey spec).
    """
    best = None
    for brand, rank in ranks.items():
        if brand not in competitor_brands:
            continue
        if rank is None:
            best = best or ("unranked", None)
        elif best is None or (isinstance(best[1], int) and rank < best[1]):
            best = ("ranked", rank)
    if best is None:
        return "none"
    kind, rank = best
    if kind == "unranked":
        return "weak"
    if rank is not None and rank <= 2:
        return "strong"
    if rank is not None and rank <= 5:
        return "medium"
    return "weak"


def next_action_for(category: str, contribution: str, galleria_listed: bool | None) -> tuple[str, int]:
    """Next action per survey spec table 11. Priority: 1 highest, 3 lowest."""
    if category == "needs_checking":
        return ("Review page and assign a category", 2)
    if category == "own_official":
        return ("No action: page is on an own-group site", 3)
    if contribution == "strong" and not galleria_listed:
        return ("Request inclusion of GALLERIA; contact the operator", 1)
    if contribution == "strong":
        return ("Push GALLERIA higher in the ranking", 1)
    if contribution == "medium" and not galleria_listed:
        return ("Ask the operator to add GALLERIA", 2)
    if contribution == "medium":
        return ("Monitor; improve GALLERIA entry", 2)
    if contribution == "weak":
        return ("Monitor for next month", 3)
    if galleria_listed is False and category in ("major_media", "affiliate"):
        return ("Pitch the operator for a GALLERIA listing", 2)
    return ("No action", 3)


def consecutive_months_for(session: Session, url_canonical: str, this_run_month: str) -> int:
    """How many months in a row this URL has been in the top-20 (or first-seen).

    Looks at prior SiteObservation rows for this URL; counts back from the
    month just before this run until a month is missing.
    """
    from backend.models import Run  # local import to avoid cycle
    months = set(
        session.scalars(
            select(Run.month)
            .join(SiteObservation, SiteObservation.run_id == Run.id)
            .where(SiteObservation.url_canonical == url_canonical)
        ).all()
    )
    months.add(this_run_month)
    # Walk backwards one month at a time.
    y, m = (int(p) for p in this_run_month.split("-"))
    streak = 0
    while f"{y:04d}-{m:02d}" in months:
        streak += 1
        m -= 1
        if m == 0:
            m, y = 12, y - 1
    return streak


def select_urls(session: Session, run_id: int) -> list[tuple[str, int]]:
    """URLs to survey for this run.

    First-seen URLs this run (not present in any earlier run) + the top-N by
    citation count in this run + every URL that has a past SiteObservation.
    Returned as [(url_canonical, citation_count)] with citation_count in this run.
    """
    counts_q = (
        select(Citation.url_canonical, func.count().label("n"))
        .join(Response, Response.id == Citation.response_id)
        .where(Response.run_id == run_id, Citation.url_canonical != "")
        .group_by(Citation.url_canonical)
    )
    counts: dict[str, int] = {u: n for u, n in session.execute(counts_q).all()}
    if not counts:
        return []
    earlier_urls = set(
        session.scalars(
            select(Citation.url_canonical)
            .join(Response, Response.id == Citation.response_id)
            .where(Response.run_id != run_id, Citation.url_canonical != "")
        ).all()
    )
    first_seen = [u for u in counts if u not in earlier_urls]
    top = [u for u, _ in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:TOP_N]]
    prior_surveyed = set(
        session.scalars(select(SiteObservation.url_canonical).distinct()).all()
    )
    selected = list({*first_seen, *top, *(prior_surveyed & counts.keys())})
    selected.sort(key=lambda u: (-counts.get(u, 0), u))
    return [(u, counts.get(u, 0)) for u in selected]


def _default_fetcher(url: str) -> tuple[int, str]:
    """HTTP(S) fetch with a short timeout. Used when no fetcher is injected.

    Returns (status_code, body). Any network error returns (0, "").
    """
    import urllib.request

    req = urllib.request.Request(url, headers={"User-Agent": "ai-rec-monitor/0.1 (+site-survey)"})
    try:
        with urllib.request.urlopen(req, timeout=FETCH_TIMEOUT) as r:
            raw = r.read(2_000_000)
            return (r.status, raw.decode(r.headers.get_content_charset() or "utf-8", errors="replace"))
    except Exception:
        return (0, "")


def survey_one(
    url: str,
    html: str,
    matcher: BrandMatcher,
    *,
    domain_table: dict[str, tuple[str, str]],
    own_brands: set[str],
    competitor_brands: set[str],
    citation_count: int,
) -> SurveyResult:
    """Build a SurveyResult from a fetched page. No DB access."""
    canonical = canonicalize(url)
    dom = domain_of(canonical)
    affiliate_networks = detect_affiliate_networks(html)
    lines = html_to_lines(html)
    ranks, products = listings(lines, matcher)
    galleria_listed = "GALLERIA" in ranks
    galleria_position = ranks.get("GALLERIA")
    galleria_models = products.get("GALLERIA", [])
    competitors_listed = [b for b in ranks if b in competitor_brands]
    category, reason = categorise(
        dom, html, ranks, affiliate_networks, domain_table, own_brands, competitor_brands
    )
    contribution = contribution_from(ranks, competitor_brands)
    action, priority = next_action_for(category, contribution, galleria_listed if galleria_listed else None)
    return SurveyResult(
        url_canonical=canonical,
        domain=dom,
        citation_count=citation_count,
        site_category=category,
        category_reason=reason,
        affiliate_networks=affiliate_networks,
        own_products_linked=any(dom.endswith(k) for k in ("dospara.co.jp", "galleria.net")),
        galleria_listed=galleria_listed if galleria_listed else (None if category == "needs_checking" else False),
        galleria_position=galleria_position,
        galleria_models=galleria_models,
        competitors_listed=competitors_listed,
        matched_competitors=competitors_listed,
        operator=extract_operator(html),
        last_updated=extract_last_updated(html),
        contribution=contribution,
        next_action=action,
        priority=priority,
        fetch_status="ok",
    )


def survey(
    session: Session,
    run_id: int,
    analysis_run_id: int | None = None,
    fetcher: Callable[[str], tuple[int, str]] | None = None,
) -> list[SurveyResult]:
    """Run the site survey for a run. Writes Site + SiteObservation rows."""
    from backend.models import Run  # local import to avoid cycle at module load

    fetcher = fetcher or _default_fetcher
    run = session.get(Run, run_id)
    if run is None:
        raise ValueError(f"run {run_id} not found")
    matcher = BrandMatcher([
        BrandDef(b.name, b.aliases, b.group, b.context_rule)
        for b in session.scalars(select(Brand).where(Brand.approved.is_(True)))
    ])
    own_brands = {
        b.name for b in session.scalars(select(Brand).where(Brand.group.in_(("own", "own_related"))))
    }
    competitor_brands = {
        b.name for b in session.scalars(
            select(Brand).where(Brand.group.in_(("competitor_gpu", "npu_maker")))
        )
    }
    domain_table: dict[str, tuple[str, str]] = {
        d.domain: (d.citation_type, d.site_category) for d in session.scalars(select(Domain))
    }
    results: list[SurveyResult] = []
    for url, count in select_urls(session, run_id):
        status, html = fetcher(url)
        if status == 0 or not html:
            action, priority = next_action_for("needs_checking", "none", None)
            result = SurveyResult(
                url_canonical=url,
                domain=domain_of(url),
                citation_count=count,
                site_category="needs_checking",
                category_reason="Could not fetch the page",
                next_action=action,
                priority=priority,
                fetch_status="failed" if status == 0 else f"http_{status}",
            )
        else:
            result = survey_one(
                url, html, matcher,
                domain_table=domain_table,
                own_brands=own_brands,
                competitor_brands=competitor_brands,
                citation_count=count,
            )
        result.consecutive_months = consecutive_months_for(session, result.url_canonical, run.month)
        _persist(session, run_id, analysis_run_id, result)
        results.append(result)
    session.flush()
    return results


def _persist(session: Session, run_id: int, analysis_run_id: int | None, r: SurveyResult) -> None:
    if session.get(Site, r.url_canonical) is None:
        session.add(Site(
            url_canonical=r.url_canonical,
            domain=r.domain,
            first_seen_run_id=run_id,
            operator=r.operator,
        ))
    elif r.operator:
        site = session.get(Site, r.url_canonical)
        if not site.operator:
            site.operator = r.operator
    session.add(SiteObservation(
        url_canonical=r.url_canonical,
        run_id=run_id,
        analysis_run_id=analysis_run_id,
        site_category=r.site_category,
        category_reason=r.category_reason,
        affiliate_networks=r.affiliate_networks,
        own_products_linked=r.own_products_linked,
        galleria_listed=r.galleria_listed,
        galleria_position=r.galleria_position,
        galleria_models=r.galleria_models,
        competitors_listed=r.competitors_listed,
        matched_competitors=r.matched_competitors,
        last_updated=r.last_updated,
        contribution=r.contribution,
        next_action=r.next_action,
        priority=r.priority,
        consecutive_months=r.consecutive_months,
        citation_count=r.citation_count,
        fetch_status=r.fetch_status,
    ))


def driving_sites(results: Iterable[SurveyResult]) -> list[str]:
    """URLs likely driving competitor recommendations: contribution strong or medium."""
    return [r.url_canonical for r in results if r.contribution in ("strong", "medium")]
