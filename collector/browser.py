"""One Playwright browser on one dedicated thread (Playwright's sync API is thread-bound).

Uses its own persistent profile folder (data/browser-profile), never the user's default Chrome
profile; Chrome 136+ refuses automation of the default profile. Cookies persist between runs so
consent screens appear once. The tool never logs in and never solves CAPTCHAs.
"""
from __future__ import annotations

import queue
import threading
from concurrent.futures import Future
from pathlib import Path
from typing import Callable

from backend import config

PROFILE_DIR = config.DATA_DIR / "browser-profile"


class BrowserWorker:
    def __init__(self, profile_dir: Path | None = None, headless: bool = False):
        self.profile_dir = Path(profile_dir or PROFILE_DIR)
        self.headless = headless
        self._q: queue.Queue = queue.Queue()
        self._thread: threading.Thread | None = None
        self._ctx = None
        self._pages: dict[str, object] = {}

    # ---- lifecycle --------------------------------------------------------------------------------
    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._loop, name="browser-worker", daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        try:
            self._run_loop()
        except Exception as e:  # noqa: BLE001 - browser could not start: fail every waiting call
            self.startup_error = e
            self._drain(e)

    def _drain(self, error: Exception) -> None:
        while True:
            try:
                item = self._q.get_nowait()
            except queue.Empty:
                return
            if item is not None:
                item[1].set_exception(RuntimeError(f"browser unavailable: {error}"))

    def _run_loop(self) -> None:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            self.profile_dir.mkdir(parents=True, exist_ok=True)
            kwargs = dict(user_data_dir=str(self.profile_dir), headless=self.headless, locale="ja-JP",
                          timezone_id="Asia/Tokyo", viewport={"width": 1366, "height": 900})
            try:
                self._ctx = pw.chromium.launch_persistent_context(channel="chrome", **kwargs)
            except Exception:  # noqa: BLE001 - fall back to Playwright's Chromium
                self._ctx = pw.chromium.launch_persistent_context(**kwargs)
            while True:
                item = self._q.get()
                if item is None:
                    break
                fn, fut = item
                try:
                    fut.set_result(fn(self))
                except Exception as e:  # noqa: BLE001
                    fut.set_exception(e)
            self._ctx.close()
            self._ctx = None

    def stop(self) -> None:
        if self._thread and self._thread.is_alive():
            self._q.put(None)
            self._thread.join(timeout=20)

    # ---- calls --------------------------------------------------------------------------------------
    startup_error: Exception | None = None

    def call(self, fn: Callable[["BrowserWorker"], object], timeout: float = 300) -> object:
        self.start()
        if self.startup_error is not None:
            raise RuntimeError(f"browser unavailable: {self.startup_error}")
        fut: Future = Future()
        self._q.put((fn, fut))
        return fut.result(timeout=timeout)

    def page(self, ai_id: str):
        """A tab per AI, reused across questions; a new conversation is started by navigation."""
        p = self._pages.get(ai_id)
        if p is None or p.is_closed():
            p = self._ctx.new_page()
            self._pages[ai_id] = p
        return p
