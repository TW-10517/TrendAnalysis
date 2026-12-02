"""Page reading shared by all adapters. Works on saved HTML so it can be tested offline."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from bs4 import BeautifulSoup, Tag

from analysis.urls import domain_of, unwrap_redirect

BLOCK_MARKERS = (
    "/sorry/", "unusual traffic", "異常なトラフィック", "recaptcha", "g-recaptcha", "verify you are human",
    "cf-challenge", "challenges.cloudflare.com", "are you a robot", "ロボットではありません",
)
LOGIN_MARKERS = ("log in to continue", "ログインして続行", "sign up to continue", "続けるにはログイン")
RATE_MARKERS = ("you've reached", "rate limit", "too many requests", "上限に達しました")


@dataclass
class ExtractedCitation:
    position: int
    url: str
    site_name: str = ""
    title: str = ""
    placement: str = "body"
    anchor: str = ""
    galleria_nearby: bool | None = None


@dataclass
class Extraction:
    status: str = "ok"
    status_reason: str = ""
    text: str = ""
    model_name: str = ""
    web_search: str = "unknown"
    citations: list[ExtractedCitation] = field(default_factory=list)
    special: str = ""  # no_sources / collapsed
    collapsed_count: int = 0


def soup_of(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "lxml")


BLOCK_ELEMENTS = ("iframe[src*='recaptcha']", "div.g-recaptcha", "#captcha-form", "form#challenge-form",
                  "#challenge-stage", "#cf-challenge-running", "iframe[src*='challenges.cloudflare.com']")


def detect_block(html: str, url: str = "", answer_selector: str = "") -> tuple[str, str] | None:
    """Bot checks, usage limits and login walls, judged from the page around the answer only.

    Answer text and scripts are excluded, so an answer that merely mentions "rate limit" or a
    page that loads a reCAPTCHA script is not mistaken for a block (review finding 3)."""
    if "/sorry/" in (url or ""):
        return "blocked_captcha", "Google bot check page (/sorry/)"
    soup = soup_of(html[:400_000])
    for sel in BLOCK_ELEMENTS:
        if soup.select_one(sel):
            return "blocked_captcha", f"bot check element ({sel})"
    for bad in soup.select("script, style, noscript, template"):
        bad.decompose()
    if answer_selector:
        for sel in answer_selector.split(","):
            for el in soup.select(sel.strip()):
                el.decompose()
    low = soup.get_text(" ", strip=True).lower()
    for m in BLOCK_MARKERS:
        if m in low:
            return "blocked_captcha", f"bot check text ({m})"
    for m in RATE_MARKERS:
        if m in low:
            return "rate_limited", f"usage limit message ({m})"
    for m in LOGIN_MARKERS:
        if m in low:
            return "login_wall", f"login required ({m})"
    return None


def visible_text(el: Tag) -> str:
    """Text with block structure kept as line breaks (lists, paragraphs, headings, table rows)."""
    for bad in el.select("script, style, noscript, svg, button"):
        bad.decompose()
    for br in el.find_all("br"):
        br.replace_with("\n")
    blocks = ("p", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "div", "pre", "blockquote")
    for b in el.find_all(blocks):
        b.insert_after("\n")
    for li in el.find_all("li"):
        li.insert(0, "- ")
    text = el.get_text("")
    text = re.sub(r"[ \t ]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return "\n".join(line.strip() for line in text.splitlines() if line.strip())


def _block_text(a: Tag) -> str:
    node = a
    for _ in range(4):
        if node.parent is None:
            break
        node = node.parent
        if node.name in ("p", "li", "tr", "blockquote"):
            break
    return node.get_text(" ", strip=True)


def _is_external(href: str, exclude_hosts: tuple[str, ...]) -> bool:
    if not href.startswith(("http://", "https://")):
        return False
    dom = domain_of(href)
    return not any(dom == h or dom.endswith("." + h) for h in exclude_hosts)


def links_in(container: Tag, own_aliases: list[str], exclude_hosts: tuple[str, ...],
             placement: str = "body", start: int = 1) -> list[ExtractedCitation]:
    out: list[ExtractedCitation] = []
    seen: set[str] = set()
    pos = start
    for a in container.find_all("a", href=True):
        href = unwrap_redirect(a["href"].strip())
        if not _is_external(href, exclude_hosts) or href in seen:
            continue
        seen.add(href)
        label = a.get_text(" ", strip=True)
        block = _block_text(a)
        anchor = label if re.fullmatch(r"\[?\d{1,3}\]?", label or "") else block[:160]
        nearby = any(alias.lower() in block.lower() for alias in own_aliases) if own_aliases else None
        out.append(ExtractedCitation(
            position=pos, url=href, site_name=a.get("aria-label") or domain_of(href),
            title=a.get("title") or (label if len(label) > 3 and not label.isdigit() else ""),
            placement=placement, anchor=anchor, galleria_nearby=nearby,
        ))
        pos += 1
    return out
