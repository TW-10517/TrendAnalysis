"""Run controller (T-007) with assisted capture (T-004) and automatic collection (T-006).

A run's answers are appended to its collect folder as soon as they are captured, so a stopped
or crashed run resumes at the next item. `finish()` imports the folder through the validated
importer into the run's database row.
"""
from __future__ import annotations

import json
import random
import threading
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from backend import config
from backend.importer import (
    CitationRecord, ResponseRecord, RunManifest, append_record, import_run, load_keys,
)
from backend.models import Question, Run

from .adapters import ADAPTERS
from .extract import Extraction


@dataclass
class Item:
    key: str
    ai_id: str
    question_id: str
    question_text: str
    attempt: int


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class RunController:
    def __init__(self, sessions: sessionmaker[Session], runs_root: Path | None = None,
                 worker=None, adapters=None, pause=(20.0, 60.0)):
        self.sessions = sessions
        self.runs_root = Path(runs_root or config.RUNS_DIR)
        self._worker = worker
        self.adapters = adapters or ADAPTERS
        self.pause = pause
        self._threads: dict[int, threading.Thread] = {}
        self._stop: dict[int, threading.Event] = {}
        self._current: dict[int, dict] = {}

    # ---- paths & plan ------------------------------------------------------------------------------
    def folder(self, run_id: int) -> Path:
        return self.runs_root / str(run_id) / "collect"

    def worker(self):
        if self._worker is None:
            from .browser import BrowserWorker

            self._worker = BrowserWorker()
        return self._worker

    def create_run(self, month: str, label: str, question_ids: list[str], modes: dict[str, str],
                   attempts: dict[str, int] | None = None) -> int:
        attempts = attempts or {"A": 2, "B": 2, "C": 1}
        with self.sessions() as s:
            qs = {q.id: q for q in s.scalars(select(Question))}
            unknown = [q for q in question_ids if q not in qs]
            if unknown:
                raise ValueError(f"unknown questions: {unknown}")
            bad = [a for a in modes if a not in self.adapters]
            if bad:
                raise ValueError(f"unknown AIs: {bad}")
            run = Run(month=month, label=label, status="collecting", collector_modes=modes, attempts=attempts,
                      started_at=datetime.now(timezone.utc))
            s.add(run)
            s.commit()
            run_id = run.id
            ordered = sorted(question_ids, key=lambda q: qs[q].display_order)
            plan = []
            for ai_id in sorted(modes, key=lambda a: list(self.adapters).index(a)):
                for qid in ordered:
                    q = qs[qid]
                    for n in range(1, attempts.get(q.group, 1) + 1):
                        plan.append(Item(key=f"{ai_id}-{qid}-{n}", ai_id=ai_id, question_id=qid,
                                         question_text=q.versions[-1].text, attempt=n))
        f = self.folder(run_id)
        f.mkdir(parents=True, exist_ok=True)
        (f / "plan.json").write_text(json.dumps([asdict(i) for i in plan], ensure_ascii=False, indent=1), encoding="utf-8")
        manifest = RunManifest(month=month, label=label, collector_modes=modes, attempts=attempts)
        (f / "manifest.json").write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
        (f / "responses.jsonl").touch()
        (f / "citations.jsonl").touch()
        return run_id

    def plan(self, run_id: int) -> list[Item]:
        return [Item(**d) for d in json.loads((self.folder(run_id) / "plan.json").read_text(encoding="utf-8"))]

    def pending(self, run_id: int, ai_id: str | None = None) -> list[Item]:
        done = load_keys(self.folder(run_id))
        return [i for i in self.plan(run_id) if i.key not in done and (ai_id is None or i.ai_id == ai_id)]

    def progress(self, run_id: int) -> dict:
        f = self.folder(run_id)
        statuses: dict[str, dict[str, int]] = {}
        p = f / "responses.jsonl"
        for line in p.read_text(encoding="utf-8").splitlines() if p.exists() else []:
            if line.strip():
                r = json.loads(line)
                statuses.setdefault(r["ai_id"], {}).setdefault(r["status"], 0)
                statuses[r["ai_id"]][r["status"]] += 1
        per_ai = {}
        for item in self.plan(run_id):
            d = per_ai.setdefault(item.ai_id, {"total": 0, "done": 0, "failed": 0})
            d["total"] += 1
        for ai, st in statuses.items():
            per_ai[ai]["done"] = sum(st.values())
            per_ai[ai]["failed"] = sum(v for k, v in st.items() if k not in ("ok", "not_shown"))
            per_ai[ai]["statuses"] = st
        th = self._threads.get(run_id)
        return {"run_id": run_id, "per_ai": per_ai, "running": bool(th and th.is_alive()),
                "current": self._current.get(run_id)}

    # ---- recording ---------------------------------------------------------------------------------
    def record(self, run_id: int, item: Item, ex: Extraction, mode: str, html: str = "",
               screenshot: bytes = b"") -> None:
        f = self.folder(run_id)
        shot_rel = html_rel = ""
        if screenshot:
            shot_rel = f"screenshots/{item.key}.png"
            (f / "screenshots").mkdir(exist_ok=True)
            (f / shot_rel).write_bytes(screenshot)
        if html:
            html_rel = f"html/{item.key}.html"
            (f / "html").mkdir(exist_ok=True)
            (f / html_rel).write_text(html, encoding="utf-8")
        if ex.status == "ok":
            for c in ex.citations:
                append_record(f, "citations.jsonl", CitationRecord(
                    response_key=item.key, position=c.position, site_name=c.site_name, url=c.url, title=c.title,
                    placement=c.placement, anchor=c.anchor, galleria_nearby=c.galleria_nearby))
            if ex.special:
                append_record(f, "citations.jsonl", CitationRecord(
                    response_key=item.key, position=0, special=ex.special, collapsed_count=ex.collapsed_count))
        # the response line is written last: its presence marks the item as done (resume-safe)
        append_record(f, "responses.jsonl", ResponseRecord(
            key=item.key, ai_id=item.ai_id, question_id=item.question_id, question_text=item.question_text,
            attempt=item.attempt, status=ex.status, status_reason=ex.status_reason, model_name=ex.model_name,
            web_search=ex.web_search, text=ex.text, screenshot=shot_rel, html=html_rel,
            collected_at=datetime.now(timezone.utc), collector_mode=mode))
        self._timing(run_id, item.ai_id)

    def _timing(self, run_id: int, ai_id: str) -> None:
        f = self.folder(run_id) / "manifest.json"
        m = RunManifest.model_validate_json(f.read_text(encoding="utf-8"))
        t = m.ai_timings.setdefault(ai_id, {})
        t.setdefault("start", _now())
        t["end"] = _now()
        f.write_text(m.model_dump_json(indent=2), encoding="utf-8")

    # ---- assisted mode (T-004) -----------------------------------------------------------------------
    def assisted_open(self, run_id: int, ai_id: str) -> Item | None:
        """Open the AI's home page in the tool's browser for a person to ask the next question.
        The tool types nothing; the person pastes the question shown in the dashboard."""
        items = self.pending(run_id, ai_id)
        if not items:
            return None
        adapter = self.adapters[ai_id]
        home = adapter.home_url.split("search?")[0] if adapter.asks_by_url() else adapter.home_url
        self.worker().call(lambda w: w.page(ai_id).goto(home, wait_until="domcontentloaded"))
        self._current[run_id] = {"ai_id": ai_id, "key": items[0].key, "mode": "assisted"}
        return items[0]

    def assisted_capture(self, run_id: int, ai_id: str, status: str | None = None, reason: str = "") -> Item:
        """Save what is on the page now for the next pending item. A person can override the status."""
        items = self.pending(run_id, ai_id)
        if not items:
            raise ValueError("no pending items for this AI")
        item = items[0]
        adapter = self.adapters[ai_id]

        def grab(w):
            page = w.page(ai_id)
            return page.content(), page.url, page.screenshot(full_page=True)

        html, url, shot = self.worker().call(grab)
        ex = adapter.extract(html, url)
        if status:
            ex.status, ex.status_reason = status, reason or ex.status_reason
        self.record(run_id, item, ex, "assisted", html, shot)
        return item

    # ---- automatic mode (T-006) ------------------------------------------------------------------------
    def start_automatic(self, run_id: int, ai_ids: list[str] | None = None) -> None:
        if (th := self._threads.get(run_id)) and th.is_alive():
            raise RuntimeError("run is already collecting")
        with self.sessions() as s:
            modes = s.get(Run, run_id).collector_modes
        targets = [a for a in (ai_ids or list(modes)) if modes.get(a) == "automatic"]
        stop = self._stop[run_id] = threading.Event()
        th = threading.Thread(target=self._auto_loop, args=(run_id, targets, stop), daemon=True)
        self._threads[run_id] = th
        th.start()

    def _auto_loop(self, run_id: int, ai_ids: list[str], stop: threading.Event) -> None:
        for ai_id in ai_ids:
            adapter = self.adapters[ai_id]
            for item in self.pending(run_id, ai_id):
                if stop.is_set():
                    self._current.pop(run_id, None)
                    return
                self._current[run_id] = {"ai_id": ai_id, "key": item.key, "mode": "automatic"}

                def job(w, item=item):
                    page = w.page(ai_id)
                    ex, html = adapter.collect(page, item.question_text)
                    return ex, html, page.screenshot(full_page=True)

                try:
                    ex, html, shot = self.worker().call(job)
                except Exception as e:  # noqa: BLE001 - record and continue with the next item
                    ex, html, shot = Extraction(status="parse_failed", status_reason=f"{type(e).__name__}: {e}"[:300]), "", b""
                self.record(run_id, item, ex, "automatic", html, shot)
                if ex.status in ("blocked_captcha", "login_wall", "rate_limited"):
                    break  # spec: record the rest of this AI later / move to the next AI
                stop.wait(random.uniform(*self.pause))
        self._current.pop(run_id, None)

    def stop(self, run_id: int) -> None:
        if ev := self._stop.get(run_id):
            ev.set()

    # ---- finish ------------------------------------------------------------------------------------------
    def finish(self, run_id: int) -> dict:
        """Import everything collected so far into the run (unfinished items stay out)."""
        if (th := self._threads.get(run_id)) and th.is_alive():
            raise RuntimeError("stop the run before finishing it")
        with self.sessions() as s:
            run = s.get(Run, run_id)
            if run.status not in ("collecting",):
                raise ValueError(f"run {run_id} is {run.status}")
            import_run(self.folder(run_id), s, runs_dir=self.runs_root, run=run)
            run.status = "collected"
            run.ended_at = datetime.now(timezone.utc)
            s.commit()
        return self.progress(run_id)
