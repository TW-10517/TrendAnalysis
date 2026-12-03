"""T-020: run survey API — create a run, collect (assisted / automatic), retry failures,
finish, and import an agent-mode folder. The controller writes every capture to the run's
collect folder first, so a stopped or crashed run resumes where it left off."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from backend import config
from backend.importer import RunManifest, import_run

router = APIRouter(prefix="/collect", tags=["collect"])

STATUSES = {"ok", "not_shown", "login_wall", "blocked_captcha", "rate_limited", "timeout", "parse_failed", "error"}


def controller(request: Request):
    """One controller per app; it owns the browser worker and per-run locks."""
    app = request.app
    if getattr(app.state, "controller", None) is None:
        from collector.runner import RunController

        app.state.controller = RunController(app.state.sessions, getattr(app.state, "runs_dir", None) or config.RUNS_DIR)
    return app.state.controller


def _call(fn, *args, **kwargs):
    """Controller errors are the user's to fix (bad choice, wrong state): answer 400/409 with the reason."""
    try:
        return fn(*args, **kwargs)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except RuntimeError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail="run has no collect folder (it was imported, not collected)") from e


class NewRun(BaseModel):
    month: str = Field(pattern=r"^\d{4}-\d{2}$")
    label: str = ""
    question_ids: list[str]
    modes: dict[str, str]  # ai_id -> assisted / agent / automatic
    attempts: dict[str, int] | None = None


class Capture(BaseModel):
    ai_id: str
    status: str | None = None  # override what the page shows, e.g. login_wall
    reason: str = ""


class AiChoice(BaseModel):
    ai_ids: list[str] | None = None


class RetryChoice(BaseModel):
    keys: list[str] | None = None  # None = every failed item


class ImportFolder(BaseModel):
    path: str


def _state(rc, run_id: int) -> dict:
    p = _call(rc.progress, run_id)
    nxt = {}
    for ai in p["per_ai"]:
        items = rc.pending(run_id, ai)
        nxt[ai] = ({"key": items[0].key, "question_id": items[0].question_id, "question_text": items[0].question_text,
                    "attempt": items[0].attempt, "remaining": len(items)} if items else None)
    manifest = RunManifest.model_validate_json((rc.folder(run_id) / "manifest.json").read_text(encoding="utf-8"))
    return {**p, "modes": manifest.collector_modes, "next": nxt, "failed": rc.failed(run_id)}


@router.post("/runs")
def create(body: NewRun, request: Request) -> dict:
    rc = controller(request)
    run_id = _call(rc.create_run, body.month, body.label, body.question_ids, body.modes, body.attempts)
    return _state(rc, run_id)


@router.get("/runs/{run_id}")
def state(run_id: int, request: Request) -> dict:
    return _state(controller(request), run_id)


@router.post("/runs/{run_id}/assisted/open")
def assisted_open(run_id: int, body: Capture, request: Request) -> dict:
    rc = controller(request)
    item = _call(rc.assisted_open, run_id, body.ai_id)
    return {"opened": item is not None, **_state(rc, run_id)}


@router.post("/runs/{run_id}/assisted/capture")
def assisted_capture(run_id: int, body: Capture, request: Request) -> dict:
    if body.status and body.status not in STATUSES:
        raise HTTPException(status_code=400, detail=f"unknown status {body.status}")
    rc = controller(request)
    item = _call(rc.assisted_capture, run_id, body.ai_id, body.status, body.reason)
    return {"captured": item.key, **_state(rc, run_id)}


@router.post("/runs/{run_id}/auto/start")
def auto_start(run_id: int, body: AiChoice, request: Request) -> dict:
    rc = controller(request)
    _call(rc.start_automatic, run_id, body.ai_ids)
    return _state(rc, run_id)


@router.post("/runs/{run_id}/auto/stop")
def auto_stop(run_id: int, request: Request) -> dict:
    rc = controller(request)
    rc.stop(run_id)
    return _state(rc, run_id)


@router.post("/runs/{run_id}/retry")
def retry(run_id: int, body: RetryChoice, request: Request) -> dict:
    rc = controller(request)
    queued = _call(rc.retry, run_id, body.keys)
    return {"queued": queued, **_state(rc, run_id)}


@router.post("/runs/{run_id}/finish")
def finish(run_id: int, request: Request) -> dict:
    rc = controller(request)
    _call(rc.finish, run_id)
    return _state(rc, run_id)


@router.post("/import")
def import_folder(body: ImportFolder, request: Request) -> dict:
    """Agent mode (and November) results: a run folder on this PC in the import format.
    Everything is validated before anything is written."""
    folder = Path(body.path).expanduser()
    if not (folder / "manifest.json").is_file():
        raise HTTPException(status_code=400, detail="folder has no manifest.json; choose the run folder the agent wrote")
    with request.app.state.sessions() as s:
        try:
            run = import_run(folder, s, runs_dir=getattr(request.app.state, "runs_dir", None) or config.RUNS_DIR)
        except ValueError as e:
            s.rollback()
            raise HTTPException(status_code=400, detail=str(e)) from e
        s.commit()
        return {"run_id": run.id, "month": run.month}


# ---- analysis (labels every collected answer; the local model may take minutes on a CPU) ------------
class AnalyseChoice(BaseModel):
    use_llm: bool = True


def _jobs(app) -> dict:
    if getattr(app.state, "analyses", None) is None:
        app.state.analyses = {}
    return app.state.analyses


@router.post("/runs/{run_id}/analyse")
def analyse(run_id: int, body: AnalyseChoice, request: Request) -> dict:
    import threading

    from analysis.pipeline import analyse_run
    from backend.models import Run

    app = request.app
    jobs = _jobs(app)
    if jobs.get(run_id, {}).get("state") == "running":
        raise HTTPException(status_code=409, detail="this run is already being analysed")
    with app.state.sessions() as s:
        run = s.get(Run, run_id)
        if run is None:
            raise HTTPException(status_code=404, detail="run not found")
        if run.status == "collecting":
            raise HTTPException(status_code=400, detail="finish the run before analysing it")
    job = jobs[run_id] = {"state": "running", "done": 0, "total": 0, "error": "", "analysis_run_id": None,
                          "llm": body.use_llm}

    def work():
        try:
            llm = None
            if body.use_llm:
                from analysis.llm import OllamaClient

                llm = OllamaClient()
                llm.resolve_model()
            with app.state.sessions() as s:
                ar = analyse_run(s, run_id, llm, progress=lambda i, n: job.update(done=i, total=n))
                s.commit()
                job.update(state="done", analysis_run_id=ar.id)
        except Exception as e:  # noqa: BLE001 - shown on the screen; the person can retry rules-only
            job.update(state="failed", error=f"{type(e).__name__}: {e}"[:300])

    threading.Thread(target=work, daemon=True).start()
    return job


@router.get("/runs/{run_id}/analyse")
def analyse_status(run_id: int, request: Request) -> dict:
    return _jobs(request.app).get(run_id) or {"state": "idle"}
