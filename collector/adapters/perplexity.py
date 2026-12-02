"""A4 Perplexity (perplexity.ai, logged out)."""
from __future__ import annotations

import re

from ..extract import Extraction, links_in, visible_text
from .base import OWN_ALIASES, Adapter, WaitConfig

COLLAPSED = re.compile(r"\+\s*(\d+)\s*(sources|件|ソース)?", re.I)


class PerplexityAdapter(Adapter):
    ai_id = "A4"
    name = "Perplexity"
    home_url = "https://www.perplexity.ai/"
    own_hosts = ("perplexity.ai", "pplx.ai")
    input_selector = "textarea, div[contenteditable='true']"
    send_selector = "button[aria-label='Submit'], button[aria-label='送信']"
    answer_selector = "div.prose, [id^='markdown-content']"
    wait = WaitConfig(max_seconds=150, stable_seconds=4)

    def is_generating(self, page) -> bool:
        return page.locator("button[aria-label='Stop'], button[aria-label='停止']").count() > 0

    def expand(self, page) -> None:
        try:
            more = page.get_by_text(COLLAPSED)
            if more.count():
                more.first.click(timeout=1500)
                page.wait_for_timeout(800)
        except Exception:  # noqa: BLE001
            pass

    def _extract(self, soup) -> Extraction:
        answers = soup.select(self.answer_selector)
        if not answers:
            return Extraction(status="parse_failed", status_reason="no answer block found")
        ans = answers[-1]
        body = links_in(ans, OWN_ALIASES, self.own_hosts)
        sources = soup.select_one("[data-testid*='sources'], [class*='sources'], [aria-label*='Sources'], [aria-label*='ソース']")
        seen = {c.url for c in body}
        extra = [c for c in (links_in(sources, OWN_ALIASES, self.own_hosts, placement="related") if sources else []) if c.url not in seen]
        cites = body + extra
        for i, c in enumerate(cites, start=1):
            c.position = i
        collapsed = 0
        if sources is not None:
            m = COLLAPSED.search(sources.get_text(" ", strip=True))
            collapsed = int(m.group(1)) if m else 0
        return Extraction(text=visible_text(ans), web_search="yes" if cites else "unknown", citations=cites,
                          special="collapsed" if collapsed else ("" if cites else "no_sources"),
                          collapsed_count=collapsed)
