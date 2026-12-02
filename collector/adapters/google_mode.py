"""A3b Google AI Mode (google.co.jp/search?...&udm=50)."""
from __future__ import annotations

from ..extract import Extraction, links_in, visible_text
from .base import OWN_ALIASES, Adapter, WaitConfig


class GoogleModeAdapter(Adapter):
    ai_id = "A3b"
    name = "Google AI Mode"
    home_url = "https://www.google.co.jp/search?q={q}&udm=50&hl=ja&gl=jp"
    own_hosts = ("google.com", "google.co.jp", "gstatic.com", "googleusercontent.com")
    answer_selector = "[data-subtree='aimc'], [data-container-id='main-col']"  # no generic 'main' fallback (review finding 10)
    wait = WaitConfig(max_seconds=90, stable_seconds=3)

    def _extract(self, soup) -> Extraction:
        main = None
        for sel in self.answer_selector.split(", "):
            main = soup.select_one(sel)
            if main is not None:
                break
        if main is None:
            return Extraction(status="parse_failed", status_reason="AI Mode answer container not found")
        side = soup.select_one("[data-container-id='rhs-col'], aside, [aria-label*='ソース'], [aria-label*='Sources']")
        body = links_in(main, OWN_ALIASES, self.own_hosts)
        seen = {c.url for c in body}
        extra = [c for c in (links_in(side, OWN_ALIASES, self.own_hosts, placement="related") if side else []) if c.url not in seen]
        cites = body + extra
        for i, c in enumerate(cites, start=1):
            c.position = i
        text = visible_text(main)
        if not text:
            return Extraction(status="parse_failed", status_reason="empty AI Mode answer")
        return Extraction(text=text, model_name="AI Mode", web_search="yes", citations=cites,
                          special="" if cites else "no_sources")
