"""A3 Google AI Overview (google.co.jp search results)."""
from __future__ import annotations

import re

from ..extract import Extraction, links_in, visible_text
from .base import OWN_ALIASES, Adapter, WaitConfig

HEADINGS = ("AI による概要", "AIによる概要", "AI Overview")


class GoogleOverviewAdapter(Adapter):
    ai_id = "A3"
    name = "Google AI Overview"
    home_url = "https://www.google.co.jp/search?q={q}&hl=ja&gl=jp"
    own_hosts = ("google.com", "google.co.jp", "gstatic.com", "googleusercontent.com")
    answer_selector = "[data-attrid='AIOverview'], div[jsname][data-al], #m-x-content"
    wait = WaitConfig(max_seconds=25, stable_seconds=3)

    def answer_length(self, page) -> int:
        try:
            return len(page.inner_text("body", timeout=1000)) if self._has_heading(page) else 0
        except Exception:  # noqa: BLE001
            return 0

    def _has_heading(self, page) -> bool:
        return any(page.get_by_text(h, exact=False).count() for h in HEADINGS)

    def wait_done(self, page) -> bool:
        # The overview either appears within the bounded wait or the question is "not shown".
        return super().wait_done(page)

    def expand(self, page) -> None:
        for label in ("もっと見る", "Show more", "すべて表示", "Show all"):
            try:
                btn = page.get_by_role("button", name=re.compile(label))
                if btn.count():
                    btn.first.click(timeout=1500)
                    page.wait_for_timeout(800)
            except Exception:  # noqa: BLE001
                pass

    @staticmethod
    def find_container(soup):
        for el in soup.find_all(string=re.compile("|".join(map(re.escape, HEADINGS)))):
            node = el.parent
            for _ in range(8):  # climb to the block that holds the whole overview
                if node.parent is None:
                    break
                node = node.parent
                if len(node.get_text(" ", strip=True)) > 60:
                    return node
        return None

    def _extract(self, soup) -> Extraction:
        box = self.find_container(soup)
        if box is None:
            return Extraction(status="not_shown", status_reason="no AI Overview on the results page")
        cites = links_in(box, OWN_ALIASES, self.own_hosts)
        text = visible_text(box)
        for h in HEADINGS:
            text = text.replace(h, "", 1) if text.startswith(h) else text
        return Extraction(text=text.strip(), model_name="AI Overview", web_search="yes", citations=cites,
                          special="" if cites else "no_sources")
