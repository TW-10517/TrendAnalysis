"""One button, everything automatic: ask every active question in every enabled AI, save each
answer, retry failures once, close the run, then analyse it. Progress is readable at any time;
pressing Collect again after a stop or a restart resumes the same month's run."""
from __future__ import annotations

import threading
from datetime import datetime

from sqlalchemy import select

from backend.models import AITarget, Question, Run

DEFAULT_ATTEMPTS = {"A": 2, "B": 2, "C": 1, "D": 1}


class CollectJob:
    def __init__(self, sessions, controller, analyse=None, llm_factory=None):
        self.sessions, self.rc = sessions, controller
        self.analyse = analyse  # analyse_run(session, run_id, llm, progress=...) ; injectable for tests
        self.llm_factory = llm_factory
        self.state: dict = {"phase": "idle"}
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()

    # ---- public ----------------------------------------------------------------------------
    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def start(self, month: str | None = None) -> dict:
        if self.running():
            raise RuntimeError("collection is already running")
        month = month or datetime.now().strftime("%Y-%m")
        run_id = self._resume_or_create(month)
        self._stop.clear()
        self.state = {"phase": "collecting", "run_id": run_id, "month": month, "error": "", "note": "",
                      "analysis": {"done": 0, "total": 0}}
        self._thread = threading.Thread(target=self._work, args=(run_id,), daemon=True)
        self._thread.start()
        return self.status()

    def stop(self) -> dict:
        self._stop.set()
        if self.state.get("run_id"):
            self.rc.stop(self.state["run_id"])
        return self.status()

    def status(self) -> dict:
        out = dict(self.state)
        run_id = out.get("run_id")
        if run_id:
            try:
                p = self.rc.progress(run_id)
                out.update(per_ai=p["per_ai"], current=self._current(run_id, p.get("current")),
                           failed=self.rc.failed(run_id))
            except FileNotFoundError:
                pass
        return out

    # ---- internals ---------------------------------------------------------------------------
    def _resume_or_create(self, month: str) -> int:
        with self.sessions() as s:
            open_run = s.scalar(select(Run).where(Run.month == month, Run.status == "collecting").order_by(Run.id.desc()))
            if open_run is not None:
                return open_run.id
            ais = [a.id for a in s.scalars(select(AITarget).order_by(AITarget.display_order))
                   if "automatic" in (a.allowed_modes or []) and a.id in self.rc.adapters]
            questions = [q.id for q in s.scalars(select(Question).where(Question.active.is_(True)))]
        if not ais:
            raise ValueError("no AI is switched on for automatic collection (Settings → AI targets)")
        if not questions:
            raise ValueError("no active questions: add or switch on questions first")
        return self.rc.create_run(month, f"Survey {month}", questions, {a: "automatic" for a in ais}, DEFAULT_ATTEMPTS)

    def _current(self, run_id: int, cur: dict | None) -> dict | None:
        if not cur:
            return None
        item = next((i for i in self.rc.plan(run_id) if i.key == cur.get("key")), None)
        return {**cur, "question_id": item.question_id if item else "", "question_text": item.question_text if item else ""}

    def _collect_pass(self, run_id: int) -> None:
        self.rc.start_automatic(run_id)
        th = self.rc._threads.get(run_id)
        if th:
            th.join()

    def _work(self, run_id: int) -> None:
        try:
            self._collect_pass(run_id)
            if self._stop.is_set():
                self.state["phase"] = "stopped"
                return
            if self.rc.retry(run_id):  # one more try for anything that failed (time-outs, blocks)
                self.state["note"] = "retried failed questions once"
                self._collect_pass(run_id)
                if self._stop.is_set():
                    self.state["phase"] = "stopped"
                    return
            self.rc.finish(run_id)
            self.state["phase"] = "analysing"
            llm = None
            if self.llm_factory:
                try:
                    llm = self.llm_factory()
                except Exception as e:  # noqa: BLE001 - local model not running: rules-only analysis
                    self.state["note"] = f"local model unavailable ({type(e).__name__}); analysed with rules only"
            with self.sessions() as s:
                self.analyse(s, run_id, llm, progress=lambda i, n: self.state["analysis"].update(done=i, total=n))
                s.commit()
            self.state["phase"] = "done"
        except Exception as e:  # noqa: BLE001 - shown on the screen
            self.state.update(phase="failed", error=f"{type(e).__name__}: {e}"[:300])
