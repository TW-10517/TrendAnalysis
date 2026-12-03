"""Adapter interface. One adapter per AI (T-006).

`extract(html)` is pure and tested on saved pages. The browser methods (`open`, `submit`,
`wait_done`) drive a Playwright page and are only used in automatic mode. Selectors are
best estimates until the first live test run (T-029) confirms or corrects them.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from urllib.parse import quote

from ..extract import Extraction, detect_block, soup_of

OWN_ALIASES = ["GALLERIA", "ガレリア", "Galleria", "ドスパラ", "Dospara", "THIRDWAVE", "サードウェーブ", "raytrek"]


@dataclass
class WaitConfig:
    max_seconds: float = 120.0
    stable_seconds: float = 3.0
    poll: float = 0.5


class Adapter:
    ai_id = ""
    name = ""
    home_url = ""
    # hosts that belong to the AI itself, never counted as citations
    own_hosts: tuple[str, ...] = ()
    input_selector = ""
    send_selector = ""
    answer_selector = ""
    wait = WaitConfig()

    # ---- URLs ---------------------------------------------------------------------------------
    def url_for(self, question: str) -> str:
        return self.home_url.replace("{q}", quote(question))

    # ---- pure extraction ----------------------------------------------------------------------
    def extract(self, html: str, url: str = "") -> Extraction:
        blocked = detect_block(html, url, self.answer_selector)
        if blocked:
            return Extraction(status=blocked[0], status_reason=blocked[1])
        return self._extract(soup_of(html))

    def _extract(self, soup) -> Extraction:  # pragma: no cover - implemented by subclasses
        raise NotImplementedError

    # ---- browser (automatic mode) -------------------------------------------------------------
    def open(self, page, question: str) -> None:
        page.goto(self.url_for(question), wait_until="domcontentloaded")
        self.dismiss_popups(page)

    def dismiss_popups(self, page) -> None:
        """Consent and login pop-ups: choose the least permissive option, never log in."""
        for label in ("すべて拒否", "Reject all", "拒否", "Stay logged out", "ログアウトのままにする", "閉じる", "Close", "Dismiss"):
            try:
                btn = page.get_by_role("button", name=label)
                if btn.count() and btn.first.is_visible():
                    btn.first.click(timeout=1500)
            except Exception:  # noqa: BLE001 - pop-ups are optional
                pass

    @staticmethod
    def visible(page, selector: str, timeout: float = 20.0):
        """First *visible* element matching any of the comma-separated selectors. Sites keep a
        hidden copy of their input for other layouts (ChatGPT: mobile + desktop composer)."""
        deadline = time.monotonic() + timeout
        while True:
            loc = page.locator(selector)
            for i in range(loc.count()):
                el = loc.nth(i)
                try:
                    if el.is_visible():
                        return el
                except Exception:  # noqa: BLE001 - element went away while checking
                    pass
            if time.monotonic() >= deadline:
                raise TimeoutError(f"no visible element for {selector!r} after {timeout:.0f}s")
            time.sleep(0.5)

    def submit(self, page, question: str) -> None:
        self._question = question
        box = self.visible(page, self.input_selector)
        box.click()
        if box.evaluate("e => e.tagName") in ("TEXTAREA", "INPUT"):
            box.fill(question)
        else:
            page.keyboard.insert_text(question)
        page.wait_for_timeout(300)  # let the site enable its send button
        try:
            send = self.visible(page, self.send_selector, timeout=3) if self.send_selector else None
        except TimeoutError:
            send = None
        if send is not None and send.is_enabled():
            send.click()
        else:
            box.press("Enter")

    def is_generating(self, page) -> bool:
        return False

    def answer_length(self, page) -> int:
        try:
            loc = page.locator(self.answer_selector)
            return len(loc.last.inner_text(timeout=1000)) if loc.count() else 0
        except Exception:  # noqa: BLE001
            return 0

    def wait_done(self, page) -> bool:
        """Bounded wait until the answer exists, is not generating and has stopped growing."""
        cfg = self.wait
        deadline = time.monotonic() + cfg.max_seconds
        last_len, stable_since = -1, None
        while time.monotonic() < deadline:
            if detect_block(page.content(), page.url, self.answer_selector):
                return True
            n = self.answer_length(page)
            generating = self.is_generating(page)
            if n > 0 and not generating:
                if n == last_len:
                    stable_since = stable_since or time.monotonic()
                    if time.monotonic() - stable_since >= cfg.stable_seconds:
                        return True
                else:
                    stable_since = None
            last_len = n
            time.sleep(cfg.poll)
        return False

    def collect(self, page, question: str) -> tuple[Extraction, str]:
        """Automatic mode: open, ask, wait, read. Returns (extraction, html)."""
        self.open(page, question)
        if not self.asks_by_url():
            self.submit(page, question)
        finished = self.wait_done(page)
        self.expand(page)
        html = page.content()
        ex = self.extract(html, page.url)
        if not finished and ex.status == "ok" and not ex.text:
            ex.status, ex.status_reason = "timeout", f"no finished answer within {self.wait.max_seconds:.0f}s"
        return ex, html

    def asks_by_url(self) -> bool:
        return "{q}" in self.home_url

    def expand(self, page) -> None:
        """Open collapsed parts (Show more, +N sources) before reading."""
