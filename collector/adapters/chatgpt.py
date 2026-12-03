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
    # ChatGPT changes its page often; each list holds the current markup first (seen 2026-12 on the
    # logged-out Japanese page: textarea name="prompt", send button 「メッセージを送信します」) and older ones after.
    input_selector = ("textarea[name='prompt'], #prompt-textarea, #mobile-composer-prompt, "
                      "div[contenteditable='true'][role='textbox']")
    send_selector = ("button[aria-label*='送信'], button[aria-label*='Send'], [data-testid='send-button'], "
                     "#composer-submit-button")
    answer_selector = "[data-message-author-role='assistant'], [data-turn='assistant']"
    stop_selector = ("[data-testid='stop-button'], button[aria-label*='停止'], button[aria-label*='Stop'], "
                     "button[aria-label*='ストリーミング']")
    wait = WaitConfig(max_seconds=180, stable_seconds=5)
    _question = ""

    def is_generating(self, page) -> bool:
        try:
            return page.locator(self.stop_selector).count() > 0
        except Exception:  # noqa: BLE001
            return False

    def answer_length(self, page) -> int:
        """Length of the answer so far. If the answer marker is missing (page redesign), measure
        the text that follows our question in the conversation instead."""
        n = super().answer_length(page)
        if n or not self._question:
            return n
        try:
            text = page.locator("main").first.inner_text(timeout=1000)
        except Exception:  # noqa: BLE001
            return 0
        i = text.rfind(self._question[:30])
        return len(text[i + len(self._question):].strip()) if i >= 0 else 0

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
            return self._fallback(soup)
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

    def _fallback(self, soup) -> Extraction:
        """Answer marker missing: take the conversation text after our question. Marked for review."""
        main = soup.select_one("main")
        q = self._question[:30]
        text = visible_text(main) if main else ""
        i = text.rfind(q) if q else -1
        if i < 0:
            return Extraction(status="parse_failed", status_reason="no assistant message found")
        answer = text[i + len(self._question):].strip()
        for footer in ("ChatGPT は AI です", "ChatGPT can make mistakes", "ChatGPT にメッセージを送信"):
            answer = answer.split(footer)[0].strip()
        if len(answer) < 30:
            return Extraction(status="parse_failed", status_reason="no answer text after the question")
        cites = links_in(main, OWN_ALIASES, self.own_hosts, placement="body")
        for n, c in enumerate(cites, start=1):
            c.position = n
        return Extraction(text=answer, citations=cites, special="" if cites else "no_sources",
                          status_reason="read without ChatGPT's answer marker: check this answer")
