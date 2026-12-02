"""Lazy BrowserWorker holder for the 'Ask now' endpoint.

The real Playwright-backed worker is heavy (one persistent Chrome profile,
one dedicated thread). Spin it up on the first /api/ask call, not at
import time: tests inject a fake collector via dependency override and
never touch this module.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass


@dataclass
class CollectResult:
    extraction: object
    html: str


class LazyBrowserCollector:
    """Wraps collector.browser.BrowserWorker so adapters run on its thread."""

    def __init__(self) -> None:
        self._worker = None
        self._lock = threading.Lock()

    def _ensure(self):
        if self._worker is None:
            with self._lock:
                if self._worker is None:
                    from collector.browser import BrowserWorker

                    w = BrowserWorker(headless=False)
                    w.start()
                    self._worker = w
        return self._worker

    def collect(self, adapter, question: str) -> tuple[object, str]:
        worker = self._ensure()

        def _run(w):
            page = w.page(adapter.ai_id)
            return adapter.collect(page, question)

        return worker.call(_run, timeout=360)  # type: ignore[return-value]

    def shutdown(self) -> None:
        if self._worker is not None:
            self._worker.stop()
            self._worker = None
