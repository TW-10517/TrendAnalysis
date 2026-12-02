"""A1 ChatGPT (chatgpt.com, logged out)."""
from __future__ import annotations

import re

from ..extract import Extraction, links_in, visible_text
from .base import OWN_ALIASES, Adapter, WaitConfig


class ChatGPTAdapter(Adapter):
    ai_id = "A1"
    name = "ChatGPT"
    home_url = "https://chatgpt.com/"
    own_hosts = ("chatgpt.com", "openai.com", "oaiusercontent.com")
    input_selector = "#prompt-textarea"
    send_selector = "[data-testid='send-button']"
    answer_selector = "[data-message-author-role='assistant']"
    wait = WaitConfig(max_seconds=180, stable_seconds=4)

    def is_generating(self, page) -> bool:
        return page.locator("[data-testid='stop-button']").count() > 0

    def expand(self, page) -> None:
        for label in ("Sources", "ソース", "情報源"):
            try:
                btn = page.get_by_role("button", name=re.compile(label))
                if btn.count():
                    btn.last.click(timeout=1500)
                    page.wait_for_timeout(800)
                    break
            except Exception:  # noqa: BLE001
                pass

    def _extract(self, soup) -> Extraction:
        answers = soup.select(self.answer_selector)
        if not answers:
            return Extraction(status="parse_failed", status_reason="no assistant message found")
        ans = answers[-1]
        model = ans.get("data-message-model-slug", "")
        searched = "yes" if soup.select("[data-testid*='search'], [class*='web-search']") or ans.select("a[href^='http']") else "unknown"
        cards = ans.select("[data-testid*='product'], [class*='product-card']")
        card_cites = []
        for card in cards:
            card_cites += links_in(card, OWN_ALIASES, self.own_hosts, placement="product_card")
            card.extract()
        body = links_in(ans, OWN_ALIASES, self.own_hosts, placement="body")
        panel = soup.select_one("[data-testid*='sources'], [aria-label*='Sources'], [aria-label*='ソース']")
        related = links_in(panel, OWN_ALIASES, self.own_hosts, placement="related") if panel else []
        seen = {c.url for c in body}
        cites = body + [c for c in card_cites if c.url not in seen]
        seen |= {c.url for c in card_cites}
        cites += [c for c in related if c.url not in seen]
        for i, c in enumerate(cites, start=1):
            c.position = i
        text = visible_text(ans)
        return Extraction(text=text, model_name=model, web_search=searched, citations=cites,
                          special="" if cites else "no_sources")
